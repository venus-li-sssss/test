#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
ninebot_features.py —— 九号出行 APP 功能高级封装

把 device_control.py 的底层能力封装成**语义化的 Python 函数**，
每个功能都有 set/get/status 三种操作，调用者无需关心 UI 定位细节。

设计原则：
  1. 每个功能一个函数，参数语义化（action="on"/"off"/"query"）
  2. 底层调用 device_control.py 的 cmd / toggle_setting / setting 等
  3. 返回值统一为 dict，含 ok / state / message
  4. 支持 CLI 直接调用（python ninebot_features.py <function> [args]）

用法（Python 导入）：
    from ninebot_features import NinebotFeatures
    nf = NinebotFeatures()

    # 锁车后移动报警
    nf.lock_alarm_set("on")         # 开启
    nf.lock_alarm_set("off")        # 关闭
    nf.lock_alarm_status()          # → {"ok": True, "state": "off", "checked": False}

    # 提示音音量
    nf.sound_volume_set(80)         # 设置到 80%
    nf.sound_volume_status()        # → {"ok": True, "value": 80, "range": "0-100"}

    # 提示音音效
    nf.sound_effect_set("音效2")    # 切换音效
    nf.sound_effect_status()        # → {"ok": True, "value": "音效2"}

    # 驻车感应
    nf.parking_sensor_set("on")
    nf.parking_sensor_status()

用法（CLI）：
    python ninebot_features.py lock_alarm_set on
    python ninebot_features.py lock_alarm_status
    python ninebot_features.py sound_volume_set 80
    python ninebot_features.py sound_volume_status
    python ninebot_features.py parking_sensor_set off
    python ninebot_features.py parking_sensor_status
    python ninebot_features.py list                 # 列出所有可用功能
