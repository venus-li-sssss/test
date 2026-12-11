# -*- coding: utf-8 -*-
"""组装 感应解锁循环压力 的 _business.py + spec.json，并调用 build_project.py 生成标准压力脚本"""
import os, re, sys

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts', 'induction_unlock.py')
OUT_DIR = r'D:\work\九号\感应解锁循环压力'

src = open(SRC, encoding='utf-8').read()
# 切出 sh/dumpsys_bonded/App 类（到 def main 之前）
start = src.index('def sh(')
end = src.index('\ndef main()')
embedded = src[start:end].rstrip()

business = '''# ==========================================================================================
# 感应解锁「取消配对→重配对」循环压力（录像取证）
# Layer1: ADB/录像/蓝牙配对表 + 九号APP 感应解锁控制（嵌入自 ninebot-project/scripts/induction_unlock.py，
#         含实测修过的坑：text精确匹配防描述文案误判、配对弹窗对话框/通知栏两形态、蓝牙栈异步轮询）
# Layer2/3: InductionDevice —— 前置(SN查蓝牙名+开启感应解锁) / 一轮(录像→取消配对→开启→录像结束→pull)
# Layer4: example —— 轮次循环 + 状态码统计 + final_report
# 用户口径：1)取消配对(前置必须开启且已配对) 2)开启感应解锁(兼容已/未取消配对) 3)关闭感应解锁
# 配对失败重试口径：失败不回退，原地再点「开始配对/下一步」重新触发，最多 3 次
# ==========================================================================================

import uiautomator2 as _u2
import json as _json
uiautomator2 = _u2
json = _json
u2 = _u2          # 嵌入段原文使用 u2.connect

# 嵌入段用到的方法默认值与常量（实际调用都显式传参，占位即可）
DEFAULT_BT_NAME = ""
DEFAULT_BT_ADDR = ""
APP_PKG = "cn.ninebot.ninebot"


################################## Layer 1: ADB + 录像 + 感应解锁控制（嵌入） ##################################

''' + embedded + '''

# _shot 落到 video_dir（yaml 可配），不再写 ev/
def _app_shot(self, name):
    try:
        self.d.screenshot(os.path.join(globals().get("video_dir", "video"), name))
    except Exception:
        pass
App._shot = _app_shot

# 把嵌入层的详细过程日志挂进 script_log
VERBOSE_HOOK = printf_script


def pull_video(serial, remote, local):
    """pull 取回，失败自动重试一次；把 adb stderr 打进脚本日志便于归因。"""
    err = ""
    for _ in range(2):
        r = subprocess.run(['adb', '-s', serial, 'pull', remote, local],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=120)
        if os.path.exists(local) and os.path.getsize(local) > 0:
            subprocess.run(['adb', '-s', serial, 'shell', 'rm', remote],
                           capture_output=True, timeout=15)
            return True
        err = (r.stderr or r.stdout or "").strip()
        time.sleep(3)
    try:
        printf_script("  pull失败: {} -> {} | adb: {}".format(remote, local, err[:300]))
    except Exception:
        pass
    return False


class Recorder(threading.Thread):
    """分段录像线程：单段到时限自动切下一段（一段接一段不断录），stop_and_pull 时全部取回。
    段名：/sdcard/<tag>_seg00.mp4、seg01...；
    本地：<video_dir>/<tag>_<开始时间>-<结束时间>_seg00.mp4..."""
    def __init__(self, serial, tag, video_dir, limit=170):
        threading.Thread.__init__(self, daemon=True)
        self.serial = serial
        self.tag = tag
        self.video_dir = video_dir
        self.limit = max(int(limit), 5)
        self.idx = 0
        self.proc = None
        self.remotes = []
        self.stop_flag = False
        self.t0 = 0.0
        self.start_ts = ""
        self.end_ts = ""

    def _start_one(self):
        remote = '/sdcard/{}_seg{:02d}.mp4'.format(self.tag, self.idx)
        # screenrecord 的 time-limit 硬上限 180，超了直接拒绝启动（实测踩坑）；轮转在 limit 秒由线程控制
        tl = min(self.limit + 5, 180)
        vlog('开录 seg{:02d} (单段上限{}s): {}'.format(self.idx, self.limit, remote))
        self.proc = subprocess.Popen(
            ['adb', '-s', self.serial, 'shell', 'screenrecord',
             '--time-limit', str(tl), remote],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not self.start_ts:
            self.start_ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        self.t0 = time.time()
        self.remotes.append(remote)
        time.sleep(1)

    def _stop_one(self):
        if not self.proc:
            return
        subprocess.run(['adb', '-s', self.serial, 'shell',
                        'pkill', '-l', 'INT', 'screenrecord'],
                       capture_output=True, timeout=15)
        try:
            self.proc.wait(timeout=15)
        except Exception:
            self.proc.kill()
        time.sleep(1.5)
        self.proc = None

    def run(self):
        self._start_one()
        while not self.stop_flag:
            if time.time() - self.t0 >= self.limit:
                vlog('seg{:02d} 达到{}s，切下一段'.format(self.idx, self.limit))
                self._stop_one()
                self.idx += 1
                self._start_one()
            time.sleep(1)

    def stop_and_pull(self):
        """停止录像并把所有分段 pull 回本地；返回本地绝对路径列表（失败的为 None）。"""
        self.stop_flag = True
        self._stop_one()
        self.join(timeout=20)
        self.end_ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        pulled = []
        for i, remote in enumerate(self.remotes):
            local = os.path.join(self.video_dir, '{}_{}-{}_seg{:02d}.mp4'.format(
                self.tag, self.start_ts, self.end_ts, i))
            if pull_video(self.serial, remote, local):
                pulled.append(os.path.abspath(local))
            else:
                pulled.append(None)
        return pulled


def addr_from_bonded(serial, bt_name):
    for ln in dumpsys_bonded(serial):
        m = re.match(r'([0-9A-Fa-f:]{17})\\s+\\[', ln)
        if m and bt_name in ln:
            return m.group(1).upper()
    return None


def sweep_phone_videos(serial, dest_dir):
    """扫手机 /sdcard 上残留的感应解锁录像：先 pull 回电脑，成功才删手机端（防存储积压也不丢证据）。
    返回本地路径列表（失败的为 None，远端文件保留待下次清理）。"""
    out = subprocess.run(['adb', '-s', serial, 'shell', 'ls /sdcard/'],
                         capture_output=True, text=True, encoding="utf-8",
                         errors="replace", timeout=30).stdout
    os.makedirs(dest_dir, exist_ok=True)
    names = [ln.strip() for ln in out.splitlines()
             if re.match(r'^(induction_|感应解锁循环).*\\.mp4$', ln.strip())]
    result = []
    for n in names:
        local = os.path.join(dest_dir, 'leftover_' + n)
        ok = pull_video(serial, '/sdcard/' + n, local)
        result.append(os.path.abspath(local) if ok else None)
    if names:
        printf_script("  清理手机残留录像: {} 个，拉回成功 {}".format(
            len(names), sum(1 for x in result if x)))
    return result


################################## Layer 2/3: 设备与流程 ##################################

class InductionDevice():
    def __init__(self, serial, video_dir, rec_time_limit, max_retry):
        self.serial = serial
        self.video_dir = video_dir
        self.rec_time_limit = int(rec_time_limit)
        self.max_retry = int(max_retry)
        self.app = App(serial)
        self.bt_name = ""
        self.bt_addr = ""
        self.ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

    # ---------- 前置：SN 查蓝牙名 + 确保开启且已配对 ----------
    def read_device_serial(self):
        """回首页 → 更多功能 → 找「设备信息」**设置行**（页面顶部快捷功能定义区有同名拖拽项，
        点了没反应，必须逐个点击+验证直到出现「设备序列号」）→ 读序列号（13~15位大写字母数字）。"""
        d = self.app.d
        self.app.ensure_app()
        for _ in range(4):
            if self.app.on_home():
                break
            d.press('back')
            time.sleep(1.2)
        if not self.app.on_home():
            raise RuntimeError('回不到首页（找不到底部「车控」Tab）')
        el = d(text='更多功能')
        if not el.wait(timeout=8):
            raise RuntimeError('首页未找到「更多功能」卡片')
        d.click(*el.center())
        time.sleep(2)
        # 「设备信息」会出现多次（快捷功能定义拖拽候选 + 真正设置行），逐个点击验证；
        # 点错（如落到解绑页）立即 back 退出再试下一个
        for sweep in range(6):
            for el2 in d.xpath('//*[@text="设备信息"]').all():
                try:
                    d.click(*el2.center())
                except Exception:
                    continue
                time.sleep(2)
                if d(text='设备序列号').wait(timeout=3):
                    break
                if d(textContains='解绑前请阅读').exists or d(text='解除绑定').exists:
                    printf_script("  [guard] 误入解绑页，back 退出")
                    d.press('back')
                    time.sleep(1.5)
                    continue
            if d(text='设备序列号').exists:
                break
            d.swipe(0.5, 0.75, 0.5, 0.25)
            time.sleep(1)
        if not d(text='设备序列号').exists:
            raise RuntimeError('「更多功能」页找不到可进入的「设备信息」设置行')
        time.sleep(1)
        for x in d.xpath('//*[@text]').all():
            t = (x.attrib.get('text') or '').strip()
            if re.match(r'^[0-9A-Z]{13,15}$', t):
                return t
        raise RuntimeError('未匹配到序列号文本')

    def resolve_bt(self):
        sn = self.read_device_serial()
        derived = str(globals().get("bt_prefix", "九号电动")) + sn[-4:]
        want = str(globals().get("bt_name", "") or "")
        name = want or derived
        if want and want != derived:
            printf_script("⚠️ 期望蓝牙名[{}]与SN推导[{}]不一致，以期望为准（SN后4位={}）".format(
                want, derived, sn[-4:]))
        addr = str(globals().get("bt_addr", "") or "") or addr_from_bonded(self.serial, name)
        printf_script("SN={}  蓝牙名={}  地址={}".format(sn, name, addr or "(未配对)"))
        return name, addr

    def precondition(self):
        self.bt_name, self.bt_addr = self.resolve_bt()
        res = self.app.enable(bt_addr=self.bt_addr, bt_name=self.bt_name,
                              max_retry=self.max_retry)
        printf_script("前置-开启感应解锁: {}".format(res.get("msg")))
        if not res.get("ok"):
            raise SystemExit("前置失败，中止: {}".format(res.get("msg")))
        self.bt_addr = self.bt_addr or addr_from_bonded(self.serial, self.bt_name)
        if not self.bt_addr:
            raise SystemExit("配对成功但未解析出蓝牙地址，中止")

    # ---------- 异常恢复包装：步骤异常 -> 通用自救(清弹窗/回APP/回首页) -> 重试一次 ----------
    def _with_recover(self, name, fn):
        try:
            return fn()
        except Exception as e:
            printf_script("  [{}] 异常: {}；尝试自救后重试一次".format(name, repr(e)[:200]))
            try:
                self.app.recover()
                time.sleep(2)
                return fn()
            except Exception as e2:
                printf_script("  [{}] 自救后仍失败: {}".format(name, repr(e2)[:200]))
                raise

    # ---------- 一轮：录像 → 取消配对 → 开启 → 录像结束 → pull ----------
    def one_round(self, round_no):
        t0 = time.time()
        rec = {"round": round_no}
        tag = "感应解锁循环_{:03d}".format(round_no)
        # 分段录像：单段到 rec_time_limit 自动切下一段，全程不断录
        recd = Recorder(self.serial, tag, self.video_dir, self.rec_time_limit)
        recd.start()
        rec["recording"] = True
        try:
            # 每步开工前先自救一遍（清弹窗/回APP/回首页），把上一轮遗留状态清干净
            self.app.recover()
            printf_script("  轮前状态: APP按钮={} 系统配对={}条".format(
                self.app.state(), len(dumpsys_bonded(self.serial))))
            r1 = self._with_recover('取消配对', lambda: self.app.unpair(self.bt_name, self.bt_addr))
            rec["unpair_ok"] = bool(r1.get("ok"))
            rec["unpair_msg"] = r1.get("msg")
            printf_script("  取消配对: {}".format(rec["unpair_msg"]))

            r2 = self._with_recover('开启感应解锁',
                                    lambda: self.app.enable(bt_addr=self.bt_addr, bt_name=self.bt_name,
                                                            max_retry=self.max_retry))
            rec["enable_ok"] = bool(r2.get("ok"))
            rec["enable_msg"] = r2.get("msg")
            rec["enable_log"] = r2.get("log")
            rec["enable_method"] = r2.get("method")
            rec["pair_way"] = r2.get("pair_way")
            printf_script("  开启方式: {}".format(r2.get("method")))
            printf_script("  配对方式: {}".format(r2.get("pair_way")))
            printf_script("  开启结果: {}".format(r2.get("msg")))
        except Exception:
            printf_script("  轮内异常:\\n{}".format(traceback.format_exc()))
            rec["videos"] = recd.stop_and_pull()
            rec["recording"] = False
            return {"statuscode": 500, "reason": "脚本异常", "detail": rec,
                    "duration": round(time.time() - t0, 1)}
        rec["videos"] = recd.stop_and_pull()
        rec["recording"] = False
        rec["video_pulled"] = all(v is not None for v in rec["videos"]) and len(rec["videos"]) > 0
        rec["video"] = rec["videos"][0]
        rec["duration"] = round(time.time() - t0, 1)
        printf_script("  录像分段取回: {} 个".format(len(rec["videos"])))
        for v in rec["videos"]:
            if v:
                printf_script("    视频: {} ({} KB)".format(v, os.path.getsize(v) // 1024))
            else:
                printf_script("    视频: <该段取回失败，已留在手机上，退出清理时会再拉>")
        if not rec["video_pulled"]:
            printf_fail("  有分段未取回：{}".format(rec["videos"]))

        if rec.get("unpair_ok") and rec.get("enable_ok") and rec.get("video_pulled"):
            return {"statuscode": 200, "reason": "pass", "detail": rec,
                    "duration": rec["duration"]}
        reason = []
        if not rec.get("unpair_ok"):
            reason.append("取消配对失败")
        if not rec.get("enable_ok"):
            reason.append("开启失败")
        if not rec.get("video_pulled"):
            reason.append("录像未取回")
        return {"statuscode": 201, "reason": "；".join(reason) or "fail", "detail": rec,
                "duration": rec["duration"]}

    def close(self):
        """框架退出钩子（Ctrl+C/异常/--once 都会走到）：扫一遍手机残留录像，拉回即删。"""
        try:
            sweep_phone_videos(self.serial, self.video_dir)
        except Exception:
            printf_script("退出清理手机录像失败（不影响测试结果）")


################################## Layer 4: example 主循环 ##################################

class example():
    def __init__(self, _device_version="", _pressure_name="", _pressure_version=1, wait_time=None):
        self.device_version = _device_version or globals().get("_device_version", "")
        self.pressure_name = _pressure_name or globals().get("_pressure_name", "")
        self.pressure_version = _pressure_version or globals().get("_pressure_version", 1)
        self.wait_time = int(globals().get("wait_time", 5) if wait_time is None else wait_time)
        self.fail_stop_flag = bool(globals().get("fail_stop_flag", False))
        self.simulate = bool(globals().get("simulate", False))
        self.max_rounds = int(globals().get("rounds", 0) or 0)
        # 每次运行建一个时间戳总目录：<运行目录>/<时间戳>/，里面 log/=日志、video/=视频
        base_dir = os.path.dirname(os.path.abspath(str(globals().get("video_dir", "video")))) or "."
        self.run_dir = os.path.join(base_dir, datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
        os.makedirs(os.path.join(self.run_dir, "log"), exist_ok=True)
        os.makedirs(os.path.join(self.run_dir, "video"), exist_ok=True)
        self.video_dir = os.path.join(self.run_dir, "video")
        # 框架日志重定向到本次运行目录（Make_File 按当时 log_dir 建文件，这里重建）
        globals()["log_dir"] = os.path.join(self.run_dir, "log")
        globals()["script"] = Make_File("script")
        globals()["fail"] = Make_File("fail")
        self.phone_serial = str(globals().get("phone_serial", "") or "")
        self.max_retry = int(globals().get("max_retry", 3) or 3)
        self.rec_time_limit = int(globals().get("rec_time_limit", 178) or 178)

        self.run_times = 0
        self.pass_times = self.fail_times = self.err_times = 0
        self.round_dur = 0.0
        self.total = {}
        self.device = None

        printf_script("=" * 90)
        printf_script("{} V{}  设备版本: {}".format(self.pressure_name, self.pressure_version,
                                              self.device_version or "(未填写)"))
        printf_script("手机SN: {}  轮数上限: {}  录像目录: {}".format(
            self.phone_serial or "(SIM)",
            self.max_rounds if self.max_rounds else "无限(Ctrl+C退出)",
            os.path.abspath(self.video_dir)))
        printf_script("录像单段上限: {}s（adb screenrecord 180s 硬限制留余量）".format(self.rec_time_limit))

        if self.simulate:
            printf_script("[SIM] 无硬件自检模式：不连手机，只验证循环/统计/日志/录像命名链路")
            return
        if not self.phone_serial:
            raise SystemExit("device.yaml 缺 phone_serial（手机 adb 序列号）")
        self.device = InductionDevice(self.phone_serial, self.video_dir,
                                      self.rec_time_limit, self.max_retry)
        # 开跑前先清一遍手机残留录像（上次异常中断可能留下），先拉回再删
        sweep_phone_videos(self.phone_serial, self.video_dir)
        printf_script("-" * 90)
        printf_script("前置：查SN确认蓝牙名 → 打开感应解锁")
        self.device.precondition()   # 只跑一次；失败直接中止
        printf_script("前置完成: 蓝牙名={} 地址={}".format(self.device.bt_name, self.device.bt_addr))

    def run(self):
        if self.simulate:
            time.sleep(1)
            return {"statuscode": 200, "reason": "sim pass",
                    "detail": {"round": self.run_times, "sim": True},
                    "duration": 1.0}
        return self.device.one_round(self.run_times)

    def handle_by_result(self, res):
        code = res.get("statuscode")
        if code == 200:
            return 200
        if code == 201:
            detail = res.get("detail") or {}
            vids = [v for v in (detail.get("videos") or []) if v]
            printf_fail("[轮次 {}] FAIL: {}  detail={}".format(
                self.run_times, res.get("reason"), _json.dumps(res.get("detail", {}), ensure_ascii=False)))
            if self.fail_stop_flag:
                printf_script("fail_stop_flag=True 且出现 FAIL -> 停止脚本，保留现场")
                printf_script("现场保留-本轮录像已取回电脑 {} 个:".format(len(vids)))
                for v in vids:
                    printf_script("  {}".format(v))
                printf_script("现场保留-手机端残留录像将在退出清理时拉回电脑后删除")
                sys.exit(0)
            return 201
        printf_fail("[轮次 {}] ERR({}): {} ".format(self.run_times, code, res.get("reason")))
        return code

    def stop_by_result(self, res):
        return False

    def statistics(self, detail=True):
        rate = "{:.2f}%".format(self.pass_times / self.run_times * 100) if self.run_times else "0.00%"
        printf_script("-" * 90)
        printf_script("累计: 总轮次={} PASS={} FAIL={} ERR={} 通过率={} 本轮耗时={}s".format(
            self.run_times, self.pass_times, self.fail_times, self.err_times,
            rate, self.round_dur))
        self.total = dict(run=self.run_times, pass_times=self.pass_times,
                          fail_times=self.fail_times, err_times=self.err_times, rate=rate)
        return self.total

    def one_operation(self):
        self.run_times += 1
        printf_script("=" * 90)
        printf_script("[轮次 {}] 录像 → 取消配对 → 打开感应解锁 → 录像结束".format(self.run_times))
        t0 = time.perf_counter()
        try:
            res = self.run()
        except Exception:
            res = {"statuscode": 500, "reason": "脚本异常: {}".format(traceback.format_exc())}
        self.round_dur = round(time.perf_counter() - t0, 3)
        code = res.get("statuscode")
        if code == 200:
            self.pass_times += 1
        elif code == 201:
            self.fail_times += 1
        else:
            self.err_times += 1
        self.handle_by_result(res)
        self.statistics()
        self.stop_by_result(res)
        if self.max_rounds and self.run_times >= self.max_rounds:
            printf_script("已跑满 rounds={} 轮，退出".format(self.max_rounds))
            sys.exit(0)
        if self.wait_time:
            printf_script("等待 {}s 后进入下一轮".format(self.wait_time))
            time.sleep(self.wait_time)

    def final_report(self):
        printf_script("")
        printf_script("=" * 90)
        printf_script("最终报告：{} V{}  设备版本: {}".format(self.pressure_name, self.pressure_version,
                                                     self.device_version or "(未填写)"))
        printf_script("压测轮次: {}    日志目录: {}".format(self.run_times, os.path.abspath(
            globals().get("log_dir", "log"))))
        printf_script("录像目录: {}".format(os.path.abspath(self.video_dir)))
        printf_script("-" * 90)
        total = self.statistics(detail=False)
        conclusion = "PASS" if (total["run"] and total["fail_times"] == 0 and total["err_times"] == 0) else "FAIL"
        printf_script("结论: {}".format(conclusion))
        try:
            xl = xl_log({"_device_version": self.device_version,
                         "_pressure_name": self.pressure_name,
                         "_pressure_version": self.pressure_version},
                        {"总轮次": total["run"], "PASS": total["pass_times"],
                         "FAIL": total["fail_times"], "ERR": total["err_times"],
                         "PASS RATE": total["rate"]}, [])
            xl.printf()
            printf_script("统计表: {}".format(xl.statistic_log_path))
        except Exception:
            printf_script("写 xlsx 统计失败（不影响结论）: {}".format(traceback.format_exc()))
        printf_script("=" * 90)

    def close(self):
        pass
'''

