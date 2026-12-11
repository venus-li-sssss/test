# -*- coding: utf-8 -*-
"""九号APP 感应解锁 三件套（QDM562项目）

三个操作：
  1. unpair   取消配对   前置：感应解锁已开启且配对成功（校验不通过直接拒绝执行）
  2. enable   开启感应解锁  兼容「已取消配对」与「未取消配对」两种情况；
                        弹出系统配对框时自动点「配对」，失败则点「下一步」重新配对，最多3次
  3. disable  关闭感应解锁  确认框自动点「立即关闭」

用法：
  python induction_unlock.py --serial 0123456789ABCDEF status
  python induction_unlock.py --serial 0123456789ABCDEF disable
  python induction_unlock.py --serial 0123456789ABCDEF enable
  python induction_unlock.py --serial 0123456789ABCDEF unpair \
      --bt-name 九号电动0011 --bt-addr 3C:CB:01:50:FE:30
"""
import argparse
import json
import re
import subprocess
import sys
import time

import uiautomator2 as u2

APP_PKG = 'cn.ninebot.ninebot'
DEFAULT_BT_NAME = '九号电动0011'
DEFAULT_BT_ADDR = '3C:CB:01:50:FE:30'


def sh(cmd, timeout=30):
    # adb 输出是 UTF-8（蓝牙名含 emoji）；显式指定，别让系统 GBK 默认解码炸掉
    return subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace",
                          timeout=timeout, shell=False).stdout


VERBOSE_HOOK = None   # 压力脚本等宿主可挂 printf_script，把详细日志收进 script_log


def vlog(msg):
    """详细过程日志：挂了 VERBOSE_HOOK（压力脚本）只写宿主日志（避免控制台重复打印）；
    未挂钩（CLI 单独使用）直接打印到控制台。"""
    line = '[induction] ' + str(msg)
    if VERBOSE_HOOK:
        try:
            VERBOSE_HOOK(line)
        except Exception:
            pass
    else:
        print(line)


def dumpsys_bonded(serial):
    """只解析 Bonded devices: 段下的设备行（形如 'ADDR [ DUAL ] 名称'）"""
    out = sh(['adb', '-s', serial, 'shell', 'dumpsys bluetooth_manager'], 30)
    if 'Bonded devices:' not in out:
        return []
    lines = []
    for ln in out.split('Bonded devices:')[1].splitlines():
        if re.match(r'\s*[0-9A-Fa-f:]{17}\s+\[', ln):
            lines.append(ln.strip())
        elif lines:
            break
    return lines