"""

import subprocess
import sys
import os
import json
import re
import time

# device_control.py 路径
_DC_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "device_control.py")
_PYTHON = sys.executable  # 用当前 Python 解释器


# =========================================================================== #
# 底层调用封装
# =========================================================================== #
def _run_dc(*args, timeout=60):
    """调用 device_control.py 并返回解析后的 JSON 结果。"""
    cmd = [_PYTHON, _DC_SCRIPT] + list(args)
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                              encoding="utf-8", errors="replace")
        output = proc.stdout.strip()
        if not output:
            return {"ok": False, "error": "no output", "stderr": proc.stderr.strip()}
        return json.loads(output)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"timeout after {timeout}s"}
    except json.JSONDecodeError as e:
        return {"ok": False, "error": f"JSON parse error: {e}", "raw": output[:500]}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def _get_device(serial=None):
    """获取 uiautomator2 设备连接（供内部函数直接用）。"""
    import uiautomator2 as u2
    if serial:
        return u2.connect(serial)
    from device_control import DEFAULT_SERIAL
    return u2.connect(DEFAULT_SERIAL or None)


def _get_page_texts(d):
    """获取当前页面所有文字。"""
    texts = []
    try:
        for e in d(className="android.widget.TextView"):
            text = e.info.get("text", "")
            if text:
                texts.append(text)
    except Exception:
        pass
    return texts


def _wait_for_setting_complete(d, timeout=10):
    """等待"正在设置..."消失。"""
    for _ in range(int(timeout * 2)):
        texts = _get_page_texts(d)
        if "正在设置" not in " ".join(texts):
            return True
        time.sleep(0.5)
    return False


def _click_confirm_button(d, button_texts=None):
    """点击确认按钮（用于处理弹窗）。"""
    if button_texts is None:
        button_texts = ["确定", "确认", "知道了", "好的", "我知道了"]
    
    for btn_text in button_texts:
        btn_ele = d(text=btn_text)
        if btn_ele.exists:
            btn_ele.click()
            time.sleep(0.5)
            return True
    return False


def _find_and_click_element(d, text=None, xpath=None, resource_id=None):
    """查找并点击元素（统一封装）。"""
    try:
        if xpath:
            ele = d.xpath(xpath)
            if ele.exists:
                ele.click()
                return True
        elif text:
            # 先尝试直接通过 text 查找
            ele = d(text=text)
            if ele.exists:
                ele.click()
                return True
            # 再尝试通过 xpath 查找可点击的祖先
            ele = d.xpath(f'//*[@text="{text}"]/ancestor-or-self::*[@clickable="true"][1]')
            if ele.exists:
                ele.click()
                return True
        elif resource_id:
            ele = d(resourceId=resource_id)
            if ele.exists:
                ele.click()
                return True
    except Exception:
        pass
    return False


# =========================================================================== #
# 通用基类
# =========================================================================== #

class _BaseFeature:
    """所有功能类的基类，提供公共方法。"""
    feature_name = ""
    parent_page = ""  # 如 "安防设置"、"音效设置"
    sub_page = None   # 如 "锁车异动报警设置"（如果有子页面）

    def _check_feature_enabled(self, d, feature_name=None):
        """检查功能是否可用（非灰色）。
        
        Returns:
            dict: {"enabled": True/False, "reason": "原因"}
        """
        name = feature_name or self.feature_name
        
        # 先滚动到顶部，确保能找到功能
        try:
            d.swipe(500, 300, 500, 1500, 0.3)
            time.sleep(0.5)
        except:
            pass
        
        # 多次滚动查找功能
        for _ in range(5):
            # 查找功能元素
            ele = d(text=name)
            if ele.exists:
                break
            # 向下滚动
            try:
                d.swipe(500, 1500, 500, 300, 0.3)
                time.sleep(0.5)
            except:
                pass
        
        if not ele.exists:
            return {"enabled": False, "reason": f"未找到「{name}」功能"}
        
        # 获取元素信息
        try:
            info = ele.info
            enabled = info.get('enabled', True)
            
            if not enabled:
                return {
                    "enabled": False, 
                    "reason": f"「{name}」功能不可用（灰色），可能需要蓝牙连接或车辆状态不支持"
                }
            
            # 检查父元素的enabled状态
            try:
                parent = ele.xpath('..').get()
                if parent:
                    parent_info = parent.info
                    parent_enabled = parent_info.get('enabled', True)
                    if not parent_enabled:
                        return {
                            "enabled": False,
                            "reason": f"「{name}」功能不可用（灰色），可能需要蓝牙连接或车辆状态不支持"
                        }
            except:
                pass
            
            return {"enabled": True, "reason": "功能可用"}
        except Exception as e:
            return {"enabled": False, "reason": f"检查功能状态失败: {e}"}

    def _enter_feature_page(self, d):
        """进入功能所在页面。"""
        # 先进入"更多功能"页面
        nav_result = _run_dc("go_to_page", "--page", "more_functions")
        if not nav_result.get("ok"):
            return {"ok": False, "error": "无法进入更多功能页面"}
        
        # 再进入父页面（如"安防设置"或"音效设置"）
        nav_result = _run_dc("setting", "--name", self.parent_page)
        if not nav_result.get("ok"):
            return {"ok": False, "error": f"无法进入{self.parent_page}页面"}
        
        if self.sub_page:
            sub_row = d.xpath(f'//*[@text="{self.sub_page}"]/ancestor-or-self::*[@clickable="true"][1]')
            if not sub_row.exists:
                return {"ok": False, "error": f"未找到{self.sub_page}选项"}
            sub_row.click()
            time.sleep(1)
        
        return {"ok": True}

    def _exit_feature_page(self, d):
        """退出功能页面。"""
        if self.sub_page:
            d.press("back")
            time.sleep(0.5)
        d.press("back")
        time.sleep(0.5)
        d.press("back")
        time.sleep(0.5)


class _ToggleFeature(_BaseFeature):
    """more_functions 根页行内开关的通用封装基类。"""
    feature_name = ""
    settle_time = 20

    def _set(self, action, serial=None):
        """action: "on" / "off" / "toggle" """
        d = _get_device(serial)
        
        # 先检查功能是否可用（非灰色）
        check = self._check_feature_enabled(d)
        if not check.get("enabled"):
            return {"ok": False, "error": check.get("reason"), "feature": self.feature_name}
        
        action_map = {"on": "on", "off": "off", "toggle": "toggle",
                       "true": "on", "false": "off", "1": "on", "0": "off"}
        dc_action = action_map.get(str(action).lower(), action)
        result = _run_dc("cmd", "--target", self.feature_name,
                         "--action", dc_action, "--start", "more_functions")
        if result.get("ok"):
            return {"ok": True, "action": dc_action,
                    "before": result.get("before_state", {}).get("checked"),
                    "after": result.get("after_checked", result.get("final_state")),
                    "message": f"「{self.feature_name}」{'开启' if dc_action == 'on' else '关闭' if dc_action == 'off' else '翻转'}成功"}
        return {"ok": False, "error": result.get("message", "unknown"),
                "diagnosis": result.get("diagnosis", {})}

    def _status(self, serial=None):
        """查询当前开关状态。"""
        d = _get_device(serial)
        
        # 先检查功能是否可用（非灰色）
        check = self._check_feature_enabled(d)
        if not check.get("enabled"):
            return {"ok": False, "error": check.get("reason"), "feature": self.feature_name, "available": False}
        
        result = _run_dc("cmd", "--target", self.feature_name,
                         "--action", "state", "--start", "more_functions")
        state = result.get("before_state", {})
        if state.get("exists"):
            return {"ok": True, "state": "on" if state.get("checked") else "off",
                    "checked": state.get("checked"), "enabled": state.get("enabled", True),
                    "feature": self.feature_name, "available": True}
        return {"ok": False, "error": f"未找到「{self.feature_name}」开关",
                "page_texts": result.get("page_texts", []), "feature": self.feature_name}


class _SubPageSwitchFeature(_BaseFeature):
    """子页面开关的通用封装基类（如锁车后移动报警）。"""
    ERROR_POPUP_KEYWORDS = ["信号弱", "请重新尝试", "网络异常", "操作失败", "超时"]

    def _check_and_dismiss_error_popup(self, d, poll_duration=3.0):
        """检测并关闭错误弹窗。"""
        from device_control import _all_texts_list, CONFIRM_WORDS
        
        start_time = time.time()
        while time.time() - start_time < poll_duration:
            texts = _all_texts_list(d)
            joined = " ".join(texts)
            
            detected_error = None
            for kw in self.ERROR_POPUP_KEYWORDS:
                if kw in joined:
                    detected_error = kw
                    break
            
            if detected_error:
                for btn_text in CONFIRM_WORDS:
                    ele = d(text=btn_text)
                    if ele.exists:
                        try:
                            ele.click()
                            time.sleep(0.5)
                            return True, f"检测到错误弹窗「{detected_error}」，已点击「{btn_text}」关闭"
                        except Exception:
                            continue
                retry_ele = d(text="重新尝试")
                if retry_ele.exists:
                    try:
                        retry_ele.click()
                        time.sleep(0.5)
                        return True, f"检测到错误弹窗「{detected_error}」，已点击「重新尝试」"
                    except Exception:
                        pass
                return True, f"检测到错误弹窗「{detected_error}」，但未找到确认按钮"
            
            time.sleep(0.3)
        
        return False, None

    def set(self, action, serial=None):
        """开启/关闭开关。"""
        action_map = {"on": "on", "off": "off", "toggle": "toggle",
                       "true": "on", "false": "off"}
        dc_action = action_map.get(str(action).lower(), action)
        
        # 进入更多功能页面
        nav_result = _run_dc("go_to_page", "--page", "more_functions")
        if not nav_result.get("ok"):
            return {"ok": False, "error": "无法进入更多功能页面",
                    "detail": nav_result}
        
        # 进入父页面
        nav_result = _run_dc("setting", "--name", self.parent_page)
        if not nav_result.get("ok"):
            return {"ok": False, "error": f"无法进入{self.parent_page}页面",
                    "detail": nav_result}
        
        # 操作开关
        result = _run_dc("cmd", "--target", self.feature_name,
                         "--action", dc_action, "--start", "current")
        
        # 检测错误弹窗
        d = _get_device(serial)
        popup_detected, popup_msg = self._check_and_dismiss_error_popup(d)
        
        if popup_detected:
            return {"ok": False, "action": dc_action,
                    "before": result.get("before_checked"),
                    "after": result.get("after_checked"),
                    "error": "车辆信号弱或操作失败",
                    "popup_message": popup_msg,
                    "suggestion": "请检查车辆信号后重试"}
        
        if result.get("ok"):
            return {"ok": True, "action": dc_action,
                    "before": result.get("before_checked"),
                    "after": result.get("after_checked"),
                    "message": f"「{self.feature_name}」{'开启' if dc_action == 'on' else '关闭' if dc_action == 'off' else '翻转'}成功"}
        return {"ok": False, "error": result.get("message", "unknown"),
                "diagnosis": result.get("diagnosis", {})}

    def status(self, serial=None):
        """查询当前状态。"""
        # 进入更多功能页面
        nav_result = _run_dc("go_to_page", "--page", "more_functions")
        if not nav_result.get("ok"):
            return {"ok": False, "error": "无法进入更多功能页面",
                    "detail": nav_result}
        
        # 进入父页面
        nav_result = _run_dc("setting", "--name", self.parent_page)
        if not nav_result.get("ok"):
            return {"ok": False, "error": f"无法进入{self.parent_page}页面",
                    "detail": nav_result}
        
        result = _run_dc("cmd", "--target", self.feature_name,
                         "--action", "state", "--start", "current")
        state = result.get("before_state", {})
        if state.get("exists"):
            return {"ok": True, "state": "on" if state.get("checked") else "off",
                    "checked": state.get("checked"), "enabled": state.get("enabled", True),
                    "feature": self.feature_name}
        return {"ok": False, "error": f"未找到「{self.feature_name}」开关",
                "page_texts": result.get("page_texts", [])}


class _SliderFeature(_BaseFeature):
    """滑块类功能的通用封装基类（如提示音音量、报警音音量）。"""

    def _read_value_from_ui(self, d):
        """从当前 UI 读取百分比值。"""
        try:
            for e in d(className="android.widget.TextView"):
                text = e.info.get("text", "")
                if text and "%" in text:
                    m = re.match(r'(\d+)%?', text)
                    if m:
                        return int(m.group(1))
        except Exception:
            pass
        return None

    def _set_once(self, value, serial=None):
        """单次设置，返回结果。"""
        d = _get_device(serial)
        
        # 进入功能页面
        nav = self._enter_feature_page(d)
        if not nav.get("ok"):
            return nav
        
        try:
            # 查找 seekBar
            seekbar = d(resourceId="com.ninebot.segway:id/seekBar")
            if not seekbar.exists:
                self._exit_feature_page(d)
                return {"ok": False, "error": "未找到音量滑块控件"}
            
            bounds = seekbar.info.get("bounds", {})
            y = (bounds.get("top", 524) + bounds.get("bottom", 620)) // 2
            
            # 用 tvMin/tvMax 计算 0% 和 100% 的坐标
            tv_min = d(resourceId="com.ninebot.segway:id/tvMin")
            tv_max = d(resourceId="com.ninebot.segway:id/tvMax")
            if tv_min.exists and tv_max.exists:
                min_b = tv_min.info.get("bounds", {})
                max_b = tv_max.info.get("bounds", {})
                x1 = (min_b.get("left", 90) + min_b.get("right", 111)) // 2
                x2 = (max_b.get("left", 927) + max_b.get("right", 990)) // 2
            else:
                x1 = bounds.get("left", 75)
                x2 = bounds.get("right", 1005)
            width = x2 - x1
            
            # 读取当前值
            current = self._read_value_from_ui(d)
            if current is None:
                self._exit_feature_page(d)
                return {"ok": False, "error": "无法读取当前值"}
            
            # 按住 → 拖 → 看值 → 调 → 到位才松手
            start_x = x1 + int(width * current / 100)
            cur_x = start_x
            
            d.touch.down(cur_x, y)
            time.sleep(0.3)
            
            # 第一次大致拖到目标
            target_x = x1 + int(width * value / 100)
            d.touch.move(target_x, y)
            cur_x = target_x
            time.sleep(1.5)
            
            # 看值调值（最多 8 次微调）
            for i in range(8):
                check = self._read_value_from_ui(d)
                if check is None:
                    time.sleep(0.3)
                    continue
                
                if check == value:
                    # 再验证一次
                    time.sleep(0.5)
                    check2 = self._read_value_from_ui(d)
                    if check2 == value:
                        break
                    # 不到位继续调
                
                if check < value:
                    diff_px = int(width * (value - check) / 100 * 0.5)
                    move_px = max(5, diff_px)
                else:
                    diff_px = int(width * (check - value) / 100 * 0.5)
                    move_px = -max(5, diff_px)
                
                cur_x = max(x1, min(x2, cur_x + move_px))
                d.touch.move(cur_x, y)
                time.sleep(1.0)
            
            # 松手
            d.touch.up(cur_x, y)
            
            # 等待设置完成
            _wait_for_setting_complete(d)
            time.sleep(1)
            
            # 验证
            final = self._read_value_from_ui(d)
            self._exit_feature_page(d)
            
            if final is not None and final == value:
                return {"ok": True, "target_value": value,
                        "actual_value": final,
                        "message": f"{self.feature_name}已设置为 {final}%"}
            
            if final is not None:
                return {"ok": False, "error": "设置失败，APP已还原",
                        "target_value": value, "actual_value": final, "retry": True}
            
            return {"ok": False, "error": "设置后无法读取最终值",
                    "target_value": value, "retry": True}
        
        except Exception as e:
            try:
                d.touch.up(cur_x, y)
                self._exit_feature_page(d)
            except Exception:
                pass
            return {"ok": False, "error": f"设置失败: {e}"}

    def set(self, value, serial=None):
        """设置值（0-100），自动重试3次。"""
        value = max(0, min(100, int(value)))
        
        for attempt in range(3):
            result = self._set_once(value, serial)
            if result.get("ok"):
                return result
            if not result.get("retry"):
                return result
            if attempt < 2:
                print(f"设置失败，第 {attempt + 2} 次重试...")
                time.sleep(1)
        
        return result

    def status(self, serial=None):
        """查询当前值。"""
        d = _get_device(serial)
        
        nav = self._enter_feature_page(d)
        if not nav.get("ok"):
            return nav
        
        try:
            value = self._read_value_from_ui(d)
            self._exit_feature_page(d)
            
            if value is not None:
                return {"ok": True, "value": value,
                        "unit": "%", "range": "0-100",
                        "feature": self.feature_name}
        except Exception as e:
            self._exit_feature_page(d)
            return {"ok": False, "error": f"读取失败: {e}"}
        
        return {"ok": False, "error": "未找到值显示"}


class _SelectorFeature(_BaseFeature):
    """选择类功能的通用封装基类（如提示音音效、报警灵敏度）。"""
    options = []      # 可选项列表

    def _read_current_value(self, d):
        """读取当前选中值。"""
        try:
            # 方法1：找到功能名称对应的 tv_content
            # 先找到功能名称的 TextView
            feature_xpath = f'//*[@text="{self.feature_name}"]'
            feature_ele = d.xpath(feature_xpath)
            if feature_ele.exists:
                # 向上找到包含该功能的行（通常是 ancestor::*[2] 或 *[3]）
                for i in range(1, 5):
                    row_xpath = f'{feature_xpath}/ancestor::*[{i}]//*[@resource-id="com.ninebot.segway:id/tv_content"]'
                    content_ele = d.xpath(row_xpath)
                    if content_ele.exists:
                        text = content_ele.info.get("text", "")
                        if text and text != self.feature_name:
                            return text
            
            # 方法2：从页面文字中查找（兜底）
            texts = _get_page_texts(d)
            for i, text in enumerate(texts):
                if text == self.feature_name and i + 1 < len(texts):
                    return texts[i + 1]
        except Exception:
            pass
        return None

    def status(self, serial=None):
        """查询当前选中值。"""
        d = _get_device(serial)
        
        nav = self._enter_feature_page(d)
        if not nav.get("ok"):
            return nav
        
        try:
            value = self._read_current_value(d)
            self._exit_feature_page(d)
            
            if value:
                return {"ok": True, "value": value, "feature": self.feature_name}
        except Exception as e:
            self._exit_feature_page(d)
            return {"ok": False, "error": f"读取失败: {e}"}
        
        return {"ok": False, "error": "未找到值显示"}

    def set(self, target_value, serial=None):
        """设置选中值。"""
        if self.options and target_value not in self.options:
            return {"ok": False, "error": f"无效选项: {target_value}，可选: {self.options}"}
        
        d = _get_device(serial)
        
        nav = self._enter_feature_page(d)
        if not nav.get("ok"):
            return nav
        
        try:
            # 点击功能行进入选择页
            feature_row = d.xpath(f'//*[@text="{self.feature_name}"]/ancestor-or-self::*[@clickable="true"][1]')
            if not feature_row.exists:
                self._exit_feature_page(d)
                return {"ok": False, "error": f"未找到{self.feature_name}选项"}
            
            feature_row.click()
            time.sleep(1)
            
            # 点击目标选项
            target = d.xpath(f'//*[@text="{target_value}"]/ancestor-or-self::*[@clickable="true"][1]')
            if not target.exists:
                d.press("back")
                time.sleep(0.5)
                self._exit_feature_page(d)
                return {"ok": False, "error": f"未找到{target_value}选项"}
            
            target.click()
            time.sleep(1.5)
            
            # 返回
            d.press("back")
            time.sleep(1)
            self._exit_feature_page(d)
            
            # 验证
            result = self.status(serial=serial)
            if result.get("ok") and result.get("value") == target_value:
                return {"ok": True, "target": target_value,
                        "actual": result.get("value"),
                        "message": f"{self.feature_name}已设置为{target_value}"}
            
            return {"ok": False, "error": "设置失败",
                    "target": target_value,
                    "actual": result.get("value") if result.get("ok") else "unknown"}
        
        except Exception as e:
            self._exit_feature_page(d)
            return {"ok": False, "error": f"设置失败: {e}"}


# =========================================================================== #
# 具体功能实现（只需定义配置）
# =========================================================================== #

class _RootPageSelectorFeature(_BaseFeature):
    """更多功能根页面选择类功能的通用封装基类。"""
    feature_name = ""
    options = []  # 可选项列表

    def _read_current_value(self, d):
        """读取当前选中值。"""
        try:
            # 查找功能名称对应的行，然后找到右侧的值
            feature_xpath = f'//*[@text="{self.feature_name}"]'
            feature_ele = d.xpath(feature_xpath)
            if feature_ele.exists:
                # 找到同一行的下一个 TextView（通常是值）
                row_xpath = f'{feature_xpath}/following-sibling::*[1]'
                value_ele = d.xpath(row_xpath)
                if value_ele.exists:
                    text = value_ele.info.get("text", "")
                    if text:
                        return text
        except Exception:
            pass
        return None

    def status(self, serial=None):
        """查询当前选中值。"""
        d = _get_device(serial)
        
        # 进入更多功能页面
        nav_result = _run_dc("go_to_page", "--page", "more_functions")
        if not nav_result.get("ok"):
            return {"ok": False, "error": "无法进入更多功能页面"}
        
        # 检查功能是否可用
        check = self._check_feature_enabled(d)
        if not check.get("enabled"):
            return {"ok": False, "error": check.get("reason"), "feature": self.feature_name, "available": False}
        
        try:
            value = self._read_current_value(d)
            if value:
                return {"ok": True, "value": value, "feature": self.feature_name, "available": True}
        except Exception as e:
            return {"ok": False, "error": f"读取失败: {e}"}
        
        return {"ok": False, "error": "未找到值显示"}

    def set(self, target_value, serial=None):
        """设置选中值。"""
        if self.options and target_value not in self.options:
            return {"ok": False, "error": f"无效选项: {target_value}，可选: {self.options}"}
        
        d = _get_device(serial)
        
        # 进入更多功能页面
        nav_result = _run_dc("go_to_page", "--page", "more_functions")
        if not nav_result.get("ok"):
            return {"ok": False, "error": "无法进入更多功能页面"}
        
        # 检查功能是否可用
        check = self._check_feature_enabled(d)
        if not check.get("enabled"):
            return {"ok": False, "error": check.get("reason"), "feature": self.feature_name, "available": False}
        
        try:
            # 点击功能行进入选择页
            feature_row = d.xpath(f'//*[@text="{self.feature_name}"]/ancestor-or-self::*[@clickable="true"][1]')
            if not feature_row.exists:
                return {"ok": False, "error": f"未找到{self.feature_name}选项"}
            
            feature_row.click()
            time.sleep(1)
            
            # 点击目标选项
            target = d.xpath(f'//*[@text="{target_value}"]/ancestor-or-self::*[@clickable="true"][1]')
            if not target.exists:
                d.press("back")
                time.sleep(0.5)
                return {"ok": False, "error": f"未找到{target_value}选项"}
            
            target.click()
            time.sleep(1.5)
            
            # 返回
            d.press("back")
            time.sleep(1)
            
            # 验证
            result = self.status(serial=serial)
            if result.get("ok") and result.get("value") == target_value:
                return {"ok": True, "target": target_value,
                        "actual": result.get("value"),
                        "message": f"{self.feature_name}已设置为{target_value}"}
            
            return {"ok": False, "error": "设置失败",
                    "target": target_value,
                    "actual": result.get("value") if result.get("ok") else "unknown"}
        
        except Exception as e:
            return {"ok": False, "error": f"设置失败: {e}"}


# --- 更多功能根页开关 --- #
class ParkingSensor(_ToggleFeature):
    feature_name = "驻车感应"

class LowBatteryExtend(_ToggleFeature):
    feature_name = "低电量延长续航"

class ElectronicBrake(_ToggleFeature):
    feature_name = "电子刹车"

class AutoPark(_ToggleFeature):
    feature_name = "自动驻车"

class PreciseRange(_ToggleFeature):
    feature_name = "精准续航"

class TCS(_ToggleFeature):
    feature_name = "牵引力控制系统"

class NitroMode(_ToggleFeature):
    feature_name = "氮气模式"

class EasterEgg(_ToggleFeature):
    feature_name = "彩蛋功能"

class ReversePowerOff(_ToggleFeature):
    feature_name = "倒车断电"


# --- 更多功能根页选择类 --- #
class SpeedLock(_RootPageSelectorFeature):
    feature_name = "速度安全锁"
    options = ["关", "10km/h", "15km/h", "20km/h", "25km/h"]

class EnergyRecovery(_RootPageSelectorFeature):
    feature_name = "能量回收强度"
    options = ["关闭", "弱", "标准"]

class UnitSwitch(_RootPageSelectorFeature):
    feature_name = "公英制切换"
    options = ["公制", "英制"]


# --- 子页面类功能 --- #
class _SubPageFeature(_BaseFeature):
    """子页面功能的通用封装基类（如灯光设置、NFC和密码设置等）。"""
    sub_page_name = ""  # 子页面名称
    
    def _enter_sub_page(self, d):
        """进入子页面。"""
        # 先进入更多功能页面
        nav_result = _run_dc("go_to_page", "--page", "more_functions")
        if not nav_result.get("ok"):
            return {"ok": False, "error": "无法进入更多功能页面"}
        
        # 多次滚动查找入口
        for _ in range(5):
            entry = d(text=self.sub_page_name)
            if entry.exists:
                break
            # 向下滚动
            try:
                d.swipe(500, 1500, 500, 300, 0.3)
                time.sleep(0.5)
            except:
                pass
        
        if not entry.exists:
            return {"ok": False, "error": f"未找到「{self.sub_page_name}」入口"}
        
        # 检查是否可用
        check = self._check_feature_enabled(d, self.sub_page_name)
        if not check.get("enabled"):
            return {"ok": False, "error": check.get("reason"), "available": False}
        
        entry.click()
        time.sleep(1.5)
        return {"ok": True}
    
    def _exit_sub_page(self, d):
        """退出子页面。"""
        d.press("back")
        time.sleep(0.5)
    
    def open(self, serial=None):
        """打开子页面。"""
        d = _get_device(serial)
        result = self._enter_sub_page(d)
        if result.get("ok"):
            return {"ok": True, "message": f"已进入「{self.sub_page_name}」页面"}
        return result
    
    def list_features(self, serial=None):
        """列出子页面里的所有功能。"""
        d = _get_device(serial)
        result = self._enter_sub_page(d)
        if not result.get("ok"):
            return result
        
        try:
            texts = _get_page_texts(d)
            self._exit_sub_page(d)
            return {"ok": True, "features": texts, "sub_page": self.sub_page_name}
        except Exception as e:
            self._exit_sub_page(d)
            return {"ok": False, "error": f"获取功能列表失败: {e}"}


class LightSettings(_SubPageFeature):
    sub_page_name = "灯光设置"

class NFCPasswordSettings(_SubPageFeature):
    sub_page_name = "NFC和密码设置"

class QuickFunctionSettings(_SubPageFeature):
    sub_page_name = "快捷功能定义"

class AutoLockSettings(_SubPageFeature):
    sub_page_name = "自动锁车设置"

class RidingModeSettings(_SubPageFeature):
    sub_page_name = "骑行模式设置"

class ThrottleSettings(_SubPageFeature):
    sub_page_name = "转把设置"

class LabSettings(_SubPageFeature):
    sub_page_name = "实验室"

class BatterySettings(_SubPageFeature):
    sub_page_name = "电池信息与设置"

class DeviceInfo(_SubPageFeature):
    sub_page_name = "设备信息"


# --- 子页面内的开关类 --- #
class _SubPageSwitchFeature:
    """子页面内开关的通用封装基类。"""
    feature_name = ""
    parent_page = ""  # 如 "灯光设置"
    ERROR_POPUP_KEYWORDS = ["信号弱", "请重新尝试", "网络异常", "操作失败", "超时"]

    def _enter_parent_page(self, d):
        """进入父页面。"""
        # 进入更多功能
        nav_result = _run_dc("go_to_page", "--page", "more_functions")
        if not nav_result.get("ok"):
            return {"ok": False, "error": "无法进入更多功能页面"}
        
        # 先滚动到顶部（减少次数）
        for _ in range(5):
            d.swipe(500, 300, 500, 1500, 0.5)
            time.sleep(0.2)
        
        # 进入父页面
        for _ in range(10):
            entry = d(text=self.parent_page)
            if entry.exists:
                break
            d.swipe(500, 1500, 500, 300, 0.3)
            time.sleep(0.5)
        
        if not entry.exists:
            return {"ok": False, "error": f"未找到「{self.parent_page}」入口"}
        
        entry.click()
        time.sleep(1.5)
        return {"ok": True}
    
    def _exit_parent_page(self, d):
        """退出父页面。"""
        d.press("back")
        time.sleep(0.5)

    def _check_and_dismiss_error_popup(self, d, poll_duration=3.0):
        """检测并关闭错误弹窗。"""
        from device_control import _all_texts_list, CONFIRM_WORDS
        
        start_time = time.time()
        while time.time() - start_time < poll_duration:
            texts = _all_texts_list(d)
            joined = " ".join(texts)
            
            detected_error = None
            for kw in self.ERROR_POPUP_KEYWORDS:
                if kw in joined:
                    detected_error = kw
                    break
            
            if detected_error:
                for btn_text in CONFIRM_WORDS:
                    ele = d(text=btn_text)
                    if ele.exists:
                        try:
                            ele.click()
                            time.sleep(0.5)
                            return True, f"检测到错误弹窗「{detected_error}」，已点击「{btn_text}」关闭"
                        except Exception:
                            continue
                return True, f"检测到错误弹窗「{detected_error}」，但未找到确认按钮"
            
            time.sleep(0.3)
        
        return False, None

    def set(self, action, serial=None):
        """开启/关闭开关。"""
        action_map = {"on": "on", "off": "off", "toggle": "toggle",
                       "true": "on", "false": "off"}
        dc_action = action_map.get(str(action).lower(), action)
        
        d = _get_device(serial)
        nav = self._enter_parent_page(d)
        if not nav.get("ok"):
            return nav
        
        try:
            # 查找开关
            switch = d(resourceId="com.ninebot.segway:id/switch_view")
            if not switch.exists:
                self._exit_parent_page(d)
                return {"ok": False, "error": f"未找到「{self.feature_name}」开关"}
            
            # 获取当前状态
            current_on = switch.info.get("checked", False)
            target_on = dc_action == "on" or (dc_action == "toggle" and not current_on)
            
            if current_on != target_on:
                switch.click()
                time.sleep(1)
                
                # 检测错误弹窗
                popup_detected, popup_msg = self._check_and_dismiss_error_popup(d)
                if popup_detected:
                    self._exit_parent_page(d)
                    return {"ok": False, "error": popup_msg}
            
            self._exit_parent_page(d)
            
            # 验证
            result = self.status(serial=serial)
            if result.get("ok"):
                return {"ok": True, "state": "on" if result.get("checked") else "off",
                        "message": f"「{self.feature_name}」{'开启' if result.get('checked') else '关闭'}成功"}
            
            return {"ok": False, "error": "设置失败"}
        
        except Exception as e:
            self._exit_parent_page(d)
            return {"ok": False, "error": f"设置失败: {e}"}

    def status(self, serial=None):
        """查询当前状态。"""
        d = _get_device(serial)
        nav = self._enter_parent_page(d)
        if not nav.get("ok"):
            return nav
        
        try:
            switch = d(resourceId="com.ninebot.segway:id/switch_view")
            if not switch.exists:
                self._exit_parent_page(d)
                return {"ok": False, "error": f"未找到「{self.feature_name}」开关"}
            
            checked = switch.info.get("checked", False)
            self._exit_parent_page(d)
            
            return {"ok": True, "state": "on" if checked else "off",
                    "checked": checked, "feature": self.feature_name}
        
        except Exception as e:
            self._exit_parent_page(d)
            return {"ok": False, "error": f"读取失败: {e}"}


# --- 子页面内的选择类 --- #
class _SubPageSelectorFeature:
    """子页面内选择类的通用封装基类。"""
    feature_name = ""
    parent_page = ""
    options = []

    def _enter_parent_page(self, d):
        """进入父页面。"""
        nav_result = _run_dc("go_to_page", "--page", "more_functions")
        if not nav_result.get("ok"):
            return {"ok": False, "error": "无法进入更多功能页面"}
        
        # 先滚动到顶部（减少次数）
        for _ in range(5):
            d.swipe(500, 300, 500, 1500, 0.5)
            time.sleep(0.2)
        
        for _ in range(10):
            entry = d(text=self.parent_page)
            if entry.exists:
                break
            d.swipe(500, 1500, 500, 300, 0.3)
            time.sleep(0.5)
        
        if not entry.exists:
            return {"ok": False, "error": f"未找到「{self.parent_page}」入口"}
        
        entry.click()
        time.sleep(1.5)
        return {"ok": True}
    
    def _exit_parent_page(self, d):
        """退出父页面。"""
        d.press("back")
        time.sleep(0.5)

    def _read_current_value(self, d):
        """读取当前选中值。"""
        try:
            # 获取页面所有文字
            texts = _get_page_texts(d)
            
            # 查找功能名称
            for i, text in enumerate(texts):
                if text == self.feature_name:
                    # 查找同一行的值（通常是下一个文字）
                    if i + 1 < len(texts):
                        next_text = texts[i + 1]
                        # 排除描述性文字（通常很长）
                        if len(next_text) < 20:
                            return next_text
        except:
            pass
        return None

    def status(self, serial=None):
        """查询当前选中值。"""
        d = _get_device(serial)
        nav = self._enter_parent_page(d)
        if not nav.get("ok"):
            return nav
        
        try:
            value = self._read_current_value(d)
            self._exit_parent_page(d)
            
            if value:
                return {"ok": True, "value": value, "feature": self.feature_name}
        except Exception as e:
            self._exit_parent_page(d)
            return {"ok": False, "error": f"读取失败: {e}"}
        
        return {"ok": False, "error": "未找到值显示"}

    def set(self, target_value, serial=None):
        """设置选中值。"""
        if self.options and target_value not in self.options:
            return {"ok": False, "error": f"无效选项: {target_value}，可选: {self.options}"}
        
        d = _get_device(serial)
        nav = self._enter_parent_page(d)
        if not nav.get("ok"):
            return nav
        
        try:
            # 点击功能行进入选择页
            feature_row = d.xpath(f'//*[@text="{self.feature_name}"]/ancestor-or-self::*[@clickable="true"][1]')
            if not feature_row.exists:
                self._exit_parent_page(d)
                return {"ok": False, "error": f"未找到{self.feature_name}选项"}
            
            feature_row.click()
            time.sleep(1)
            
            # 点击目标选项
            target = d.xpath(f'//*[@text="{target_value}"]/ancestor-or-self::*[@clickable="true"][1]')
            if not target.exists:
                d.press("back")
                time.sleep(0.5)
                self._exit_parent_page(d)
                return {"ok": False, "error": f"未找到{target_value}选项"}
            
            target.click()
            time.sleep(1.5)
            
            # 返回
            d.press("back")
            time.sleep(1)
            self._exit_parent_page(d)
            
            # 验证
            result = self.status(serial=serial)
            if result.get("ok") and result.get("value") == target_value:
                return {"ok": True, "target": target_value,
                        "actual": result.get("value"),
                        "message": f"{self.feature_name}已设置为{target_value}"}
            
            return {"ok": False, "error": "设置失败",
                    "target": target_value,
                    "actual": result.get("value") if result.get("ok") else "unknown"}
        
        except Exception as e:
            self._exit_parent_page(d)
            return {"ok": False, "error": f"设置失败: {e}"}


# --- 灯光设置子功能 --- #
class DelayedLightOff(_SubPageSelectorFeature):
    feature_name = "延迟关闭大灯"
    parent_page = "灯光设置"
    options = ["5秒", "10秒", "15秒", "关闭"]


# --- 自动锁车设置子功能 --- #
class AutoLockSwitch(_SubPageSwitchFeature):
    feature_name = "离车自动上锁"
    parent_page = "自动锁车设置"

class AutoLockTime(_SubPageSelectorFeature):
    feature_name = "自动上锁时间"
    parent_page = "自动锁车设置"
    options = ["1秒", "3秒", "5秒", "10秒", "30秒"]


# --- 实验室子功能 --- #
class SmartTiltSuppression(_SubPageSwitchFeature):
    feature_name = "智能后仰抑制"
    parent_page = "实验室"


# --- 电池信息与设置子功能 --- #
class PublicChargerAdapter:
    """公共充电桩适配功能。
    
    这是一个子页面，包含：
    1. 充电功率限制（开关）- 通过点击右侧的 ViewGroup 来切换
    2. 充电功率上限（选择器）- 选择 200w/700W/1200W
    """
    feature_name = "公共充电桩适配"
    parent_page = "电池信息与设置"
    power_options = ["200w", "700W(3.2A)", "1200W"]
    
    def _enter_parent_page(self, d):
        """进入父页面（电池信息与设置）。"""
        nav_result = _run_dc("go_to_page", "--page", "more_functions")
        if not nav_result.get("ok"):
            return {"ok": False, "error": "无法进入更多功能页面"}
        
        # 先滚动到顶部
        for _ in range(5):
            d.swipe(500, 300, 500, 1500, 0.5)
            time.sleep(0.2)
        
        # 进入父页面
        for _ in range(10):
            entry = d(text=self.parent_page)
            if entry.exists:
                break
            d.swipe(500, 1500, 500, 300, 0.3)
            time.sleep(0.5)
        
        if not entry.exists:
            return {"ok": False, "error": f"未找到「{self.parent_page}」入口"}
        
        entry.click()
        time.sleep(1.5)
        return {"ok": True}
    
    def _enter_sub_page(self, d):
        """进入公共充电桩适配子页面。"""
        nav = self._enter_parent_page(d)
        if not nav.get("ok"):
            return nav
        
        # 查找并点击"公共充电桩适配"
        for _ in range(10):
            ele = d(text=self.feature_name)
            if ele.exists:
                break
            d.swipe(500, 1500, 500, 300, 0.3)
            time.sleep(0.5)
        
        if not ele.exists:
            return {"ok": False, "error": f"未找到「{self.feature_name}」入口"}
        
        ele.click()
        time.sleep(1.5)
        return {"ok": True}
    
    def _exit_sub_page(self, d):
        """退出子页面。"""
        d.press("back")
        time.sleep(0.5)
        d.press("back")
        time.sleep(0.5)
    
    def _is_power_limit_enabled(self, d):
        """检查充电功率限制是否开启。
        
        判断依据：如果页面显示"充电功率上限"，说明开关已开启。
        """
        texts = _get_page_texts(d)
        return "充电功率上限" in texts
    
    def _get_current_power_limit(self, d):
        """获取当前充电功率上限值。"""
        texts = _get_page_texts(d)
        for option in self.power_options:
            if option in texts:
                return option
        return None
    
    def power_limit_status(self, serial=None):
        """查询充电功率限制状态。"""
        d = _get_device(serial)
        nav = self._enter_sub_page(d)
        if not nav.get("ok"):
            return nav
        
        try:
            enabled = self._is_power_limit_enabled(d)
            power_limit = self._get_current_power_limit(d) if enabled else None
            self._exit_sub_page(d)
            
            return {
                "ok": True,
                "power_limit_enabled": enabled,
                "power_limit_value": power_limit,
                "feature": self.feature_name
            }
        except Exception as e:
            self._exit_sub_page(d)
            return {"ok": False, "error": f"读取失败: {e}"}
    
    def power_limit_set(self, action, serial=None):
        """开启/关闭充电功率限制。"""
        action_map = {"on": True, "off": False, "true": True, "false": False}
        target_on = action_map.get(str(action).lower())
        if target_on is None:
            return {"ok": False, "error": f"无效的action: {action}，应为 on/off"}
        
        d = _get_device(serial)
        nav = self._enter_sub_page(d)
        if not nav.get("ok"):
            return nav
        
        try:
            current_on = self._is_power_limit_enabled(d)
            
            if current_on != target_on:
                # 查找"充电功率限制"文字
                limit_ele = d(text="充电功率限制")
                if not limit_ele.exists:
                    self._exit_sub_page(d)
                    return {"ok": False, "error": "未找到'充电功率限制'"}
                
                # 获取位置信息
                limit_bounds = limit_ele.info.get("bounds", {})
                limit_y = (limit_bounds.get("top", 0) + limit_bounds.get("bottom", 0)) // 2
                
                # 查找同一行的可点击 ViewGroup（开关）
                switch_found = False
                for e in d(clickable=True):
                    try:
                        info = e.info
                        bounds = info.get("bounds", {})
                        e_y = (bounds.get("top", 0) + bounds.get("bottom", 0)) // 2
                        
                        # 如果在同一行且在右侧
                        if abs(e_y - limit_y) < 50 and bounds.get("left", 0) > limit_bounds.get("right", 0):
                            e.click()
                            time.sleep(1.5)
                            switch_found = True
                            break
                    except:
                        pass
                
                if not switch_found:
                    self._exit_sub_page(d)
                    return {"ok": False, "error": "未找到开关控件"}
            
            self._exit_sub_page(d)
            
            # 验证
            result = self.power_limit_status(serial=serial)
            if result.get("ok"):
                if result.get("power_limit_enabled") == target_on:
                    return {
                        "ok": True,
                        "power_limit_enabled": target_on,
                        "message": f"充电功率限制已{'开启' if target_on else '关闭'}"
                    }
            
            return {"ok": False, "error": "设置失败"}
        
        except Exception as e:
            self._exit_sub_page(d)
            return {"ok": False, "error": f"设置失败: {e}"}
    
    def power_limit_value_set(self, value, serial=None):
        """设置充电功率上限值。
        
        Args:
            value: "200w" / "700W(3.2A)" / "1200W"
        """
        if value not in self.power_options:
            return {"ok": False, "error": f"无效选项: {value}，可选: {self.power_options}"}
        
        d = _get_device(serial)
        nav = self._enter_sub_page(d)
        if not nav.get("ok"):
            return nav
        
        try:
            # 先确保开关已开启
            if not self._is_power_limit_enabled(d):
                self._exit_sub_page(d)
                return {"ok": False, "error": "充电功率限制未开启，请先开启"}
            
            # 查找并点击"充电功率上限"
            power_ele = d(text="充电功率上限")
            if not power_ele.exists:
                self._exit_sub_page(d)
                return {"ok": False, "error": "未找到'充电功率上限'"}
            
            power_ele.click()
            time.sleep(1.5)
            
            # 查找并点击目标选项
            target_ele = d(text=value)
            if not target_ele.exists:
                d.press("back")
                self._exit_sub_page(d)
                return {"ok": False, "error": f"未找到选项: {value}"}
            
            target_ele.click()
            time.sleep(1.5)
            
            self._exit_sub_page(d)
            
            # 验证
            result = self.power_limit_status(serial=serial)
            if result.get("ok") and result.get("power_limit_value") == value:
                return {
                    "ok": True,
                    "power_limit_value": value,
                    "message": f"充电功率上限已设置为 {value}"
                }
            
            return {"ok": False, "error": "设置失败"}
        
        except Exception as e:
            self._exit_sub_page(d)
            return {"ok": False, "error": f"设置失败: {e}"}

class LowBatterySmartAlert(_SubPageSwitchFeature):
    feature_name = "低电量智能提醒"
    parent_page = "电池信息与设置"


# --- NFC和密码设置子功能 --- #
class NFCPhysicalCard(_SubPageSwitchFeature):
    feature_name = "NFC实体卡"
    parent_page = "NFC和密码设置"


# --- 设备信息（只读） --- #
class DeviceInfoReader:
    """设备信息读取器。"""
    sub_page_name = "设备信息"

    def _enter_sub_page(self, d):
        """进入设备信息页面。"""
        nav_result = _run_dc("go_to_page", "--page", "more_functions")
        if not nav_result.get("ok"):
            return {"ok": False, "error": "无法进入更多功能页面"}
        
        # 先滚动到顶部（减少次数）
        for _ in range(5):
            d.swipe(500, 300, 500, 1500, 0.5)
            time.sleep(0.2)
        
        for _ in range(10):
            entry = d(text=self.sub_page_name)
            if entry.exists:
                break
            d.swipe(500, 1500, 500, 300, 0.3)
            time.sleep(0.5)
        
        if not entry.exists:
            return {"ok": False, "error": f"未找到「{self.sub_page_name}」入口"}
        
        entry.click()
        time.sleep(1.5)
        return {"ok": True}
    
    def _exit_sub_page(self, d):
        """退出设备信息页面。"""
        d.press("back")
        time.sleep(0.5)

    def get_info(self, serial=None):
        """获取设备信息。"""
        d = _get_device(serial)
        nav = self._enter_sub_page(d)
        if not nav.get("ok"):
            return nav
        
        try:
            texts = _get_page_texts(d)
            self._exit_sub_page(d)
            
            # 解析设备信息
            info = {}
            for i, text in enumerate(texts):
                if text == "车架号" and i + 1 < len(texts):
                    info["vin"] = texts[i + 1]
                elif text == "设备序列号" and i + 1 < len(texts):
                    info["serial_number"] = texts[i + 1]
                elif text == "车辆总里程" and i + 1 < len(texts):
                    info["total_mileage"] = texts[i + 1]
                elif "激活" in text:
                    info["activation_date"] = text
            
            # 车型名称通常是第一个文字
            if texts:
                info["model"] = texts[0]
            
            return {"ok": True, "info": info}
        
        except Exception as e:
            self._exit_sub_page(d)
            return {"ok": False, "error": f"读取失败: {e}"}

class NitroMode(_ToggleFeature):
    feature_name = "氮气模式"

class EasterEgg(_ToggleFeature):
    feature_name = "彩蛋功能"

class ReversePowerOff(_ToggleFeature):
    feature_name = "倒车断电"


# --- 安防设置 --- #
class LockAlarmMove(_SubPageSwitchFeature):
    feature_name = "锁车后移动报警"
    parent_page = "安防设置"

class LockAlarmSensitivity(_SelectorFeature):
    feature_name = "报警灵敏度"
    parent_page = "安防设置"
    sub_page = "锁车异动报警设置"
    options = ["低扰", "标准", "灵敏", "敏感"]

class LockAlarmVolume(_SliderFeature):
    feature_name = "报警音音量"
    parent_page = "安防设置"
    sub_page = "锁车异动报警设置"

class TransportMode:
    """运输模式（安防设置子页面，有开关+时间选择）"""
    feature_name = "运输模式"
    parent_page = "安防设置"
    time_options = ["1小时", "3小时", "5小时", "12小时", "24小时", "自定义"]

    def _enter_transport_page(self, d):
        """进入运输模式子页面。"""
        # 先进入更多功能页面
        nav_result = _run_dc("go_to_page", "--page", "more_functions")
        if not nav_result.get("ok"):
            return {"ok": False, "error": "无法进入更多功能页面"}
        
        # 再进入安防设置页面
        nav_result = _run_dc("setting", "--name", self.parent_page)
        if not nav_result.get("ok"):
            return {"ok": False, "error": f"无法进入{self.parent_page}页面"}
        
        # 点击"运输模式"进入子页面
        transport_row = d.xpath(f'//*[@text="{self.feature_name}"]/ancestor-or-self::*[@clickable="true"][1]')
        if not transport_row.exists:
            return {"ok": False, "error": f"未找到{self.feature_name}选项"}
        
        transport_row.click()
        time.sleep(1)
        return {"ok": True}

    def _exit_transport_page(self, d):
        """退出运输模式子页面，返回到安防设置页面。"""
        d.press("back")
        time.sleep(0.5)
        d.press("back")
        time.sleep(0.5)
        d.press("back")
        time.sleep(0.5)

    def _read_switch_state(self, d):
        """读取开关状态（通过检查页面文字判断）。"""
        try:
            texts = _get_page_texts(d)
            joined = " ".join(texts)
            # 如果页面显示"运输剩余时间"，说明已开启
            if "运输剩余时间" in joined:
                return True
            # 如果页面显示"开启后，默认设置时间为"，说明已关闭
            if "开启后，默认设置时间为" in joined:
                return False
        except Exception:
            pass
        return None

    def _read_selected_time(self, d):
        """读取当前选中的时间。"""
        try:
            # 查找选中的 RadioButton（selected="true"）
            for option in self.time_options:
                radio = d.xpath(f'//*[@content-desc="{option}" and @selected="true"]')
                if radio.exists:
                    return option
        except Exception:
            pass
        return None

    def status(self, serial=None):
        """查询运输模式状态（开关+时间）。"""
        d = _get_device(serial)
        
        nav = self._enter_transport_page(d)
        if not nav.get("ok"):
            return nav
        
        try:
            switch_on = self._read_switch_state(d)
            selected_time = self._read_selected_time(d)
            self._exit_transport_page(d)
            
            if switch_on is not None:
                return {"ok": True, 
                        "enabled": switch_on,
                        "time": selected_time,
                        "feature": self.feature_name}
        except Exception as e:
            self._exit_transport_page(d)
            return {"ok": False, "error": f"读取失败: {e}"}
        
        return {"ok": False, "error": "未找到状态信息"}

    def set(self, action, time_option=None, serial=None):
        """设置运输模式。
        
        Args:
            action: "on"/"off" 开启/关闭
            time_option: 时间选项（如"1小时"、"3小时"等），只在开启时有效
        """
        d = _get_device(serial)
        
        nav = self._enter_transport_page(d)
        if not nav.get("ok"):
            return nav
        
        try:
            action_map = {"on": True, "off": False, "true": True, "false": False}
            target_on = action_map.get(str(action).lower())
            if target_on is None:
                self._exit_transport_page(d)
                return {"ok": False, "error": f"无效的action: {action}，应为 on/off"}
            
            # 操作开关（使用元素识别）
            # 查找开关控件（通过 resourceId 或 xpath）
            switch_xpath = '//*[@text="运输模式"]/following-sibling::*[@clickable="true"][1]'
            switch_ele = d.xpath(switch_xpath)
            if not switch_ele.exists:
                # 尝试通过 resourceId 查找
                switch_ele = d(resourceId="com.ninebot.segway:id/switch_view")
                if not switch_ele.exists:
                    self._exit_transport_page(d)
                    return {"ok": False, "error": "未找到开关控件"}
            
            current_on = self._read_switch_state(d)
            if current_on != target_on:
                # 点击开关
                switch_ele.click()
                
                # 等待设置完成（等页面稳定）
                time.sleep(3)
            
            # 如果开启且指定了时间选项，选择时间
            if target_on and time_option:
                if time_option not in self.time_options:
                    self._exit_transport_page(d)
                    return {"ok": False, "error": f"无效的时间选项: {time_option}，可选: {self.time_options}"}
                
                # 使用元素识别点击时间选项
                radio = d.xpath(f'//*[@text="{time_option}"]/ancestor-or-self::*[@clickable="true"][1]')
                if not radio.exists:
                    # 尝试通过 content-desc 查找
                    radio = d.xpath(f'//*[@content-desc="{time_option}"]')
                    if not radio.exists:
                        self._exit_transport_page(d)
                        return {"ok": False, "error": f"未找到{time_option}选项"}
                
                radio.click()
                
                # 等待设置完成
                time.sleep(3)
            
            self._exit_transport_page(d)
            
            # 验证（重新进入子页面查看最新状态）
            result = self.status(serial=serial)
            if result.get("ok"):
                if result.get("enabled") == target_on:
                    if target_on and time_option and result.get("time") == time_option:
                        return {"ok": True, "enabled": target_on, "time": time_option,
                                "message": f"运输模式已{'开启' if target_on else '关闭'}，时间: {time_option}"}
                    elif not target_on:
                        return {"ok": True, "enabled": False,
                                "message": "运输模式已关闭"}
                    else:
                        return {"ok": True, "enabled": target_on, "time": result.get("time"),
                                "message": f"运输模式已{'开启' if target_on else '关闭'}"}
            
            return {"ok": False, "error": "设置失败", "target": action}
        
        except Exception as e:
            self._exit_transport_page(d)
            return {"ok": False, "error": f"设置失败: {e}"}


# --- 音效设置 --- #
class SoundVolume(_SliderFeature):
    feature_name = "提示音音量"
    parent_page = "音效设置"

class SoundEffect(_SelectorFeature):
    feature_name = "提示音音效"
    parent_page = "音效设置"


# =========================================================================== #
# 统一入口：NinebotFeatures
# =========================================================================== #

class NinebotFeatures:
    """九号出行 APP 功能统一封装。"""

    def __init__(self, serial=None):
        self.serial = serial
        # 安防设置
        self._lock_alarm_move = LockAlarmMove()
        self._lock_alarm_sensitivity = LockAlarmSensitivity()
        self._lock_alarm_volume = LockAlarmVolume()
        self._transport_mode = TransportMode()
        # 音效设置
        self._sound_volume = SoundVolume()
        self._sound_effect = SoundEffect()
        # 更多功能根页开关
        self._parking_sensor = ParkingSensor()
        self._low_battery = LowBatteryExtend()
        self._electronic_brake = ElectronicBrake()
        self._auto_park = AutoPark()
        self._precise_range = PreciseRange()
        self._tcs = TCS()
        self._nitro = NitroMode()
        self._easter_egg = EasterEgg()
        self._reverse_power = ReversePowerOff()
        # 更多功能根页选择类
        self._speed_lock = SpeedLock()
        self._energy_recovery = EnergyRecovery()
        self._unit_switch = UnitSwitch()
        # 子页面类功能
        self._light_settings = LightSettings()
        self._nfc_password = NFCPasswordSettings()
        self._quick_function = QuickFunctionSettings()
        self._auto_lock = AutoLockSettings()
        self._riding_mode = RidingModeSettings()
        self._throttle = ThrottleSettings()
        self._lab = LabSettings()
        self._battery = BatterySettings()
        self._device_info = DeviceInfo()
        # 子页面内的具体功能
        self._delayed_light_off = DelayedLightOff()
        self._auto_lock_switch = AutoLockSwitch()
        self._auto_lock_time = AutoLockTime()
        self._smart_tilt = SmartTiltSuppression()
        self._public_charger = PublicChargerAdapter()
        self._low_battery_alert = LowBatterySmartAlert()
        self._nfc_card = NFCPhysicalCard()
        self._device_info_reader = DeviceInfoReader()

    # --- 安防设置 --- #

    def lock_alarm_set(self, action):
        """锁车后移动报警：开启/关闭。"""
        return self._lock_alarm_move.set(action, self.serial)

    def lock_alarm_status(self):
        """查询锁车后移动报警状态。"""
        return self._lock_alarm_move.status(self.serial)

    def lock_alarm_sensitivity_set(self, sensitivity):
        """设置报警灵敏度（"低扰"/"标准"/"灵敏"/"敏感"）。"""
        return self._lock_alarm_sensitivity.set(sensitivity, self.serial)

    def lock_alarm_sensitivity_status(self):
        """查询报警灵敏度。"""
        return self._lock_alarm_sensitivity.status(self.serial)

    def lock_alarm_volume_set(self, value):
        """设置报警音音量（0-100）。"""
        return self._lock_alarm_volume.set(value, self.serial)

    def lock_alarm_volume_status(self):
        """查询报警音音量。"""
        return self._lock_alarm_volume.status(self.serial)

    def transport_mode_set(self, action, time_option=None):
        """设置运输模式。
        
        Args:
            action: "on"/"off" 开启/关闭
            time_option: 时间选项（如"1小时"、"3小时"等），只在开启时有效
        """
        return self._transport_mode.set(action, time_option, self.serial)

    def transport_mode_status(self):
        """查询运输模式状态（开关+时间）。"""
        return self._transport_mode.status(self.serial)

    # --- 音效设置 --- #

    def sound_volume_set(self, value):
        """设置提示音音量（0-100）。"""
        return self._sound_volume.set(value, self.serial)

    def sound_volume_status(self):
        """查询提示音音量。"""
        return self._sound_volume.status(self.serial)

    def sound_effect_set(self, effect_name):
        """设置提示音音效（如 "音效1"/"音效2"）。"""
        return self._sound_effect.set(effect_name, self.serial)

    def sound_effect_status(self):
        """查询提示音音效。"""
        return self._sound_effect.status(self.serial)

    # --- 更多功能根页开关 --- #

    def _read_current_value(self, d):
        """读取当前选中值。"""
        try:
            # 查找功能名称对应的行，然后找到右侧的值
            feature_xpath = f'//*[@text="{self.feature_name}"]'
            feature_ele = d.xpath(feature_xpath)
            if feature_ele.exists:
                # 找到同一行的下一个 TextView（通常是值）
                row_xpath = f'{feature_xpath}/following-sibling::*[1]'
                value_ele = d.xpath(row_xpath)
                if value_ele.exists:
                    text = value_ele.info.get("text", "")
                    if text:
                        return text
        except Exception:
            pass
        return None

    def status(self, serial=None):
        """查询当前选中值。"""
        d = _get_device(serial)
        
        # 进入更多功能页面
        nav_result = _run_dc("go_to_page", "--page", "more_functions")
        if not nav_result.get("ok"):
            return {"ok": False, "error": "无法进入更多功能页面"}
        
        # 检查功能是否可用
        check = self._check_feature_enabled(d)
        if not check.get("enabled"):
            return {"ok": False, "error": check.get("reason"), "feature": self.feature_name, "available": False}
        
        try:
            value = self._read_current_value(d)
            if value:
                return {"ok": True, "value": value, "feature": self.feature_name, "available": True}
        except Exception as e:
            return {"ok": False, "error": f"读取失败: {e}"}
        
        return {"ok": False, "error": "未找到值显示"}

    def set(self, target_value, serial=None):
        """设置选中值。"""
        if self.options and target_value not in self.options:
            return {"ok": False, "error": f"无效选项: {target_value}，可选: {self.options}"}
        
        d = _get_device(serial)
        
        # 进入更多功能页面
        nav_result = _run_dc("go_to_page", "--page", "more_functions")
        if not nav_result.get("ok"):
            return {"ok": False, "error": "无法进入更多功能页面"}
        
        # 检查功能是否可用
        check = self._check_feature_enabled(d)
        if not check.get("enabled"):
            return {"ok": False, "error": check.get("reason"), "feature": self.feature_name, "available": False}
        
        try:
            # 点击功能行进入选择页
            feature_row = d.xpath(f'//*[@text="{self.feature_name}"]/ancestor-or-self::*[@clickable="true"][1]')
            if not feature_row.exists:
                return {"ok": False, "error": f"未找到{self.feature_name}选项"}
            
            feature_row.click()
            time.sleep(1)
            
            # 点击目标选项
            target = d.xpath(f'//*[@text="{target_value}"]/ancestor-or-self::*[@clickable="true"][1]')
            if not target.exists:
                d.press("back")
                time.sleep(0.5)
                return {"ok": False, "error": f"未找到{target_value}选项"}
            
            target.click()
            time.sleep(1.5)
            
            # 返回
            d.press("back")
            time.sleep(1)
            
            # 验证
            result = self.status(serial=serial)
            if result.get("ok") and result.get("value") == target_value:
                return {"ok": True, "target": target_value,
                        "actual": result.get("value"),
                        "message": f"{self.feature_name}已设置为{target_value}"}
            
            return {"ok": False, "error": "设置失败",
                    "target": target_value,
                    "actual": result.get("value") if result.get("ok") else "unknown"}
        
        except Exception as e:
            return {"ok": False, "error": f"设置失败: {e}"}


# --- 更多功能根页开关 --- #

    def parking_sensor_set(self, action):
        """驻车感应：开启/关闭。"""
        return self._parking_sensor._set(action, self.serial)

    def parking_sensor_status(self):
        """查询驻车感应状态。"""
        return self._parking_sensor._status(self.serial)

    def low_battery_set(self, action):
        """低电量延长续航：开启/关闭。"""
        return self._low_battery._set(action, self.serial)

    def low_battery_status(self):
        """查询低电量延长续航状态。"""
        return self._low_battery._status(self.serial)

    def electronic_brake_set(self, action):
        """电子刹车：开启/关闭。"""
        return self._electronic_brake._set(action, self.serial)

    def electronic_brake_status(self):
        """查询电子刹车状态。"""
        return self._electronic_brake._status(self.serial)

    def auto_park_set(self, action):
        """自动驻车：开启/关闭。"""
        return self._auto_park._set(action, self.serial)

    def auto_park_status(self):
        """查询自动驻车状态。"""
        return self._auto_park._status(self.serial)

    def precise_range_set(self, action):
        """精准续航：开启/关闭。"""
        return self._precise_range._set(action, self.serial)

    def precise_range_status(self):
        """查询精准续航状态。"""
        return self._precise_range._status(self.serial)

    def tcs_set(self, action):
        """牵引力控制系统：开启/关闭。"""
        return self._tcs._set(action, self.serial)

    def tcs_status(self):
        """查询牵引力控制系统状态。"""
        return self._tcs._status(self.serial)

    def nitro_mode_set(self, action):
        """氮气模式：开启/关闭。"""
        return self._nitro._set(action, self.serial)

    def nitro_mode_status(self):
        """查询氮气模式状态。"""
        return self._nitro._status(self.serial)

    def easter_egg_set(self, action):
        """彩蛋功能：开启/关闭。"""
        return self._easter_egg._set(action, self.serial)

    def easter_egg_status(self):
        """查询彩蛋功能状态。"""
        return self._easter_egg._status(self.serial)

    def reverse_power_set(self, action):
        """倒车断电：开启/关闭。"""
        return self._reverse_power._set(action, self.serial)

    def reverse_power_status(self):
        """查询倒车断电状态。"""
        return self._reverse_power._status(self.serial)

    # --- 批量查询 --- #

    def all_toggle_status(self):
        """一次性查询所有开关状态。"""
        results = {}
        features = [
            ("驻车感应", self._parking_sensor),
            ("低电量延长续航", self._low_battery),
            ("电子刹车", self._electronic_brake),
            ("自动驻车", self._auto_park),
            ("精准续航", self._precise_range),
            ("牵引力控制系统", self._tcs),
            ("氮气模式", self._nitro),
            ("彩蛋功能", self._easter_egg),
            ("倒车断电", self._reverse_power),
        ]
        for name, feat in features:
            results[name] = feat._status(self.serial)
        return results

    # --- 更多功能根页选择类 --- #

    def speed_lock_set(self, value):
        """设置速度安全锁（如 "关"/"10km/h"/"15km/h"）。"""
        return self._speed_lock.set(value, self.serial)

    def speed_lock_status(self):
        """查询速度安全锁状态。"""
        return self._speed_lock.status(self.serial)

    def energy_recovery_set(self, value):
        """设置能量回收强度（如 "关"/"低"/"中"/"高"）。"""
        return self._energy_recovery.set(value, self.serial)

    def energy_recovery_status(self):
        """查询能量回收强度状态。"""
        return self._energy_recovery.status(self.serial)

    def unit_switch_set(self, value):
        """设置公英制切换（"公制"/"英制"）。"""
        return self._unit_switch.set(value, self.serial)

    def unit_switch_status(self):
        """查询公英制切换状态。"""
        return self._unit_switch.status(self.serial)

    # --- 子页面类功能 --- #

    def light_settings_open(self):
        """打开灯光设置页面。"""
        return self._light_settings.open(self.serial)

    def light_settings_list(self):
        """列出灯光设置页面的所有功能。"""
        return self._light_settings.list_features(self.serial)

    def nfc_password_open(self):
        """打开NFC和密码设置页面。"""
        return self._nfc_password.open(self.serial)

    def nfc_password_list(self):
        """列出NFC和密码设置页面的所有功能。"""
        return self._nfc_password.list_features(self.serial)

    def quick_function_open(self):
        """打开快捷功能定义页面。"""
        return self._quick_function.open(self.serial)

    def quick_function_list(self):
        """列出快捷功能定义页面的所有功能。"""
        return self._quick_function.list_features(self.serial)

    def auto_lock_open(self):
        """打开自动锁车设置页面。"""
        return self._auto_lock.open(self.serial)

    def auto_lock_list(self):
        """列出自动锁车设置页面的所有功能。"""
        return self._auto_lock.list_features(self.serial)

    def riding_mode_open(self):
        """打开骑行模式设置页面。"""
        return self._riding_mode.open(self.serial)

    def riding_mode_list(self):
        """列出骑行模式设置页面的所有功能。"""
        return self._riding_mode.list_features(self.serial)

    def throttle_open(self):
        """打开转把设置页面。"""
        return self._throttle.open(self.serial)

    def throttle_list(self):
        """列出转把设置页面的所有功能。"""
        return self._throttle.list_features(self.serial)

    def lab_open(self):
        """打开实验室页面。"""
        return self._lab.open(self.serial)

    def lab_list(self):
        """列出实验室页面的所有功能。"""
        return self._lab.list_features(self.serial)

    def battery_open(self):
        """打开电池信息与设置页面。"""
        return self._battery.open(self.serial)

    def battery_list(self):
        """列出电池信息与设置页面的所有功能。"""
        return self._battery.list_features(self.serial)

    def device_info_open(self):
        """打开设备信息页面。"""
        return self._device_info.open(self.serial)

    def device_info_list(self):
        """列出设备信息页面的所有功能。"""
        return self._device_info.list_features(self.serial)

    # --- 灯光设置子功能 --- #

    def delayed_light_off_set(self, action):
        """延迟关闭大灯：开启/关闭。"""
        return self._delayed_light_off.set(action, self.serial)

    def delayed_light_off_status(self):
        """查询延迟关闭大灯状态。"""
        return self._delayed_light_off.status(self.serial)

    # --- 自动锁车设置子功能 --- #

    def auto_lock_switch_set(self, action):
        """离车自动上锁：开启/关闭。"""
        return self._auto_lock_switch.set(action, self.serial)

    def auto_lock_switch_status(self):
        """查询离车自动上锁状态。"""
        return self._auto_lock_switch.status(self.serial)

    def auto_lock_time_set(self, value):
        """设置自动上锁时间（"1秒"/"3秒"/"5秒"/"10秒"/"30秒"）。"""
        return self._auto_lock_time.set(value, self.serial)

    def auto_lock_time_status(self):
        """查询自动上锁时间。"""
        return self._auto_lock_time.status(self.serial)

    # --- 实验室子功能 --- #

    def smart_tilt_suppression_set(self, action):
        """智能后仰抑制：开启/关闭。"""
        return self._smart_tilt.set(action, self.serial)

    def smart_tilt_suppression_status(self):
        """查询智能后仰抑制状态。"""
        return self._smart_tilt.status(self.serial)

    # --- 电池信息与设置子功能 --- #

    def public_charger_power_limit_set(self, action):
        """公共充电桩适配 - 充电功率限制：开启/关闭。"""
        return self._public_charger.power_limit_set(action, self.serial)

    def public_charger_power_limit_status(self):
        """查询公共充电桩适配 - 充电功率限制状态。"""
        return self._public_charger.power_limit_status(self.serial)

    def public_charger_power_limit_value_set(self, value):
        """设置公共充电桩适配 - 充电功率上限值（200w/700W(3.2A)/1200W）。"""
        return self._public_charger.power_limit_value_set(value, self.serial)

    def low_battery_smart_alert_set(self, action):
        """低电量智能提醒：开启/关闭。"""
        return self._low_battery_alert.set(action, self.serial)

    def low_battery_smart_alert_status(self):
        """查询低电量智能提醒状态。"""
        return self._low_battery_alert.status(self.serial)

    # --- NFC和密码设置子功能 --- #

    def nfc_physical_card_set(self, action):
        """NFC实体卡：开启/关闭。"""
        return self._nfc_card.set(action, self.serial)

    def nfc_physical_card_status(self):
        """查询NFC实体卡状态。"""
        return self._nfc_card.status(self.serial)

    # --- 设备信息（只读） --- #

    def get_device_info(self):
        """获取设备信息（车型、车架号、序列号、里程等）。"""
        return self._device_info_reader.get_info(self.serial)

    def list_features(self):
        """列出所有已封装的功能。"""
        return {
            "安防设置": {
                "锁车后移动报警": {"type": "switch", "methods": ["lock_alarm_set", "lock_alarm_status"]},
                "锁车异动报警设置": {
                    "报警灵敏度": {"type": "selector", "options": ["低扰", "标准", "灵敏", "敏感"], 
                                   "methods": ["lock_alarm_sensitivity_set", "lock_alarm_sensitivity_status"]},
                    "报警音音量": {"type": "slider", "range": "0-100", 
                                  "methods": ["lock_alarm_volume_set", "lock_alarm_volume_status"]},
                },
                "运输模式": {"type": "switch+selector", 
                            "time_options": ["1小时", "3小时", "5小时", "12小时", "24小时", "自定义"],
                            "methods": ["transport_mode_set", "transport_mode_status"]},
            },
            "音效设置": {
                "提示音音量": {"type": "slider", "range": "0-100", 
                              "methods": ["sound_volume_set", "sound_volume_status"]},
                "提示音音效": {"type": "selector", 
                              "methods": ["sound_effect_set", "sound_effect_status"]},
            },
            "更多功能（行内开关）": {
                "驻车感应": {"type": "switch", "methods": ["parking_sensor_set", "parking_sensor_status"]},
                "低电量延长续航": {"type": "switch", "methods": ["low_battery_set", "low_battery_status"]},
                "电子刹车": {"type": "switch", "methods": ["electronic_brake_set", "electronic_brake_status"]},
                "自动驻车": {"type": "switch", "methods": ["auto_park_set", "auto_park_status"]},
                "精准续航": {"type": "switch", "methods": ["precise_range_set", "precise_range_status"]},
                "牵引力控制系统(TCS)": {"type": "switch", "methods": ["tcs_set", "tcs_status"]},
                "氮气模式": {"type": "switch", "methods": ["nitro_mode_set", "nitro_mode_status"]},
                "彩蛋功能": {"type": "switch", "methods": ["easter_egg_set", "easter_egg_status"]},
                "倒车断电": {"type": "switch", "methods": ["reverse_power_set", "reverse_power_status"]},
            },
            "更多功能（选择类）": {
                "速度安全锁": {"type": "selector", "options": ["关", "10km/h", "15km/h", "20km/h", "25km/h"],
                              "methods": ["speed_lock_set", "speed_lock_status"]},
                "能量回收强度": {"type": "selector", "options": ["关闭", "弱", "标准"],
                                "methods": ["energy_recovery_set", "energy_recovery_status"]},
                "公英制切换": {"type": "selector", "options": ["公制", "英制"],
                              "methods": ["unit_switch_set", "unit_switch_status"]},
            },
            "子页面类功能": {
                "灯光设置": {
                    "type": "sub_page",
                    "methods": ["light_settings_open", "light_settings_list"],
                    "features": {
                        "延迟关闭大灯": {"type": "selector", "options": ["5秒", "10秒", "15秒", "关闭"],
                                       "methods": ["delayed_light_off_set", "delayed_light_off_status"]},
                    }
                },
                "NFC和密码设置": {
                    "type": "sub_page",
                    "methods": ["nfc_password_open", "nfc_password_list"],
                    "features": {
                        "NFC实体卡": {"type": "switch", "methods": ["nfc_physical_card_set", "nfc_physical_card_status"]},
                    }
                },
                "快捷功能定义": {"type": "sub_page", "methods": ["quick_function_open", "quick_function_list"]},
                "自动锁车设置": {
                    "type": "sub_page",
                    "methods": ["auto_lock_open", "auto_lock_list"],
                    "features": {
                        "离车自动上锁": {"type": "switch", "methods": ["auto_lock_switch_set", "auto_lock_switch_status"]},
                        "自动上锁时间": {"type": "selector", "options": ["1秒", "3秒", "5秒", "10秒", "30秒"],
                                       "methods": ["auto_lock_time_set", "auto_lock_time_status"]},
                    }
                },
                "骑行模式设置": {"type": "sub_page", "methods": ["riding_mode_open", "riding_mode_list"]},
                "转把设置": {"type": "sub_page", "methods": ["throttle_open", "throttle_list"]},
                "实验室": {
                    "type": "sub_page",
                    "methods": ["lab_open", "lab_list"],
                    "note": "智能后仰抑制功能需要进一步研究交互方式"
                },
                "电池信息与设置": {
                    "type": "sub_page",
                    "methods": ["battery_open", "battery_list"],
                    "features": {
                        "公共充电桩适配": {
                            "type": "sub_page",
                            "methods": [
                                "public_charger_power_limit_set",
                                "public_charger_power_limit_status",
                                "public_charger_power_limit_value_set"
                            ],
                            "description": "包含充电功率限制（开关）和充电功率上限（200w/700W(3.2A)/1200W）"
                        }
                    },
                    "note": "低电量智能提醒功能需要进一步研究交互方式"
                },
                "设备信息": {
                    "type": "sub_page",
                    "methods": ["device_info_open", "device_info_list", "get_device_info"],
                    "note": "只读信息，包含车型、车架号、序列号、里程等"
                },
            },
        }


# =========================================================================== #
# CLI 入口
# =========================================================================== #

def _cli_main():
    """命令行入口。"""
    if len(sys.argv) < 2:
        print("用法: python ninebot_features.py <method> [args...]")
        print("示例:")
        print("  python ninebot_features.py lock_alarm_set on")
        print("  python ninebot_features.py lock_alarm_status")
        print("  python ninebot_features.py sound_volume_set 80")
        print("  python ninebot_features.py sound_effect_set 音效2")
        print("  python ninebot_features.py list")
        sys.exit(1)

    method_name = sys.argv[1]
    args = sys.argv[2:]

    nf = NinebotFeatures()

    if method_name == "list":
        features = nf.list_features()
        print(json.dumps(features, ensure_ascii=False, indent=2))
        return

    method = getattr(nf, method_name, None)
    if not method:
        print(json.dumps({"ok": False, "error": f"未知方法: {method_name}",
                           "available": [m for m in dir(nf) if not m.startswith("_") and callable(getattr(nf, m))]},
                          ensure_ascii=False, indent=2))
        sys.exit(1)

    if args:
        arg = args[0]
        if arg.lower() in ("true", "false"):
            arg = arg.lower() == "true"
        elif arg.isdigit():
            arg = int(arg)
        result = method(arg)
    else:
        result = method()

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    _cli_main()