os.makedirs(OUT_DIR, exist_ok=True)
bp = os.path.join(OUT_DIR, '_business.py')
open(bp, 'w', encoding='utf-8', newline='\n').write(business)

spec = {
    "scenario": "感应解锁取消配对重配对压力",
    "version": "1",
    "out_dir": OUT_DIR.replace('\\', '/'),
    "business_file": "_business.py",
    "embed_file": "",
    "embed_name": "",
    "common": {
        "wait_time": 5,
        "fail_stop_flag": True,
        "_device_version": "",
        "_pressure_name": "感应解锁取消配对重配对压力",
        "_pressure_version": 1
    },
    "extra": {
        "phone_serial": "0123456789ABCDEF",
        "bt_name": "",
        "bt_prefix": "九号电动",
        "bt_addr": "",
        "video_dir": "video",
        "rec_time_limit": 178,
        "max_retry": 3,
        "rounds": 0,
        "simulate": False,
        "log_dir": "log"
    }
}
sp = os.path.join(OUT_DIR, 'spec.json')
open(sp, 'w', encoding='utf-8').write(__import__('json').dumps(spec, ensure_ascii=False, indent=2))
print('business + spec written to', OUT_DIR)

# 调 build_project 生成脚本与 device.yaml，然后覆写为「全注释版」device.yaml
# 定位 pressure-test skill 的 build_project.py（本地 workspace 与 GitHub 仓库布局一致：skills/<x>/scripts/）
_here = os.path.dirname(os.path.abspath(__file__))
_skills_root = os.path.dirname(os.path.dirname(_here))  # skills/ 或仓库根
_bp_dir = os.path.join(_skills_root, 'pressure-test', 'scripts')
if not os.path.isfile(os.path.join(_bp_dir, 'build_project.py')):
    raise SystemExit('未找到 build_project.py，请在 pressure-test skill 同级目录下运行，或手动指定 _bp_dir')