class App:
    def __init__(self, serial):
        self.d = u2.connect(serial)
        self.serial = serial

    def texts(self):
        try:
            return [x.attrib.get('text', '') for x in self.d.xpath('//*[@text]').all()]
        except Exception:
            return []

    def click(self, t, timeout=5):
        if self.d(text=t).wait(timeout=timeout):
            self.d(text=t).click()
            return True
        return False

    def exists(self, t, timeout=2):
        # 只用精确匹配！textContains 会被描述文案「开启感应解锁后，携带手机…」误命中
        return self.d(text=t).exists

    def ensure_app(self):
        vlog('拉起/确认九号APP前台')
        self.d.app_start(APP_PKG)
        time.sleep(3)

    # ---------- 页面定位 ----------
    def on_home(self):
        # 用底部 Tab「车控」判定首页（「更多功能」「感应解锁」在快捷功能定义的拖拽区里也有同名项）
        return self.d(text='车控').exists

    def on_induction_page(self):
        """功能页判定：标题 + 页内特征文字（按钮可能在折叠区，不作为判据）"""
        return (self.d(text='感应解锁3.0').exists
                and (self.d(text='使用指南').exists
                     or self.d(text='解锁速度优化').exists))

    def go_induction(self):
        """从任意界面回到「感应解锁3.0」功能页。
        首页有两种布局：卡片布局有「感应解锁3.0」卡片；旧布局（未连BLE时）有「感应解锁」卡片
        （点文字区进功能页，点图标区会进使用指南——别踩）。"""
        self.ensure_app()
        for _ in range(5):
            if self.on_induction_page():
                break
            if self.on_home():
                el = self.d(text='感应解锁3.0')
                if not el.exists:
                    el = self.d(text='感应解锁')
                if el.exists:
                    vlog('首页点感应解锁卡片(第{}次尝试)'.format(_ + 1))
                    self.d.click(*el.center())
                    time.sleep(2)
                    continue
            vlog('back 退出当前页(第{}次尝试)'.format(_ + 1))
            self.d.press('back')
            time.sleep(1.5)
            if not self.on_home() and not self.on_induction_page():
                self.ensure_app()   # back 可能退出 APP，重新拉起
        if not self.on_induction_page():
            raise RuntimeError('未能进入感应解锁功能页，当前: %s' % self.texts())
        self._scroll_to_button()
        return True

    def _scroll_to_button(self):
        for i in range(5):
            if self.exists('关闭感应解锁') or self.exists('开启感应解锁'):
                if i:
                    vlog('滚动{}次后找到底部按钮'.format(i))
                return True
            vlog('下拉找底部按钮(第{}次)'.format(i + 1))
            self.d.swipe(0.5, 0.75, 0.5, 0.2)
            time.sleep(1)
        raise RuntimeError('感应解锁页未滚动到「关闭/开启感应解锁」按钮')

    # ---------- 状态 ----------
    def state(self):
        """返回 on(已开启,按钮=关闭感应解锁) / off(已关闭,按钮=开启感应解锁)，均为精确匹配"""
        if self.d(text='关闭感应解锁').exists:
            return 'on'
        if self.d(text='开启感应解锁').exists:
            return 'off'
        return 'unknown'

    # ---------- 操作 ----------
    def disable(self):
        self.go_induction()
        if self.state() != 'on':
            return {'ok': False, 'msg': f'当前状态={self.state()}，无需关闭或状态未知'}
        self.click('关闭感应解锁')
        time.sleep(1.5)
        if not self.click('立即关闭', timeout=8):
            return {'ok': False, 'msg': '未弹出「立即关闭」确认框'}
        for _ in range(10):
            time.sleep(1)
            if self.state() == 'off':
                self._shot('induction_disabled.png')
                return {'ok': True, 'msg': '感应解锁已关闭（按钮=开启感应解锁）'}
        return {'ok': False, 'msg': '关闭后状态未变化', 'page': self.texts()}

    def _final_state_ok(self, bt_addr):
        """兜底判定：APP按钮=开启态 且 系统配对表里有目标地址"""
        if not bt_addr:
            return False
        try:
            if self.state() != 'on':
                self.go_induction()
        except Exception:
            pass
        if self.state() != 'on':
            return False
        for _ in range(6):
            if bt_addr in '\n'.join(dumpsys_bonded(self.serial)):
                return True
            time.sleep(1)
        return False

    # ---------- 通用异常恢复 ----------
    SAFE_DISMISS_TEXTS = ['取消', '关闭', '稍后', '以后再说', '下次再说', '我知道了',
                          '知道了', '忽略', '拒绝', '不允许', '暂不更新', '以后更新',
                          '暂不开启', '取消安装', '下次提醒']
    # 白名单原则：只点"放弃/关闭"类安全按钮；绝不碰 确定/允许/配对/解除绑定/立即关闭 等有副作用的

    def dismiss_popups(self, max_rounds=2):
        """清理系统/APP 弹窗：只点白名单按钮（取消/稍后/我知道了...），返回点过的文字。"""
        clicked = []
        for _ in range(max_rounds):
            hit = False
            for t in self.SAFE_DISMISS_TEXTS:
                for el in self.d.xpath('//*[@text="{}"]'.format(t)).all():
                    try:
                        vlog('清理弹窗: 点击「{}」'.format(t))
                        self.d.click(*el.center())
                        clicked.append(t)
                        hit = True
                        time.sleep(0.6)
                    except Exception:
                        continue
            if not hit:
                break
        return clicked

    def current_pkg(self):
        try:
            return self.d.app_current().get('package', '')
        except Exception:
            return ''

    def recover(self, max_back=5):
        """通用自救：清弹窗 → 不在九号APP就拉起 → back 逐层退出异常页 → 回到首页/功能页。"""
        vlog('自救开始: pkg={}'.format(self.current_pkg()))
        self.dismiss_popups()
        if self.current_pkg() != APP_PKG:
            vlog('不在九号APP，重新拉起')
            self.ensure_app()
            time.sleep(1)
            self.dismiss_popups()
        for _ in range(max_back):
            if self.on_home() or self.on_induction_page():
                break
            self.d.press('back')
            time.sleep(1.2)
            self.dismiss_popups()
            if self.current_pkg() != APP_PKG:
                vlog('back 后离开APP，重新拉起')
                self.ensure_app()
                time.sleep(1)
        self.dismiss_popups()
        ok = self.on_home() or self.on_induction_page()
        vlog('自救结束: 回到首页/功能页={}'.format(ok))
        return ok

    def _expand_notif(self):
        subprocess.run(['adb', '-s', self.serial,
                        'shell', 'cmd statusbar expand-notifications'],
                       capture_output=True, timeout=15)

    def _pair_via_dialog_or_notif(self, bt_name):
        """配对弹窗出现形式有两种：系统对话框 / 通知栏通知。
        单进程内完成 发现->点击，避免跨命令 RPC 延迟错过短命弹窗。
        返回 True=已点下「配对」。"""
        # 分支A：系统对话框直接出现
        vlog('等系统配对弹窗(4s)')
        if self.click('配对', timeout=4):
            vlog('配对弹窗形态=系统对话框「要与{}配对吗」→ 已点【配对】'.format(bt_name))
            self.pair_form = '系统对话框'
            return True
        # 分支B：通知栏「配对请求」通知
        vlog('对话框未出现，拉通知栏找「配对请求」')
        self._expand_notif()
        time.sleep(1)
        n = self.d(textContains=bt_name)
        if n.wait(timeout=4):
            vlog('配对弹窗形态=通知栏「配对请求」→ 点通知唤出对话框')
            n.click()
            time.sleep(1.5)
            ok = self.click('配对', timeout=6)
            if ok:
                self.pair_form = '通知栏'
            vlog('弹窗出现并点「配对」' if ok else '点通知后弹窗未出现')
            return ok
        vlog('通知栏也无配对通知')
        return False

    def enable(self, max_retry=3, bt_addr=DEFAULT_BT_ADDR, bt_name=DEFAULT_BT_NAME):
        """开启感应解锁，兼容两种前置：
          - 已取消配对（按钮可能仍为 on，但系统无配对）→ 先 disable 再走开启流程触发配对
          - 未取消配对（按钮 off 且已配对）→ 直接开启，无需配对弹窗
        日志会明确打印「开启方式」与「配对方式」。
        """
        self.go_induction()
        st = self.state()
        bonded = dumpsys_bonded(self.serial)
        paired = bool(bt_addr) and bt_addr in '\n'.join(bonded)
        vlog('===== 开启感应解锁流程开始 =====')
        vlog('当前APP按钮状态={}（on=功能开启态/off=关闭态）；系统配对表={}'.format(
            st, '已含目标设备' if paired else '无目标设备'))
        method = '未知'
        if st == 'on':
            if paired:
                self._shot('induction_already_on.png')
                method = '无需操作：功能本就是开启态，且蓝牙已配对'
                vlog('开启方式判定: ' + method)
                return {'ok': True, 'msg': method, 'method': method, 'path': 'noop'}
            # on 但配对丢失：关闭→开启 才能重新触发配对弹窗
            method = '重配对流程（APP显示开启但配对丢失 → 先关闭 → 再开启 → 系统配对）'
            vlog('开启方式判定: ' + method)
            r = self.disable()
            vlog('先关闭的结果: {}'.format(r.get('msg')))
            if not r['ok']:
                return {'ok': False, 'msg': '重配对前关闭失败：' + r['msg'],
                        'method': method + '（关闭步骤失败）'}
            # 关闭后页面布局变化，重新滚到按钮位置
            self.go_induction()
            st = self.state()
        else:
            method = '常规开启（功能当前关闭，直接点开启；蓝牙已配对则无配对弹窗）'
            if not paired:
                method = '常规开启 + 蓝牙配对（功能当前关闭且未配对 → 会弹系统配对）'
            vlog('开启方式判定: ' + method)
        # 此时应为 off，且可能因刚取消配对/关闭导致按钮离开视野
        if st != 'off':
            self.go_induction()
            st = self.state()
        if st != 'off':
            return {'ok': False, 'msg': f'无法定位到「开启感应解锁」按钮(state={st})',
                    'method': method, 'page': self.texts()}
        if not self.click('开启感应解锁'):
            return {'ok': False, 'msg': '点击「开启感应解锁」失败', 'method': method,
                    'page': self.texts()}
        vlog('第1步：已点「开启感应解锁」按钮')
        time.sleep(2)
        # 权限引导页 → 下一步
        if self.click('下一步', timeout=8):
            vlog('第2步：已通过权限引导页（点「下一步」）')
        # 可能出现「开始配对」中转页
        time.sleep(1.5)
        if self.click('开始配对', timeout=5):
            vlog('第3步：已进入「开始配对」中转页并点击')
        time.sleep(1)
        log = []
        paired_ok = False
        pair_way = '未走到配对环节'
        for attempt in range(1, max_retry + 1):
            vlog(f'--- 配对尝试 {attempt}/{max_retry} ---')
            # 分支A：已配对（无需系统配对框）→ 直接弹「感应解锁已开启」
            if self.d(textContains='感应解锁已开启').wait(timeout=5):
                log.append(f'a{attempt}: 直接弹出「感应解锁已开启」→ 点「完成」')
                pair_way = '无需系统配对弹窗（设备此前已配对，开启后直接生效）'
                self.click('完成', timeout=5)
                paired_ok = True
                break
            if self._pair_via_dialog_or_notif(bt_name):
                log.append(f'a{attempt}: 已点「配对」（形态={self.pair_form}）')
                pair_way = '系统{}点「配对」'.format(self.pair_form)
                time.sleep(1.5)
                if self.d(textContains='感应解锁已开启').wait(timeout=12):
                    self.click('完成', timeout=5)
                    log.append(f'a{attempt}: 配对→「感应解锁已开启」→ 点「完成」')
                    paired_ok = True
                    break
                # 弹窗可能因系统慢没等到，先看实际状态再定
                if self._final_state_ok(bt_addr):
                    log.append(f'a{attempt}: 成功弹窗没等到，但兜底校验确认已开启+已配对')
                    pair_way += '（成功弹窗未捕获，兜底校验确认）'
                    paired_ok = True
                    break
                log.append(f'a{attempt}: 点配对后未见成功提示')
            else:
                log.append(f'a{attempt}: 配对弹窗/通知均未出现')
            # 失败：不回退，收起通知栏后重新触发配对
            self.d.press('back')
            time.sleep(1)
            if attempt < max_retry:
                if not (self.click('开始配对', timeout=5) or self.click('下一步', timeout=5)):
                    log.append(f'a{attempt}: 开始配对/下一步均不可点，中止')
                    break
        if not paired_ok:
            # 重试用尽前做兜底：可能配对早已成功只是弹窗没抓到
            try:
                self.go_induction()
            except Exception:
                pass
            if self._final_state_ok(bt_addr):
                log.append('兜底校验: 状态开启+已配对 -> 判定成功')
                pair_way = pair_way if pair_way != '未走到配对环节' else '弹窗未捕获，靠兜底校验确认'
                paired_ok = True
            else:
                vlog('===== 开启流程结束: 失败（重试已用尽）=====')
                return {'ok': False, 'msg': '开启失败（重试已用尽）', 'log': log,
                        'method': method, 'pair_way': pair_way}
        try:
            self.go_induction()
        except Exception:
            vlog('===== 开启流程结束: 已开启，但未能回读按钮状态 =====')
            return {'ok': True, 'msg': '已开启，但未能回读按钮状态', 'log': log,
                    'method': method, 'pair_way': pair_way}
        st = self.state()
        addr_ok = False
        for _ in range(6):  # 蓝牙栈同步有延迟，轮询确认
            if bt_addr and bt_addr in '\n'.join(dumpsys_bonded(self.serial)):
                addr_ok = True
                break
            time.sleep(1)
        self._shot('induction_enabled.png')
        ok = (st == 'on')
        vlog('===== 开启流程结束 =====')
        vlog('开启方式: {}'.format(method))
        vlog('配对方式: {}'.format(pair_way))
        vlog('最终状态: APP按钮={} 系统配对={}'.format(
            st, '已含目标设备' if addr_ok else '未含目标设备'))
        return {'ok': ok, 'state': st, 'bonded_has_addr': addr_ok,
                'method': method, 'pair_way': pair_way,
                'msg': '开启成功（方式：{}；配对：{}）'.format(method, pair_way),
                'msg': '开启成功' if ok else '开启失败', 'log': log}

    def unpair(self, bt_name=DEFAULT_BT_NAME, bt_addr=DEFAULT_BT_ADDR):
        """前置：感应解锁已开启 + 系统配对存在。然后经设置页取消配对。"""
        vlog('unpair 开始: bt_name={} bt_addr={}'.format(bt_name, bt_addr))
        vlog('取消配对方式: 蓝牙设置页 UI 操作（设备详情 → 取消保存 → 与设备取消配对）')
        self.go_induction()
        st = self.state()
        bonded = dumpsys_bonded(self.serial)
        vlog('unpair 前置: APP状态={} 配对表={}条'.format(st, len(bonded)))
        if st != 'on':
            return {'ok': False, 'msg': f'前置不满足：感应解锁状态={st}（必须已开启）'}
        if bt_addr not in '\n'.join(bonded):
            return {'ok': False, 'msg': f'前置不满足：{bt_addr} 不在系统配对列表中'}
        # 打开蓝牙设置页（先杀掉设置应用残留任务栈——否则 am start 只会把残留的 WLAN 等页面带到前台）
        vlog('force-stop 设置应用并打开蓝牙设置页')
        sh(['adb', '-s', self.serial, 'shell', 'am force-stop com.android.settings'])
        time.sleep(1)
        sh(['adb', '-s', self.serial, 'shell',
            'am start -a android.settings.BLUETOOTH_SETTINGS'])
        time.sleep(3)
        # 找设备条目：页面可能加载慢/条目在折叠区，滚动+必要时重开页面，多轮重试
        el = None
        for attempt in range(4):
            e = self.d(textContains=bt_name)
            if e.wait(timeout=6):
                el = e
                vlog('找到设备条目(第{}次尝试)'.format(attempt + 1))
                break
            vlog('未找到条目(第{}次尝试)，滚动列表'.format(attempt + 1))
            self.d.swipe(0.5, 0.6, 0.5, 0.4)
            time.sleep(2)
            if attempt == 1:
                vlog('重开蓝牙设置页')
                sh(['adb', '-s', self.serial, 'shell', 'am force-stop com.android.settings'])
                time.sleep(1)
                sh(['adb', '-s', self.serial, 'shell',
                    'am start -a android.settings.BLUETOOTH_SETTINGS'])
                time.sleep(3)
        if el is None:
            return {'ok': False,
                    'msg': '蓝牙设置页未找到 {}（已重试滚动+重开页面）'.format(bt_name),
                    'page': self.texts()}
        vlog('点击设备条目')
        self.d.click(*el.center())
        time.sleep(2)
        if not self.click('取消保存', timeout=8):
            return {'ok': False, 'msg': '详情页未找到「取消保存」（可能点错条目）',
                    'page': self.texts()}
        vlog('已点「取消保存」，等确认框')
        time.sleep(1.5)
        if not self.click('与设备取消配对', timeout=8):
            return {'ok': False, 'msg': '未出现「与设备取消配对」确认按钮',
                    'page': self.texts()}
        vlog('已点「与设备取消配对」，轮询配对移除')
        time.sleep(1)
        # 蓝牙栈移除配对是异步的，轮询等待地址消失
        gone = False
        for i in range(8):
            time.sleep(1)
            if bt_addr not in '\n'.join(dumpsys_bonded(self.serial)):
                gone = True
                vlog('第{}次轮询: 配对已移除'.format(i + 1))
                break
        self._shot('induction_unpaired.png')
        return {'ok': gone,
                'msg': '取消配对成功' if gone else '取消配对后仍在配对列表，需复查',
                'page': self.texts()}

    def _shot(self, name):
        try:
            self.d.screenshot(f'ev/{name}')
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser(description='九号APP 感应解锁 三件套')
    ap.add_argument('--serial', default='0123456789ABCDEF')
    ap.add_argument('--bt-name', default=DEFAULT_BT_NAME)
    ap.add_argument('--bt-addr', default=DEFAULT_BT_ADDR)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('status', help='查状态（APP按钮 + 系统配对）')
    sub.add_parser('enable', help='开启感应解锁（兼容已/未取消配对）')
    sub.add_parser('disable', help='关闭感应解锁')
    sub.add_parser('unpair', help='取消配对（前置：已开启且已配对）')
    args = ap.parse_args()

    app = App(args.serial)
    if args.cmd == 'status':
        try:
            app.go_induction()
            st = app.state()
        except Exception as e:
            st = f'unknown ({e})'
        bonded = dumpsys_bonded(args.serial)
        res = {'app_state': st, 'bonded': bonded}
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return
    if args.cmd == 'disable':
        res = app.disable()
    elif args.cmd == 'enable':
        res = app.enable(bt_addr=args.bt_addr, bt_name=args.bt_name)
    elif args.cmd == 'unpair':
        res = app.unpair(args.bt_name, args.bt_addr)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(0 if res.get('ok') else 1)


if __name__ == '__main__':
    main()