sys.path.insert(0, _bp_dir)
import build_project as _bp
_bp.build(sp)
print('build_project done')

COMMENTED_YAML = '''# ==============================================================================
# 感应解锁取消配对重配对压力 - 配置文件（device.yaml）
# 改完保存即可，下次运行自动生效（脚本启动时读本文件，不用重新生成）
# 注意：如果重新执行 build_project.py 会覆盖本文件，改动前请同步到 spec.json
# ==============================================================================

# ---------------- 通用配置（压测框架字段） ----------------
wait_time: 5            # 每轮结束后的等待秒数（轮与轮之间歇多久），0=不歇直接跑下一轮
fail_stop_flag: true    # 失败是否停止：true=某轮 FAIL（重试用尽）→ 该轮录像已取回电脑 → 立即停止保留现场
                        #              false=记一次 FAIL 继续跑下一轮（适合无人值守长跑）
log_dir: "log"          # 日志子目录名（实际位置：每次运行的时间戳目录下 <时间戳>/log/，含 script/fail/统计xlsx）
simulate: false         # true=无硬件自检模式（不连手机，只验证循环/统计/录像命名链路）；false=真机
_device_version: ""     # 被测设备固件版本备注（随意填，会显示在最终报告里，如 "QDM562_0765"）
_pressure_name: "感应解锁取消配对重配对压力"
_pressure_version: 1

# ---------------- 场景配置（本脚本专用） ----------------
phone_serial: "0123456789ABCDEF"   # 手机 adb 序列号（adb devices 命令里显示的那串），必填
bt_name: ""             # 期望蓝牙名，如 "九号电动0011"；留空=自动按 车辆SN后4位 推导（SN 在 APP 设备信息页可查）
bt_prefix: "九号电动"    # 蓝牙名前缀（bt_name 留空时用：bt_prefix + SN后4位 = 蓝牙名）
bt_addr: ""             # 蓝牙地址，如 "3C:CB:01:50:FE:30"；留空=运行时从系统蓝牙配对表按蓝牙名自动解析
video_dir: "video"      # 视频子目录名（实际位置：<时间戳>/video/，每轮录像文件名自带起止时间戳和段号）
rec_time_limit: 178     # 录像单段最长秒数（adb screenrecord 硬上限 180；单轮超过它自动无缝切 seg01/seg02...）
max_retry: 3            # 开启感应解锁时配对失败的重试次数（失败不回退，原地再点「开始配对」重新触发）
rounds: 0               # 轮数上限：0=无限循环（Ctrl+C 退出并打最终报告）；N=跑满 N 轮自动退出

# ---------------- 常见改法速查 ----------------
# 换手机            → 改 phone_serial
# 手动指定蓝牙名     → bt_name 填完整名（如 "九号电动0011"），bt_prefix 可不动
# 跑 10 轮自动停     → rounds: 10
# 失败不停继续跑     → fail_stop_flag: false
# 先无硬件自检       → 命令行运行时加 --sim --once 1（不改本文件）
# 临时改轮间等待     → 命令行运行时加 --wait 10
'''
open(os.path.join(OUT_DIR, 'device.yaml'), 'w', encoding='utf-8').write(COMMENTED_YAML)
print('commented device.yaml written')
