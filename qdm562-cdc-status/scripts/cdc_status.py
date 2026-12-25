#!/usr/bin/env python3
"""QDM562EA USB CDC 文本打印状态解析与判定。

仅依赖 Python 3 标准库。把固件通过 ik_printf/stream_printf 输出到 USB CDC
的日志按模块解析成“可读报告”或 JSON，供软件测试快速判断各模块状态。

注意：这是基于 CDC 文本打印的经验规则判定，不是 ECU 二进制日志解析器。
"""

from __future__ import annotations

import argparse
import collections
import datetime as _dt
import json
import os
import re
import sys
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "1.0"
CURRENT_FW_VERSION = 0x0767

# ---------------------------------------------------------------------------
# 枚举 / 位定义（与当前源码保持一致，详见 references/cdc_print_catalog.md）
# ---------------------------------------------------------------------------

ECU_MODE_NAMES = {
    0: "ECU_MODE_NULL(空/特殊 FCT)",
    1: "ECU_MODE_SLEEP(休眠)",
    2: "ECU_MODE_WAKING(唤醒中)",
    3: "ECU_MODE_SLOW(慢速)",
    4: "ECU_MODE_FAST(正常工作)",
    5: "ECU_MODE_FALLING(进入休眠/低功耗中)",
    6: "ECU_MODE_PWRSAVING(进入省电中)",
    7: "ECU_MODE_PWRWELLING(恢复常规用电中)",
    8: "ECU_MODE_PWRSAVE(省电模式)",
    9: "ECU_MODE_STOP(停放模式)",
    10: "ECU_MODE_STOP_ENTER(进入停放中)",
    11: "ECU_MODE_STOP_EXIT(退出停放中)",
}

MQTT_STATE_NAMES = {
    0: "MQTT_STATE_CLOSED(关闭/未注册)",
    1: "MQTT_STATE_REGISTER(已注网/尝试连接)",
    2: "MQTT_STATE_CONNECT(连接中)",
    3: "MQTT_STATE_CONNECTED(已连接)",
}

LOC_STATE_NAMES = {
    0: "LOC_STATE_CLOSED(关闭)",
    1: "LOC_STATE_GNSS_SCAN(搜星/扫描中，未定位)",
    2: "LOC_STATE_GNSS_FIX(已定位)",
}

BT_STATE_NAMES = {
    0: "BT_STATE_CLOSED(蓝牙任务关闭)",
    1: "BT_STATE_OPENNING(开启中)",
    2: "BT_STATE_OPENED(蓝牙任务已开启)",
    3: "BT_STATE_SLEEP(休眠)",
    4: "BT_STATE_RESET(复位中)",
    5: "BT_STATE_CLOSING(关闭中)",
}

CRYPTO_NAMES = {
    0: "CRYPTO_STATUS_NULL",
    1: "CRYPTO_STATUS_PRE_INF(获取前置信息)",
    2: "CRYPTO_STATUS_SET_PASSWORD(设置密码)",
    3: "CRYPTO_STATUS_AUTH(认证)",
    4: "CRYPTO_STATUS_DATA(加密数据通信)",
}

UART_NAMES = {
    0: "UARTCOMM_STATE_CLOSED(串口通信任务关闭)",
    1: "UARTCOMM_STATE_OPEN(串口通信任务打开)",
}

URL_NAMES = {11: "MQTT_URL_TEST(11)", 12: "MQTT_URL_BEIJ(12)", 13: "MQTT_URL_FRA(13)"}

BT_CONN_BITS = {
    0x01: "STATE_LE_CONNECTED(LE 已连接)",
    0x04: "STATE_BR_ACL_CONNECTING(BR ACL 连接中)",
    0x08: "STATE_BR_ACL_CONNECTED(BR ACL 已连接)",
    0x10: "STATE_LE_AVD_GOING(LE 广播/发现流程中，不是已连接)",
    0x20: "STATE_BR_HID_CONNECTING(BR HID 连接中)",
    0x40: "STATE_BR_HID_CONNECTED(BR HID 已连接)",
    0x80: "STATE_BR_HID_DISCONNECTED(BR HID 已断开)",
}
BT_CONNECTED_BITS = 0x01 | 0x08 | 0x40
BT_CONNECTING_BITS = 0x04 | 0x20

ECU_BOOL_BITS = {
    0x0001: "BLECON(蓝牙已连接)",
    0x0002: "NETCON(网络已连接)",
    0x0004: "POWER(主电)",
    0x0008: "ACC",
    0x0010: "TIME(时间已同步)",
    0x0020: "GPS(定位成功)",
    0x0040: "LOGIN(平台登录)",
    0x0080: "AUTH(认证)",
    0x0100: "PRO",
    0x0200: "CHG(充电)",
    0x0400: "P(P 状态)",
    0x0800: "IAP(升级标识)",
    0x1000: "KIND0",
    0x2000: "KIND1",
    0x4000: "KIND2",
    0x8000: "KIND3",
}

NB_INF_BOOL_BITS = {
    0x0001: "ACCON(电门/上电)",
    0x0002: "LOCK(上锁)",
    0x0004: "SEAT_OPEN(开坐桶)",
    0x0008: "BLUETOOTH(蓝牙连接)",
    0x0010: "LOST(丢失模式)",
    0x0020: "CHARGFULL(充满)",
    0x0040: "PASSWORD(设置密码)",
    0x0080: "CHARGING(充电中)",
    0x0100: "LI_BAT1_IN(锂电池1插入)",
    0x0200: "LI_BAT2_IN(锂电池2插入)",
    0x0400: "LI_BAT3_IN(锂电池3插入)",
    0x0800: "ACT(车辆已激活)",
    0x1000: "SIM_ACT(SIM 已激活)",
    0x2000: "BRAKE_ON(刹车按下)",
    0x4000: "SEAT(坐人)",
    0x8000: "SIDE(边撑放下)",
}

MC20_SET_BITS = {
    0x0001: "SET_GSM_GPS",
    0x0002: "SET_SPD_LIMIT",
    0x0004: "SET_BMS_LOG_OFF",
    0x0008: "SET_BLE_LOG_ON",
    0x0040: "SET_POWERSAVE_ENABLE",
    0x0080: "SET_STOP_ENABLE",
}

RTSTATE_BOOL2_BITS = {
    0x0001: "RTSTATE_BOOL_POWERSAVE(省电模式状态)",
    0x0002: "RTSTATE_BOOL_STOP(停放模式休眠状态)",
    0x0004: "RTSTATE_BOOL_OTA(远程升级状态)",
    0x0008: "RTSTATE_BD_FLAG(标定完成标志)",
}

OTA_FLAG_BITS = {
    0x00000001: "DIS(仪表)",
    0x00000002: "BMS1",
    0x00000004: "BMS2",
    0x00000008: "BMS3",
    0x00000010: "ECU",
    0x00000020: "BFG",
    0x00000040: "MCU",
    0x00000080: "CHG(充电器)",
    0x00000100: "VCU",
    0x00000200: "ABS",
    0x00000400: "TFT",
    0x00000800: "HEP",
    0x00001000: "RWABS",
    0x00002000: "BMS_FINDMY1",
    0x00004000: "BMS_FINDMY2",
    0x00008000: "BMS_FINDMY3",
    0x00010000: "SWITCH_LEFT",
    0x00020000: "SWITCH_RIGHT",
    0x00040000: "HEP_BEHIND",
    0x00080000: "SHU1",
    0x00100000: "SHU2",
    0x00200000: "SHU3",
    0x00400000: "FL_APL",
    0x00800000: "HEAT_TE",
    0x01000000: "BLE_SPEAKER",
    0x02000000: "SPL",
    0x04000000: "SFAL",
}

TIRE_BT_NAMES = {1: "ECU_WITH_BT(ECU 自带 BT)", 2: "TFT_WITH_BT(TFT BT)"}
TIRE_STATUS_BITS = {
    0x01: "BONDED(已绑定)",
    0x02: "PRESS_LOW(胎压过低)",
    0x04: "PRESS_HIGH(胎压过高)",
    0x08: "TEMP_HIGH(温度过高)",
    0x10: "LEAK(漏气)",
    0x20: "TIMEOUT(超时)",
    0x40: "VOLT_LOW(电压过低)",
}

FILE_STEP_NAMES = {
    0: "NONE(空闲)",
    1: "BEGIN(发送开始/握手)",
    2: "TRANS(传输中)",
    3: "CRC(校验中)",
    4: "FN(结束/完成)",
}
FILE_CODE_NAMES = {
    0x00: "OK",
    0x01: "SIZE",
    0x02: "FLASH_ERASE",
    0x03: "FLASH_WR",
    0x04: "UPDATE(无更新/无需)",
    0x05: "INDEX",
    0x06: "BUSY",
    0x07: "FORMAT",
    0x08: "CHECK",
    0x10: "REACK(重复应答/重发)",
    0x11: "SYS",
    0x12: "TIMEOUT",
}


def decode_bits(value: int, table: Dict[int, str]) -> List[str]:
    return [name for bit, name in table.items() if value & bit]


def strip_zero_subbits(bits: List[str], group: str) -> List[str]:
    return [b for b in bits if not b.startswith(group)]


# ---------------------------------------------------------------------------
# 基础工具
# ---------------------------------------------------------------------------


def _ev(rec: "Rec", text: Optional[str] = None) -> Dict[str, Any]:
    return {
        "ts": rec.ts,
        "line": rec.line_no,
        "text": (text if text is not None else rec.raw)[:260],
    }


def _ev_raw(ts: Optional[str], line: Optional[int], text: str) -> Dict[str, Any]:
    return {"ts": ts, "line": line, "text": text[:260]}


def _module(
    level: str,
    status: str,
    detail: str = "",
    evidence: Optional[List[Dict[str, Any]]] = None,
    metrics: Optional[Dict[str, Any]] = None,
    notes: Optional[List[str]] = None,
    facts: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    return {
        "level": level,
        "status": status,
        "detail": detail,
        "evidence": evidence or [],
        "metrics": metrics or {},
        "notes": notes or [],
        "facts": facts or {},
    }


def _parse_ts(ts: str) -> Optional[float]:
    try:
        dt = _dt.datetime.strptime(ts, "%Y-%m-%d_%H:%M:%S:%f")
        return dt.timestamp()
    except Exception:
        return None


def _fmt_ts_short(ts: Optional[str]) -> str:
    return ts or "-"


def _fmt_duration(seconds: float) -> str:
    seconds = max(0.0, seconds)
    if seconds >= 3600:
        return f"{seconds / 3600:.2f} h"
    if seconds >= 60:
        return f"{seconds / 60:.2f} min"
    return f"{seconds:.2f} s"


class Rec:
    __slots__ = ("ts", "t", "line_no", "raw", "seg", "tag", "body", "data")

    def __init__(
        self,
        ts: Optional[str],
        t: Optional[float],
        line_no: int,
        raw: str,
        seg: str,
        tag: str = "Other",
        data: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.ts = ts
        self.t = t
        self.line_no = line_no
        self.raw = raw
        self.seg = seg
        self.tag = tag
        self.body = seg
        self.data = data or {}


# ---------------------------------------------------------------------------
# 读取与粘连行拆分
# ---------------------------------------------------------------------------

SEGMENT_START_MARKERS = (
    "Monitor ",
    "MQTT ",
    "LOC ",
    "BT ",
    "BLE ",
    "COMM ",
    "OTA ",
    "IAP ",
    "IOV ",
    "GNSS ",
    "LCC ",
    "LOG ",
    "ODM_DEBUG_LOG ",
    "IMU_DEBUG_LOG ",
    "_5AA5 ",
    "File ",
    "FILE_DEBUG_LOG ",
    "Dynamic Calib:",
    "state: ",
    "mqtt_bts_event_report",
    "ik_icoe",
    "ble_adv_set",
)


def _is_segment_start(s: str) -> bool:
    if s == "":
        return True
    if re.match(r"^\[\d+\]\[", s):
        return True
    return any(s.startswith(m) for m in SEGMENT_START_MARKERS)


def _split_dvr_remainder(body: str) -> List[Tuple[str, str, Dict[str, Any]]]:
    """拆分 `Monitor: %x %x` 与后面粘连的打印。"""
    m = re.match(r"^Monitor: ([0-9a-fA-F]+)\s+(.*)$", body)
    if not m:
        return [("DVR", body, {})]
    v1 = m.group(1)
    rest = m.group(2)
    m2 = re.match(r"[0-9a-fA-F]+", rest)
    if not m2:
        return [("DVR", body, {})]
    tok = m2.group(0)
    rem = rest[len(tok):]
    chosen_v2 = None
    suffix = rem
    for k in range(1, len(tok) + 1):
        cand = tok[k:] + rem
        if _is_segment_start(cand):
            chosen_v2 = tok[:k]
            suffix = cand
            break
    if chosen_v2 is None:
        chosen_v2 = tok
        suffix = rem
    segs: List[Tuple[str, str, Dict[str, Any]]] = [
        (
            "DVR",
            f"Monitor: {v1} {chosen_v2}",
            {"status5": int(v1, 16), "auto_record": int(chosen_v2, 16)},
        )
    ]
    if suffix:
        segs.extend(_split_simple(suffix))
    return segs


def _split_simple(body: str) -> List[Tuple[str, str, Dict[str, Any]]]:
    """拆分不含 DVR 头的粘连线。"""
    if body.startswith("ble_adv_set"):
        idx = body.find("Monitor ")
        if idx > 0:
            return [
                ("BT", body[:idx].strip(), {}),
                ("Monitor", body[idx:].strip(), {}),
            ]
    if body.startswith("34 ") or re.match(r"^[0-9a-fA-F]{2}(?: [0-9a-fA-F]{2}){2,} ", body):
        # 十六进制 dump 后粘了带前缀的打印
        for marker in ("Dynamic Calib:", "Monitor ", "MQTT ", "LOC ", "BT ", "state: ", "mqtt_bts_event_report"):
            idx = body.find(marker)
            if idx > 0:
                prefix = body[:idx].strip()
                if re.match(r"^[0-9a-fA-F ]+$", prefix):
                    return [
                        ("HexDump", prefix, {}),
                        _classify_simple(body[idx:].strip()),
                    ]
    return [_classify_simple(body.strip())]


def _classify_simple(b: str) -> Tuple[str, str, Dict[str, Any]]:
    if b.startswith("Dynamic Calib:"):
        return ("DynamicCalib", b, {})
    if b.startswith("state: "):
        # 槽位行内无时间戳时，上一行（前一槽位/同组首行）的主机时间戳作为归属
        return ("ThirdParty", b, {"inherit_ts": True})
    if b.startswith("Monitor: "):
        return ("DVR", b, {})
    if b.startswith("Monitor "):
        return ("Monitor", b, {})
    for pfx, tag in (
        ("MQTT ", "MQTT"),
        ("LOC ", "LOC"),
        ("BT ", "BT"),
        ("BLE ", "BLE"),
        ("COMM ", "COMM"),
        ("OTA ", "OTA"),
        ("IAP ", "IAP"),
        ("IOV ", "IOV"),
        ("GNSS ", "GNSS"),
        ("LCC ", "LCC"),
        ("LOG ", "LOG"),
        ("ODM_DEBUG_LOG ", "ODM"),
        ("IMU_DEBUG_LOG ", "IMU"),
        ("_5AA5 ", "_5AA5"),
        ("File ", "File"),
        ("FILE_DEBUG_LOG ", "BLEFile"),
    ):
        if b.startswith(pfx):
            return (tag, b, {})
    if re.match(r"^\[\d+\]\[", b):
        return ("Bracket", b, {})
    if re.match(r"^[0-9a-fA-F]{2}(?: [0-9a-fA-F]{2})+\s*$", b):
        return ("HexDump", b, {})
    if b.startswith("<<<<<<<"):
        return ("GNSSRaw", b, {})
    if b.startswith("[LSM6DS]"):
        return ("LSM6DS", b, {})
    return ("Other", b, {})


def split_body(body: str) -> List[Tuple[str, str, Dict[str, Any]]]:
    body = body.strip("\r").strip()
    if not body:
        return []
    if body.startswith("Monitor: "):
        return _split_dvr_remainder(body)
    return _split_simple(body)


TS_RE = re.compile(r"^\[(\d{4}-\d{2}-\d{2}_\d{2}:\d{2}:\d{2}:\d{3})\](.*)$")


def read_log_text(path: str) -> Tuple[str, str]:
    with open(path, "rb") as f:
        raw = f.read()
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16"), "utf-16"
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    for enc in ("utf-8", "gb18030"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8(replace)"


# ---------------------------------------------------------------------------
# 分析器
# ---------------------------------------------------------------------------


class Analyzer:
    def __init__(self, path: str) -> None:
        self.path = path
        self.file_size = os.path.getsize(path) if os.path.exists(path) else 0
        self.text, self.encoding = read_log_text(path)
        self.lines = self.text.splitlines()

        self.first_ts: Optional[str] = None
        self.last_ts: Optional[str] = None
        self.first_t: Optional[float] = None
        self.last_t: Optional[float] = None

        self.blank_lines = 0
        self.no_ts_lines = 0
        self.total_records = 0
        self.debug_counts: collections.Counter = collections.Counter()
        self.bracket_counts: collections.Counter = collections.Counter()
        self.unknown: List[Dict[str, Any]] = []
        self.noise: List[Dict[str, Any]] = []
        self.gnss_raw_fragments = 0
        self.hexdump_count = 0
        self.hexdump_latest: List[Dict[str, Any]] = []
        self.other_counts: collections.Counter = collections.Counter()

        # 启动/重启线索
        self.startup_markers: List[Dict[str, Any]] = []
        self.fopen_fails: List[Dict[str, Any]] = []
        self.fwrite_fails: List[Dict[str, Any]] = []
        self.fread_fails: List[Dict[str, Any]] = []
        self.ble_file_events: List[Dict[str, Any]] = []
        self.ble_file_errors: List[Dict[str, Any]] = []
        self.reset_events: List[Dict[str, Any]] = []
        self.task_create_fails: List[Dict[str, Any]] = []

        # Monitor 周期块
        self.blocks: List[Dict[str, Any]] = []
        self._cur_block: Optional[Dict[str, Any]] = None
        self.mode_lines: List[Dict[str, Any]] = []
        self.dvr_lines: List[Dict[str, Any]] = []

        # ECU/电源状态机事件日志
        self.power_events: List[Tuple[Optional[str], Optional[float], int, str]] = []

        # MQTT
        self.mqtt_events: List[Dict[str, Any]] = []
        self.mqtt_profile_statuses: List[Dict[str, Any]] = []

        # GNSS / LOC
        self.loc_events: List[Dict[str, Any]] = []
        self.gnss_fix_lines: List[Dict[str, Any]] = []
        self.gnss_ignore_count = 0
        self.gnss_ignore_latest: Optional[Rec] = None
        self.gnss_ignore_samples: List[Dict[str, Any]] = []
        self.gnss_bracket_events: List[Dict[str, Any]] = []
        self.gnss_st_latest: Optional[Dict[str, Any]] = None
        self.gnss_csq_latest: Optional[Dict[str, Any]] = None
        self.gnss_cell_events: List[Dict[str, Any]] = []
        self.gnss_fwver: Optional[str] = None
        self.gnss_fwver_ev: Optional[Rec] = None
        self.gnss_uart_ret: collections.Counter = collections.Counter()
        self.gnss_uart_events: List[Dict[str, Any]] = []
        self.gnss_flag_events: List[Dict[str, Any]] = []
        self.gnss_other_events: List[Dict[str, Any]] = []

        # BT / BLE
        self.bt_auth: List[Dict[str, Any]] = []
        self.bt_reboots: List[Dict[str, Any]] = []
        self.bt_events: List[Dict[str, Any]] = []
        self.bt_errors: List[Dict[str, Any]] = []
        self.ble_events: List[Dict[str, Any]] = []

        # UART / COMM
        self.uart_events: List[Dict[str, Any]] = []
        self.uart_failures: List[Dict[str, Any]] = []
        self.aa55_rx_count = 0
        self.aa55_rx_latest: Optional[Rec] = None
        self.aa55_cmd_counts: collections.Counter = collections.Counter()

        # BMS / 整车
        self.bms_events: List[Dict[str, Any]] = []
        self.socread_steps: List[Tuple[Optional[str], Optional[float], int, str]] = []
        self.bms_plug_lost: List[Dict[str, Any]] = []
        self.bms_metrics: collections.Counter = collections.Counter()
        self.bms_ala_limit: List[Dict[str, Any]] = []
        self.bms_err_ala_values: List[int] = []

        # 胎压
        self.tire_snapshots: List[Dict[str, Any]] = []
        self._tire_cur: Optional[Dict[str, Any]] = None
        self.tire_events: List[Dict[str, Any]] = []
        self.tire_aux: List[Dict[str, Any]] = []

        # OTA / IAP
        self.ota_events: List[Dict[str, Any]] = []
        self.ota_errors: List[Dict[str, Any]] = []
        self.ota_success: List[Dict[str, Any]] = []

        # 文件传输/语音
        self.file_events: List[Dict[str, Any]] = []
        self.file_errors: List[Dict[str, Any]] = []
        self.task_step_lines: List[Dict[str, Any]] = []
        self.voice_events: List[Dict[str, Any]] = []
        self.voice_errors: List[Dict[str, Any]] = []
        self.voice_sends: List[Dict[str, Any]] = []

        # IMU
        self.imu_dynamic: List[Dict[str, Any]] = []
        self.imu_dynamic_max_delay = 0
        self.imu_dynamic_latest: Optional[Dict[str, Any]] = None
        self.imu_acc_quiet: List[Dict[str, Any]] = []
        self.imu_done: List[Dict[str, Any]] = []
        self.imu_init_events: List[Dict[str, Any]] = []
        self.imu_other_events: List[Dict[str, Any]] = []
        self.imu_failures: List[Dict[str, Any]] = []

        # 三方外设
        self.third_lines: List[Dict[str, Any]] = []
        self.poll_requests: collections.Counter = collections.Counter()
        self.poll_latest: collections.Counter = collections.Counter()
        self.poll_latest_ev: Dict[str, Dict[str, Any]] = {}
        self.poll_total = 0

        # 其它
        self.bts_event_report_count = 0
        self.transfer_len_count = 0
        self.misc_counts: collections.Counter = collections.Counter()
        self.debug_switch_commands: List[Dict[str, Any]] = []
        self.debug_switch_states: List[Dict[str, Any]] = []

        self._last_ts: Optional[str] = None
        self._last_t: Optional[float] = None

    # ---- 解析入口 ---------------------------------------------------------

    def analyze(self) -> Dict[str, Any]:
        for idx, raw_line in enumerate(self.lines, 1):
            line = raw_line.rstrip("\r")
            if not line.strip():
                self.blank_lines += 1
                continue
            m = TS_RE.match(line)
            if m:
                ts = m.group(1)
                body = m.group(2)
                t = _parse_ts(ts)
                if self.first_ts is None:
                    self.first_ts = ts
                    self.first_t = t
                self.last_ts = ts
                self.last_t = t
                self._last_ts = ts
                self._last_t = t
            else:
                ts = None
                t = None
                body = line
                self.no_ts_lines += 1
            for tag, seg, data in split_body(body):
                if data.get("inherit_ts") and ts is None and self._last_ts is not None:
                    rec = Rec(self._last_ts, self._last_t, idx, line, seg, tag, data)
                else:
                    rec = Rec(ts or self._last_ts, t if t is not None else self._last_t, idx, line, seg, tag, data)
                self._feed(rec)

        self._finalize_block()
        modules = self._build_modules()
        summary = self._build_summary(modules)
        debug_info = self._debug_channels()
        return {
            "tool": "qdm562-cdc-status",
            "version": VERSION,
            "file": {
                "path": os.path.abspath(self.path),
                "name": os.path.basename(self.path),
                "size": self.file_size,
                "encoding": self.encoding,
                "total_lines": len(self.lines),
                "blank_lines": self.blank_lines,
                "no_timestamp_lines": self.no_ts_lines,
                "valid_print_count": self.total_records,
                "time_range": {
                    "start": self.first_ts,
                    "end": self.last_ts,
                    "duration_seconds": (self.last_t - self.first_t) if (self.first_t is not None and self.last_t is not None) else None,
                },
            },
            "summary": summary,
            "modules": modules,
            "debug_channels": debug_info,
            "prelude": self._prelude_info(),
            "unknown": self.unknown[:30],
            "noise": self.noise[:10],
        }

    # ---- feed -------------------------------------------------------------

    def _feed(self, rec: Rec) -> None:
        self.total_records += 1
        tag = rec.tag
        if tag == "Other":
            self._feed_other(rec)
            return
        if tag not in ("HexDump", "GNSSRaw"):
            self.debug_counts[tag] += 1
        if tag == "Monitor":
            self._feed_monitor(rec)
        elif tag == "DVR":
            self._feed_dvr(rec)
        elif tag == "MQTT":
            self._feed_mqtt(rec)
        elif tag == "LOC":
            self._feed_loc(rec)
        elif tag == "BT":
            self._feed_bt(rec)
        elif tag == "BLE":
            self._feed_ble(rec)
        elif tag == "COMM":
            self._feed_comm(rec)
        elif tag == "OTA":
            self._feed_ota_prefix(rec)
        elif tag == "IAP":
            self._feed_ota_prefix(rec)
        elif tag == "GNSS":
            self._feed_gnss_prefix(rec)
        elif tag in ("LCC", "LOG", "ODM", "IMU", "IOV", "_5AA5", "File"):
            self._feed_misc_prefix(rec)
        elif tag == "BLEFile":
            self._feed_ble_file(rec)
        elif tag == "Bracket":
            self._feed_bracket(rec)
        elif tag == "DynamicCalib":
            self._feed_dynamic_calib(rec)
        elif tag == "ThirdParty":
            self._feed_third(rec)
        elif tag == "HexDump":
            self.hexdump_count += 1
            if len(self.hexdump_latest) < 5:
                self.hexdump_latest.append(_ev(rec))
            else:
                self.hexdump_latest = self.hexdump_latest[1:] + [_ev(rec)]
        elif tag == "GNSSRaw":
            self.gnss_raw_fragments += 1
            self._parse_gnss_raw_fragment(rec)
        elif tag == "LSM6DS":
            self._feed_lsm6ds(rec)

    # ---- Monitor 块 -------------------------------------------------------

    def _new_block(self, rec: Rec, ecu_mode: int) -> Dict[str, Any]:
        b = {
            "ts": rec.ts,
            "t": rec.t,
            "line": rec.line_no,
            "ecu_mode": ecu_mode,
            "ecu_mode_ev": _ev(rec),
            "signal": None,
            "task": None,
            "bms2": None,
            "ota": None,
            "mqtt_upd": None,
            "set": None,
            "task_step": None,
            "dvr": None,
            "lines": 1,
            "raw_samples": [rec.raw[:220]],
        }
        self.blocks.append(b)
        return b

    def _cur(self) -> Optional[Dict[str, Any]]:
        if self._cur_block is None:
            return None
        return self._cur_block

    def _ensure_partial_block(self, rec: Rec) -> Dict[str, Any]:
        if self._cur_block is None:
            b = self._new_block(rec, -1)
            self._cur_block = b
            return b
        return self._cur_block

    def _finalize_block(self) -> None:
        self._cur_block = None

    def _feed_dvr(self, rec: Rec) -> None:
        d = rec.data or {}
        item = {"ts": rec.ts, "line": rec.line_no, "status5": d.get("status5"), "auto_record": d.get("auto_record"), "raw": rec.raw[:200]}
        self.dvr_lines.append(item)
        if self._cur_block is not None:
            self._cur_block["dvr"] = item
            self._cur_block["lines"] += 1

    def _feed_monitor(self, rec: Rec) -> None:
        b = rec.body
        # 1) 1Hz 周期块起始
        m = re.match(r"^Monitor \[LCC\]:ecu_mode:(\d+)$", b)
        if m:
            self._cur_block = self._new_block(rec, int(m.group(1)))
            return
        # 2) monitor0_task 的 MODE 行
        m = re.match(r"^Monitor MODE: (\d+)$", b)
        if m:
            self.mode_lines.append({"ts": rec.ts, "t": rec.t, "line": rec.line_no, "mode": int(m.group(1)), "ev": _ev(rec)})
            return
        # 3) Signal 行
        m = re.match(
            r"^Monitor Signal PWR:(\d+) ACC:(\d+) AUTO:(\d+) CHGing:(\d+) CHGDone: (\d+) OCB: (\d+),4VOUT: (\d+), Bat: (\d+), Volt: (\d+)\.$",
            b,
        )
        if m:
            vals = list(map(int, m.groups()))
            blk = self._ensure_partial_block(rec)
            blk["signal"] = {
                "pwr": vals[0], "acc": vals[1], "auto": vals[2], "chging": vals[3],
                "chgdone": vals[4], "ocb": vals[5], "vout4": vals[6], "bat": vals[7], "volt": vals[8],
            }
            blk["lines"] += 1
            return
        # 4) Task monitor 行
        m = re.match(
            r"^Monitor Task monitor: (\d+), mqtt: (\d+), gnss: (\d+), BLE: (\d+), uartComm: (\d+), crypto_status: (\d+)$",
            b,
        )
        if m:
            v = list(map(int, m.groups()))
            blk = self._ensure_partial_block(rec)
            blk["task"] = {"ecu_mode": v[0], "mqtt": v[1], "gnss": v[2], "ble": v[3], "uart": v[4], "crypto": v[5]}
            blk["task_ev"] = _ev(rec)
            blk["lines"] += 1
            return
        # 5) BMS2.0 行
        m = re.match(
            r"^Monitor BMS2\.0: (\d+), BOOL: ([0-9a-fA-F]+), Heap: (\d+), CPU: %(\d+), FS: (\d+), URL: (\d+) GNSS_FLAG: (\d+), poll: (\d+)\.$",
            b,
        )
        if m:
            blk = self._ensure_partial_block(rec)
            blk["bms2"] = {
                "bms20": int(m.group(1)), "ecu_bool": int(m.group(2), 16), "ecu_bool_raw": m.group(2),
                "heap": int(m.group(3)), "cpu": int(m.group(4)), "fs": int(m.group(5)), "url": int(m.group(6)),
                "gnss_flag": int(m.group(7)), "poll": int(m.group(8)),
            }
            blk["lines"] += 1
            return
        # 6) OTA/IAP 行
        m = re.match(r"^Monitor OTA flag: (\d+), IAP flag: (\d+), IAP convert: (\d+), OTA status: (?:0[xX])?([0-9a-fA-F]+)$", b)
        if m:
            blk = self._ensure_partial_block(rec)
            blk["ota"] = {
                "ota_flag": int(m.group(1)), "iap_flag": int(m.group(2)), "iap_convert": int(m.group(3)),
                "ota_status": int(m.group(4), 16), "ota_status_raw": m.group(4),
            }
            blk["lines"] += 1
            return
        # 7) mqtt upd / NB_INF_BOOL 行
        m = re.match(
            r"^Monitor mqtt upd: (\d+), CHG online: (\d+), TFT upd: (\d+), online: (\d+), send: (\d+) NB_INF_BOOL (0x[0-9a-fA-F]+)$",
            b,
        )
        if m:
            blk = self._ensure_partial_block(rec)
            blk["mqtt_upd"] = {
                "mqtt_upd": int(m.group(1)), "chg_online": int(m.group(2)), "tft_upd": int(m.group(3)),
                "online": int(m.group(4)), "send": int(m.group(5)), "nb_inf_bool": int(m.group(6), 16),
                "nb_inf_bool_raw": m.group(6),
            }
            blk["lines"] += 1
            return
        # 8) Monitor set x bool x
        m = re.match(r"^Monitor Monitor set ([0-9a-fA-F]+) bool ([0-9a-fA-F]+)$", b)
        if m:
            blk = self._ensure_partial_block(rec)
            blk["set"] = {"set": int(m.group(1), 16), "rtstate_bool2": int(m.group(2), 16), "set_raw": m.group(1), "rtstate_raw": m.group(2)}
            blk["lines"] += 1
            return
        # 9) Task step / code
        m = re.match(r"^Monitor Task step: (\d+), code: (\d+)$", b)
        if m:
            blk = self._ensure_partial_block(rec)
            step, code = int(m.group(1)), int(m.group(2))
            blk["task_step"] = {"step": step, "code": code}
            blk["lines"] += 1
            self.task_step_lines.append({"ts": rec.ts, "t": rec.t, "line": rec.line_no, "step": step, "code": code, "ev": _ev(rec)})
            return
        # 10) GNSS ST / CSQ
        m = re.match(r"^Monitor ST: (-?\d+), TIME: (\d+)-(\d+)-(\d+)\s+(\d+):(\d+):(\d+)\.$", b)
        if m:
            self.gnss_st_latest = {
                "ts": rec.ts, "line": rec.line_no, "stamp": int(m.group(1)),
                "time": f"{m.group(2)}-{m.group(3)}-{m.group(4)} {m.group(5)}:{m.group(6)}:{m.group(7)}",
                "ev": _ev(rec),
            }
            return
        m = re.match(r"^Monitor CSQ : (-?\d+), SIG: (-?\d+), View: (-?\d+) - (-?\d+)\.$", b)
        if m:
            self.gnss_csq_latest = {
                "ts": rec.ts, "line": rec.line_no, "csq": int(m.group(1)), "sig": int(m.group(2)),
                "gp_view": int(m.group(3)), "gb_view": int(m.group(4)), "ev": _ev(rec),
            }
            return
        # 11) 胎压
        m = re.match(r"^Monitor TIREPRESS bt: (\d+) mac: (\d+)\s+scan: (\d+)$", b)
        if m:
            self._tire_cur = {
                "ts": rec.ts, "t": rec.t, "line": rec.line_no, "bt": int(m.group(1)),
                "mac": int(m.group(2)), "scan": int(m.group(3)), "evs": [_ev(rec)],
            }
            self.tire_snapshots.append(self._tire_cur)
            return
        m = re.match(r"^Monitor RT press: ([0-9a-fA-F]+), temp: ([0-9a-fA-F]+)$", b)
        if m:
            if self._tire_cur is not None:
                self._tire_cur["rt_press"] = int(m.group(1), 16)
                self._tire_cur["temp"] = int(m.group(2), 16)
                self._tire_cur["evs"].append(_ev(rec))
            return
        m = re.match(r"^Monitor status: ([0-9a-fA-F]+), high: ([0-9a-fA-F]+), low: ([0-9a-fA-F]+)$", b)
        if m:
            if self._tire_cur is not None:
                self._tire_cur["status"] = int(m.group(1), 16)
                self._tire_cur["high"] = int(m.group(2), 16)
                self._tire_cur["low"] = int(m.group(3), 16)
                self._tire_cur["evs"].append(_ev(rec))
            return
        m = re.match(r"^Monitor COUNT: ([0-9a-fA-F]+)$", b)
        if m:
            if self._tire_cur is not None:
                self._tire_cur["count"] = int(m.group(1), 16)
                self._tire_cur["evs"].append(_ev(rec))
            return
        if b in ("Monitor LOCAL BT OPEN SCAN", "Monitor LOCAL BT CLOSE SCAN", "Monitor BT whitelist clear"):
            self.tire_events.append({"ts": rec.ts, "line": rec.line_no, "event": b[len("Monitor "):], "ev": _ev(rec)})
            return
        # 12) 外设轮询请求（仅证明发起请求）
        m = re.match(r"^Monitor (Read .*)$", b)
        if m:
            req = m.group(1).strip()
            norm = re.sub(r"-?\d+", "N", req)
            self.poll_requests[norm] += 1
            self.poll_total += 1
            self.poll_latest[norm] = rec.t or 0.0
            self.poll_latest_ev[norm] = _ev(rec)
            return
        # 13) BMS / SOCREAD / 上报辅助
        m = re.match(r"^Monitor bms_moni_way = (-?\d+)$", b)
        if m:
            self.bms_metrics["bms_moni_way"] += 1
            self.bms_events.append({"ts": rec.ts, "line": rec.line_no, "type": "bms_moni_way", "value": int(m.group(1)), "ev": _ev(rec)})
            return
        m = re.match(r"^Monitor bms_err_ala_nums = (-?\d+)$", b)
        if m:
            val = int(m.group(1))
            self.bms_err_ala_values.append(val)
            self.bms_metrics["bms_err_ala_nums"] += 1
            self.bms_events.append({"ts": rec.ts, "line": rec.line_no, "type": "bms_err_ala_nums", "value": val, "ev": _ev(rec)})
            return
        m = re.match(r"^Monitor bms_report way = (-?\d+)(?:,num = (-?\d+))?$", b)
        if m:
            self.bms_metrics["bms_report_way"] += 1
            self.bms_events.append({"ts": rec.ts, "line": rec.line_no, "type": "bms_report_way", "value": int(m.group(1)), "num": m.group(2), "ev": _ev(rec)})
            return
        if b == "Monitor bms_report_zero":
            self.bms_metrics["bms_report_zero"] += 1
            self.bms_events.append({"ts": rec.ts, "line": rec.line_no, "type": "bms_report_zero", "ev": _ev(rec)})
            return
        m = re.match(r"^Monitor (BMS\d) (plug|lost)\.+$", b)
        if m:
            item = {"ts": rec.ts, "line": rec.line_no, "bms": m.group(1), "event": m.group(2), "ev": _ev(rec)}
            self.bms_plug_lost.append(item)
            return
        m = re.match(r"^Monitor (package_bms_info len: \d+|ala_bms_report_limit|powerUp_commit_flag|acc off poll|bms_alarm.*)$", b)
        if m:
            key = "package_bms_info" if "package_bms_info" in b else b[len("Monitor "):]
            self.bms_metrics[key] += 1
            if "ala_bms" in b:
                self.bms_ala_limit.append({"ts": rec.ts, "line": rec.line_no, "ev": _ev(rec)})
            self.bms_events.append({"ts": rec.ts, "line": rec.line_no, "type": key, "ev": _ev(rec)})
            return
        m = re.match(r"^Monitor SOCREAD step:\s*(\w+)$", b)
        if m:
            self.socread_steps.append((rec.ts, rec.t, rec.line_no, m.group(1)))
            return
        # 14) 语音辅助
        m = re.match(r"^Monitor Voices match: (-?\d+), (-?\d+), (-?\d+), (-?\d+)$", b)
        if m:
            self.voice_events.append({"ts": rec.ts, "line": rec.line_no, "type": "Voices match", "values": list(map(int, m.groups())), "ev": _ev(rec)})
            return
        m = re.match(r"^Monitor RULES dis: (.+)$", b)
        if m:
            self.voice_events.append({"ts": rec.ts, "line": rec.line_no, "type": "RULES", "text": b, "ev": _ev(rec)})
            return
        if re.match(r"^Monitor (VOICESEND_.*|Voice .*|voices_info_len:.*|tire_alarm_len:.*)$", b):
            self._feed_voice_monitor(rec, b)
            return
        # 15) BT monitor 辅助
        if b.startswith("Monitor HCI complete event") or b.startswith("Monitor Begin Gnss") or b.startswith("Monitor RULES"):
            if b.startswith("Monitor HCI complete"):
                self.bt_events.append({"ts": rec.ts, "line": rec.line_no, "type": "HCI_complete", "text": b, "ev": _ev(rec)})
                return
            if b.startswith("Monitor Begin Gnss"):
                self.loc_events.append({"ts": rec.ts, "line": rec.line_no, "type": "begin_gnss_fix", "text": b, "ev": _ev(rec)})
                return
        # 16) OTA/IAP / 文件 / 音频 monitor 事件
        if self._feed_monitor_ota(rec, b):
            return
        if self._feed_monitor_file_debug(rec, b):
            return
        # 17) 电源/模式状态机日志
        if self._feed_power_event(rec, b):
            return
        # 18) 任务创建失败
        m = re.match(r"^Monitor Failed create (.+) code: (-?\d+)$", b)
        if m:
            item = {"ts": rec.ts, "line": rec.line_no, "task": m.group(1), "code": int(m.group(2)), "ev": _ev(rec)}
            self.task_create_fails.append(item)
            return
        # 19) UART 调试辅助
        if re.match(r"^Monitor (Read bt data|step: \d+, type: \d+|third part: [0-9a-fA-Fx]+|reSend_iapData|AA55 frame|cmd check|print \d+,\d+|UARTCOMM_|monitor step:)", b):
            self.uart_events.append({"ts": rec.ts, "line": rec.line_no, "text": b, "ev": _ev(rec)})
            return
        if b.startswith("Monitor monitor:") or b.startswith("Monitor monitor "):
            # 例如 monitor: 4, mqtt: ... / monitor pwrwelling successfully 已由 power 分支处理
            if b.startswith("Monitor monitor:"):
                self.power_events.append((rec.ts, rec.t, rec.line_no, b))
                return
        # 20) 蓝牙控制 monitor 行
        if b in ("Monitor BT open", "Monitor BT close") or b.startswith("Monitor Save bt flag:") or b.startswith("Monitor BT open") or b.startswith("Monitor BT close"):
            self.bt_events.append({"ts": rec.ts, "line": rec.line_no, "type": b, "ev": _ev(rec)})
            return
        # 21) 启动/角度线索
        if "read_install_angle" in b or "read_vcu_install_angle" in b:
            self.startup_markers.append({"ts": rec.ts, "line": rec.line_no, "text": b, "ev": _ev(rec)})
            self.imu_other_events.append({"ts": rec.ts, "line": rec.line_no, "text": b, "ev": _ev(rec)})
            return
        # 未知 Monitor 行归 Other
        self._feed_other(rec)

    # ---- 电源状态机辅助 ----------------------------------------------------

    def _feed_power_event(self, rec: Rec, b: str) -> bool:
        patterns = (
            "monitor_wakeUp", "monitor waking successfully", "ECU enter fast mode", "monitor_pwrsaveinto",
            "enter monitor_pwrsaving successfully", "PowerSaving count down", "monitor_pwrwell",
            "monitor pwrwelling successfully", "MONITOR_PWRSAVE", "monitor: ", "Fall into PowerSave",
            "Fall into <<<<<<<<", "monitor_fallInto", "monitor falling successfully", "Enter into sleep",
            "FAST mode wakeup", "stop exit type:", "Enter into stop", "monitor stop mode enter",
            "monitor enter stop successfully", "stop mode count down", "monitor_stop_exit",
            "monitor stop exit successfully", "stop_mode_handler MONITOR_STOP_EXIT", "Save bt flag",
            "monitor_PowerSaving,power reset", "charging continue", "ch_flg:", "ECU charging exit pwrsave mode",
            "monitor_power", "monitor enter stop", "stop_mode_reset", "monitor_mode_stop_check",
            ">>>>>> stop_mode_reset", "<<<<<<<set flag and report", "<<<<<<<stop mode close task",
        )
        for p in patterns:
            if p in b:
                self.power_events.append((rec.ts, rec.t, rec.line_no, b))
                if "power reset" in b or "stop_mode_reset" in b:
                    self.reset_events.append({"ts": rec.ts, "line": rec.line_no, "text": b, "kind": "power_reset", "ev": _ev(rec)})
                return True
        if b.startswith("Monitor [zhaoyong debug reset]"):
            self.reset_events.append({"ts": rec.ts, "line": rec.line_no, "text": b, "kind": "debug_reset", "ev": _ev(rec)})
            return True
        return False

    # ---- OTA / 文件 / 语音 Monitor ----------------------------------------

    def _feed_monitor_ota(self, rec: Rec, b: str) -> bool:
        # 排除 Monitor OTA flag 行（已在块解析中处理）
        if b.startswith("Monitor OTA flag:"):
            return False
        triggers = (
            "OTA-finish", "ota ecu err", "OTA_STEP_FINISH", "set ota suc flag", "iap part success",
            "iap tft con", "wait dis reset", "Enter send,g_iap_filesize", "dwret =", "report moni info",
            "report part prog", "get tag ver", "file size", "fit part moni data", "part moni begin",
            "ecu ota reset set moni data", "flag open nimble_os", "send_sucess", "send fail",
            "send nimble_os", "send dis nimble_os", "nimble_os", "lingbo os ver", "convert cur ver",
            "ota_report", "report otaack", "init ota pro info", "cancel ota frame report",
            "OTA_STA_", "IAP_STATE_", "iap_all_done", "iap part transdone", "change iap state",
            "begin iap", "part sup iapv3", "uart_reSend_iapData",
        )
        if any(t in b for t in triggers):
            item = {"ts": rec.ts, "line": rec.line_no, "text": b, "ev": _ev(rec)}
            self.ota_events.append(item)
            low = b.lower()
            if any(k in low for k in ("err", "fail", "timeout")) and not any(k in low for k in ("send fail",)):
                self.ota_errors.append(item)
            if any(k in b for k in ("OTA-finish", "IAP_STATE_FINISH", "iap_all_done", "iap part success", "OTA_STEP_FINISH", "set ota suc flag", "OVER")):
                self.ota_success.append(item)
            return True
        return False

    def _feed_monitor_file_debug(self, rec: Rec, b: str) -> bool:
        patterns = (
            "total len :", "write file:", "file size:", "trans crc:", "error: ", "Step: ",
            "Resume full ack:", "trans crc32:", "Trans task:", "trans resend", "Discard stale ACK",
            "Next segment waiting", "Segment transmission completed", "eCode:", "Trans task",
            "voiceInfo_crc32_valid", "RULES dis:", "Point:", "voiceSend_recv", "parse_index_from_url",
            "parse_type_from_url", "xxxcount:",
        )
        if any(p in b for p in patterns):
            item = {"ts": rec.ts, "line": rec.line_no, "text": b, "ev": _ev(rec)}
            if "Voice" in b or "voice" in b or "RULES" in b or "trans" in b.lower() and "voice" in b.lower():
                self.voice_events.append(item)
            else:
                self.file_events.append(item)
                if "error:" in b:
                    self.file_errors.append(item)
            return True
        return False

    def _feed_voice_monitor(self, rec: Rec, b: str) -> None:
        item = {"ts": rec.ts, "line": rec.line_no, "text": b, "ev": _ev(rec)}
        self.voice_events.append(item)
        if "VOICESEND_STEP_START" in b or "VOICESEND_STEP_SEND" in b or "VOICESEND_CODE_TIMEOUT" in b or "Voice trans send start failed" in b:
            self.voice_sends.append(item)
        if any(k in b for k in ("TIMEOUT", "failed", "error", "FAIL")):
            self.voice_errors.append(item)

    # ---- MQTT -------------------------------------------------------------

    def _mqtt_add(self, rec: Rec, typ: str, **kw: Any) -> Dict[str, Any]:
        item = {"ts": rec.ts, "t": rec.t, "line": rec.line_no, "type": typ}
        item.update(kw)
        item["ev"] = _ev(rec)
        self.mqtt_events.append(item)
        return item

    def _feed_mqtt(self, rec: Rec) -> None:
        b = rec.body[len("MQTT "):].strip()
        if b == "mqtt_network_register =====":
            self._mqtt_add(rec, "network_register_start")
            return
        if b.startswith("wait for network register done"):
            self._mqtt_add(rec, "wait_network_register")
            return
        if b.startswith("doing network activating"):
            self._mqtt_add(rec, "network_activating")
            return
        m = re.match(r"profile\((\d+)\) status: (\d+)", b)
        if m:
            item = self._mqtt_add(rec, "profile_status", profile=int(m.group(1)), status=int(m.group(2)))
            self.mqtt_profile_statuses.append(item)
            return
        m = re.match(r"info\.profile_idx: (\d+)", b)
        if m:
            self._mqtt_add(rec, "profile_idx", idx=int(m.group(1)))
            return
        m = re.match(r"info\.v4\.addr\.ip: (.+)$", b)
        if m:
            self._mqtt_add(rec, "ip", ip=m.group(1).strip())
            return
        if b.startswith("mqtt server connect successfully"):
            self._mqtt_add(rec, "tcp_connect_success")
            return
        m = re.match(r"mqtt server connect failed (-?\d+)", b)
        if m:
            self._mqtt_add(rec, "tcp_connect_fail", ret=int(m.group(1)))
            return
        if b.startswith("mqtt_connect."):
            self._mqtt_add(rec, "mqtt_connect_start")
            return
        if b.startswith("mqtt_connect mqtt_server_register failed"):
            self._mqtt_add(rec, "server_register_failed")
            return
        if b.startswith("mqtt_connect mqtt_server_subcribe failed"):
            self._mqtt_add(rec, "subscribe_failed")
            return
        if b.startswith("mqtt_connect mqtt_server_connect failed"):
            self._mqtt_add(rec, "server_connect_failed")
            return
        m = re.match(r"Return code from MQTT connect is (-?\d+)", b)
        if m:
            self._mqtt_add(rec, "connack", ret=int(m.group(1)))
            return
        m = re.match(r"rtc_syncBy_ntp_callback: (-?\d+)", b)
        if m:
            self._mqtt_add(rec, "ntp_callback", status=int(m.group(1)))
            return
        m = re.match(r"ntp_server:(.+)$", b)
        if m:
            self._mqtt_add(rec, "ntp_server", server=m.group(1).strip())
            return
        if "DNS fail" in b:
            self._mqtt_add(rec, "dns_fail")
            return
        if "network register fail" in b:
            self._mqtt_add(rec, "network_register_fail")
            return
        if re.match(r"mqtt open datacall_start(_02)? failed", b):
            self._mqtt_add(rec, "datacall_fail")
            return
        if b == "RESET DATA CALL":
            self._mqtt_add(rec, "reset_data_call")
            return
        if b.startswith("MQTT_STATE_CLOSED register successfully"):
            self._mqtt_add(rec, "register_success")
            return
        m = re.match(r"MQTT_STATE_CLOSED register failed retry: (\d+)", b)
        if m:
            self._mqtt_add(rec, "register_fail_retry", count=int(m.group(1)))
            return
        if b.startswith("MQTT_STATE_REGISTER connect successfully"):
            self._mqtt_add(rec, "connect_success")
            return
        if b.startswith("MQTT_STATE_REGISTER connect failed"):
            self._mqtt_add(rec, "connect_failed")
            return
        m = re.match(r"ret: (-?\d+), nwError_count==========: (\d+)", b)
        if m:
            self._mqtt_add(rec, "ret", ret=int(m.group(1)), nw_error_count=int(m.group(2)))
            return
        if b == "mqtt_connect_manage":
            self._mqtt_add(rec, "connect_manage")
            return
        m = re.match(r"mqtt publish ([0-9a-fA-F]+), ([0-9a-fA-F]+) data successfully: (\d+)", b)
        if m:
            self._mqtt_add(rec, "publish_ok", pub_type=m.group(1), data0=m.group(2), length=int(m.group(3)))
            return
        m = re.match(r"mqtt publish error: (-?\d+)", b)
        if m:
            self._mqtt_add(rec, "publish_error", ret=int(m.group(1)))
            return
        if b.startswith("MQTT_PUB_DATA failed"):
            self._mqtt_add(rec, "pub_data_failed")
            return
        if b.startswith("MQTT_CONN_HW_ERROR"):
            self._mqtt_add(rec, "conn_hw_error")
            return
        m = re.match(r"MQTT_CONN_PG_ERROR: (-?\d+)", b)
        if m:
            self._mqtt_add(rec, "conn_pg_error", ret=int(m.group(1)))
            return
        if b.startswith("MQTT Disconnected"):
            self._mqtt_add(rec, "disconnected", text=b)
            return
        if b.startswith("Message arrived") or b.startswith("iov return Publish code"):
            self._mqtt_add(rec, "rx_or_publish_debug", text=b[:180])
            return
        if any(k in b.lower() for k in ("fail", "error", "busy", "no match")):
            self._mqtt_add(rec, "other_attention", text=b[:180])
            return
        self._mqtt_add(rec, "other", text=b[:180])

    # ---- LOC / GNSS -------------------------------------------------------

    def _loc_add(self, rec: Rec, typ: str, **kw: Any) -> Dict[str, Any]:
        item = {"ts": rec.ts, "line": rec.line_no, "type": typ}
        item.update(kw)
        item["ev"] = _ev(rec)
        self.loc_events.append(item)
        return item

    def _feed_loc(self, rec: Rec) -> None:
        b = rec.body[len("LOC "):].strip()
        m = re.match(r"LOC_GNSS_FIX speed = (-?\d+)\s+gnss_speed = ([-0-9.]+)", b)
        if m:
            self._loc_add(rec, "fix_speed", speed=int(m.group(1)), gnss_speed=float(m.group(2)))
            return
        m = re.match(
            r"LOC_GNSS_FIX Mask: ([0-9a-fA-F]+), Fix:(-?\d+) sig: (-?\d+) lat: ([-0-9.]+) lon: ([-0-9.]+), H: ([-0-9.]+), D: ([-0-9.]+), Sate use (-?\d+), Sata view: gp (-?\d+) - gb (-?\d+)\. HDOP: ([-0-9.]+)",
            b,
        )
        if m:
            item = {
                "ts": rec.ts, "t": rec.t, "line": rec.line_no,
                "mask": m.group(1), "fix": int(m.group(2)), "sig": int(m.group(3)),
                "lat": float(m.group(4)), "lon": float(m.group(5)), "alt": float(m.group(6)),
                "direction": float(m.group(7)), "sate_use": int(m.group(8)),
                "gp_view": int(m.group(9)), "gb_view": int(m.group(10)), "hdop": float(m.group(11)),
                "ev": _ev(rec),
            }
            self.gnss_fix_lines.append(item)
            self.loc_events.append({"ts": rec.ts, "line": rec.line_no, "type": "fix_detail", "ev": _ev(rec)})
            return
        if b.startswith("LOC_STATE_CLOSED open successfully"):
            self._loc_add(rec, "open_success")
            return
        if b.startswith("LOC_STATE_CLOSED open failed"):
            self._loc_add(rec, "open_failed")
            return
        if b.startswith("LOC_STATE_GNSS_SCAN close successfully"):
            self._loc_add(rec, "scan_close_success")
            return
        if b.startswith("LOC_STATE_GNSS_SCAN close failed"):
            self._loc_add(rec, "scan_close_failed")
            return
        if b.startswith("LOC_STATE_GNSS_FIX close successfully"):
            self._loc_add(rec, "fix_close_success")
            return
        if b.startswith("LOC_STATE_GNSS_FIX close failed"):
            self._loc_add(rec, "fix_close_failed")
            return
        m = re.match(r">+Ignore GNSS: (\d+)\s?(.*)$", b)
        if m:
            self.gnss_ignore_count += 1
            self.gnss_ignore_latest = rec
            payload = m.group(2).replace("<<<<<<<.", "").strip()
            if len(self.gnss_ignore_samples) < 3:
                self.gnss_ignore_samples.append(_ev(rec))
            self._extract_gnss_payload(payload, rec)
            return
        if b.startswith("gnss close failed"):
            self._loc_add(rec, "close_failed")
            return
        if b.startswith("GNSS close"):
            self._loc_add(rec, "closed")
            return
        m = re.match(r"TS: (-?\d+).*", b)
        if m:
            self._loc_add(rec, "cell_ts", text=b[:180])
            return
        if b.startswith("LTE cell changed") or b.startswith("LTE"):
            self.gnss_cell_events.append({"ts": rec.ts, "line": rec.line_no, "text": b[:180], "ev": _ev(rec)})
            return
        if "nmea output timeout" in b:
            self._loc_add(rec, "nmea_output_timeout", text=b[:180])
            return
        if "gnss open failed!" in b:
            self._loc_add(rec, "gnss_open_failed", text=b[:180])
            return
        if "gnss nmea parser init failed." in b:
            self._loc_add(rec, "nmea_parser_init_failed", text=b[:180])
            return
        if any(k in b.lower() for k in ("fail", "err", "timeout")):
            self._loc_add(rec, "other_attention", text=b[:180])
            return
        self._loc_add(rec, "other", text=b[:180])

    def _extract_gnss_payload(self, payload: str, rec: Rec) -> None:
        if "FWVer" in payload:
            m = re.search(r"FWVer\s+(\S+)", payload)
            if m:
                self.gnss_fwver = m.group(1)
                self.gnss_fwver_ev = rec

    def _parse_gnss_raw_fragment(self, rec: Rec) -> None:
        b = rec.body.strip()
        if "FWVer" in b:
            m = re.search(r"FWVer\s+(\S+)", b)
            if m and self.gnss_fwver is None:
                self.gnss_fwver = m.group(1)
                self.gnss_fwver_ev = rec

    def _feed_bracket(self, rec: Rec) -> None:
        m = re.match(r"^\[(\d+)\]\[([^\]]+)\]:(?:[A-Za-z]+):\s*(.*)$", rec.body)
        if not m:
            self.bracket_counts["unknown"] += 1
            return
        tag = m.group(2)
        msg = m.group(3).strip()
        self.bracket_counts[tag] += 1
        if tag == "gnss_uart_init":
            rm = re.search(r"ret:(-?\d+)", msg)
            ret = int(rm.group(1)) if rm else None
            item = {"ts": rec.ts, "line": rec.line_no, "tag": tag, "msg": msg, "ret": ret, "ev": _ev(rec)}
            self.gnss_uart_events.append(item)
            if ret is not None:
                self.gnss_uart_ret[ret] += 1
            return
        if tag == "ik_gnss_task":
            fm = re.search(r"gnss_flag:(0x[0-9a-fA-F]+)", msg)
            if fm:
                self.gnss_flag_events.append({"ts": rec.ts, "line": rec.line_no, "flag": fm.group(1), "ev": _ev(rec)})
            self.gnss_bracket_events.append({"ts": rec.ts, "line": rec.line_no, "tag": tag, "msg": msg, "ev": _ev(rec)})
            return
        if tag == "handle_get_ver_event":
            gm = re.search(r"gnss_type:(\d+)", msg)
            self.gnss_bracket_events.append({"ts": rec.ts, "line": rec.line_no, "tag": tag, "msg": msg, "gnss_type": int(gm.group(1)) if gm else None, "ev": _ev(rec)})
            return
        if tag in ("handle_fw_update_event", "ik_read_file_size"):
            self.gnss_bracket_events.append({"ts": rec.ts, "line": rec.line_no, "tag": tag, "msg": msg, "ev": _ev(rec)})
            return
        if any(k in msg.lower() for k in ("fail", "err", "timeout")) and tag not in ("ik_gnss_task",):
            self.gnss_bracket_events.append({"ts": rec.ts, "line": rec.line_no, "tag": tag, "msg": msg, "ev": _ev(rec)})
            return
        self.gnss_bracket_events.append({"ts": rec.ts, "line": rec.line_no, "tag": tag, "msg": msg, "ev": _ev(rec)})

    def _feed_gnss_prefix(self, rec: Rec) -> None:
        self.gnss_other_events.append({"ts": rec.ts, "line": rec.line_no, "text": rec.body[:180], "ev": _ev(rec)})

    # ---- BT / BLE ---------------------------------------------------------

    def _feed_bt(self, rec: Rec) -> None:
        b = rec.body[len("BT "):].strip()
        m = re.match(
            r"auth\[(-?\d+)\],conn st\[0x([0-9a-fA-F]+)\],crypt st\[(\d+)\],unlock en\[(\d+)\],br rssi rt\[(-?\d+)\],br rssi ref\[(-?\d+)\],le rssi rt\[(-?\d+)\],le rssi ref\[(-?\d+)\], user_index\[(-?\d+)\], ver:([0-9a-fA-F]+)",
            b,
        )
        if m:
            item = {
                "ts": rec.ts, "t": rec.t, "line": rec.line_no,
                "auth_allow": int(m.group(1)), "conn_status": int(m.group(2), 16),
                "crypto_status": int(m.group(3)), "unlock_enable": int(m.group(4)),
                "br_rt": int(m.group(5)), "br_ref": int(m.group(6)),
                "le_rt": int(m.group(7)), "le_ref": int(m.group(8)),
                "user_index": int(m.group(9)), "ver": m.group(10),
                "ev": _ev(rec),
            }
            self.bt_auth.append(item)
            return
        m = re.match(r"bt_reboot reason:([0-9a-fA-F]+), time:(\d+)", b)
        if m:
            item = {"ts": rec.ts, "line": rec.line_no, "reason": m.group(1), "time": m.group(2), "ev": _ev(rec)}
            self.bt_reboots.append(item)
            return
        if b.startswith("ble_adv_set"):
            self.bt_events.append({"ts": rec.ts, "line": rec.line_no, "type": b[:80], "text": b, "ev": _ev(rec)})
            return
        if any(k in b.lower() for k in ("failed", "fail", "error", "power reset")):
            item = {"ts": rec.ts, "line": rec.line_no, "text": b, "ev": _ev(rec)}
            self.bt_events.append(item)
            self.bt_errors.append(item)
            return
        if b.startswith("bt state :") or b.startswith("ECU BT") or b.startswith("OPEN BT") or b.startswith("bt stack init"):
            self.bt_events.append({"ts": rec.ts, "line": rec.line_no, "type": b[:80], "text": b, "ev": _ev(rec)})
            return
        self.bt_events.append({"ts": rec.ts, "line": rec.line_no, "type": b[:80], "text": b, "ev": _ev(rec)})

    def _feed_ble(self, rec: Rec) -> None:
        b = rec.body[len("BLE "):].strip()
        item = {"ts": rec.ts, "line": rec.line_no, "text": b[:180], "ev": _ev(rec)}
        self.ble_events.append(item)

    # ---- COMM / 其它前缀 --------------------------------------------------

    def _feed_comm(self, rec: Rec) -> None:
        b = rec.body[len("COMM "):].strip()
        item = {"ts": rec.ts, "line": rec.line_no, "text": b[:180], "ev": _ev(rec)}
        self.uart_events.append(item)
        if any(k in b.lower() for k in ("failed", "fail", "error")):
            self.uart_failures.append(item)

    def _feed_ota_prefix(self, rec: Rec) -> None:
        item = {"ts": rec.ts, "line": rec.line_no, "prefix": rec.tag, "text": rec.body[:200], "ev": _ev(rec)}
        self.ota_events.append(item)
        low = rec.body.lower()
        if any(k in low for k in ("fail", "error", "err", "timeout", "ssl init fail", "hand shake fail")):
            self.ota_errors.append(item)
        if any(k in rec.body for k in ("finish", "success", "sucess", "IAP_STATE_FINISH", "iap_all_done", "OTA-finish")):
            self.ota_success.append(item)

    def _feed_misc_prefix(self, rec: Rec) -> None:
        b = rec.body
        if rec.tag == "File":
            m = re.match(r"^File fopen file: (.+?) failed\.?$", b)
            if m:
                self.fopen_fails.append({"ts": rec.ts, "line": rec.line_no, "path": m.group(1), "ev": _ev(rec)})
                return
            m = re.match(r"^File (fwrite|fread) file: (.+?) failed,? code: (-?\d+)\.?$", b)
            if m:
                item = {"ts": rec.ts, "line": rec.line_no, "path": m.group(2), "code": int(m.group(3)), "ev": _ev(rec)}
                if m.group(1) == "fwrite":
                    self.fwrite_fails.append(item)
                else:
                    self.fread_fails.append(item)
                return
            self.other_counts["File_other"] += 1
            self._feed_other(rec)
            return
        if rec.tag == "_5AA5":
            if "Receive 5AA5" in b:
                self.aa55_rx_count += 1
                self.aa55_rx_latest = rec
                cm = re.search(r"cmd:\s*(\d+)", b)
                if cm:
                    self.aa55_cmd_counts[cm.group(1)] += 1
            else:
                self.uart_events.append({"ts": rec.ts, "line": rec.line_no, "text": b[:180], "ev": _ev(rec)})
            return
        if rec.tag == "IOV":
            self.other_counts["IOV_" + b.split()[0][:30] if b.split() else "IOV"] += 1
            return
        if rec.tag == "IMU":
            self.imu_other_events.append({"ts": rec.ts, "line": rec.line_no, "text": b[:180], "ev": _ev(rec)})
            return
        if rec.tag in ("ODM", "LCC", "LOG"):
            self.other_counts[rec.tag] += 1
            return
        self.other_counts[rec.tag] += 1

    # ---- IMU --------------------------------------------------------------

    def _feed_ble_file(self, rec: Rec) -> None:
        b = rec.body[len("FILE_DEBUG_LOG "):].strip()
        item = {"ts": rec.ts, "line": rec.line_no, "text": b[:200], "ev": _ev(rec)}
        self.ble_file_events.append(item)
        low = b.lower()
        if any(k in low for k in ("fail", "failed", "full", "error", "drop idx")):
            self.ble_file_errors.append(item)

    def _feed_dynamic_calib(self, rec: Rec) -> None:
        m = re.match(
            r"^Dynamic Calib: Accel=([-0-9.]+) mg, Gyro=([-0-9.]+) dps, Accel_SD=([-0-9.]+), Gyro_SD=([-0-9.]+), Static_Delay=(\d+)",
            rec.body,
        )
        if not m:
            return
        item = {
            "ts": rec.ts, "t": rec.t, "line": rec.line_no,
            "accel_mg": float(m.group(1)), "gyro_dps": float(m.group(2)),
            "accel_sd": float(m.group(3)), "gyro_sd": float(m.group(4)),
            "static_delay": int(m.group(5)), "ev": _ev(rec),
        }
        self.imu_dynamic_latest = item
        self.imu_dynamic.append(item)
        if item["static_delay"] > self.imu_dynamic_max_delay:
            self.imu_dynamic_max_delay = item["static_delay"]

    def _feed_lsm6ds(self, rec: Rec) -> None:
        b = rec.body
        item = {"ts": rec.ts, "t": rec.t, "line": rec.line_no, "text": b, "ev": _ev(rec)}
        if "init start" in b or "initialized" in b or "init done" in b or "enable done" in b or "chip ID" in b or "Detected" in b or "chip type set" in b or "calling enable" in b or "init: get_chip_type" in b:
            self.imu_init_events.append(item)
        if any(k in b.lower() for k in ("fail", "error", "err", "none")):
            # LSM6DS_CHIP_NONE=0 是常量打印，不代表失败
            if "LSM6DS_CHIP_NONE=0" not in b and "none" not in b.lower():
                self.imu_failures.append(item)
        self.imu_other_events.append(item)

    # ---- 三方外设 ---------------------------------------------------------

    def _feed_third(self, rec: Rec) -> None:
        b = rec.body.strip()
        m = re.match(r"^state: (-?\d+), PartID: ([0-9a-fA-F]+), valid: (-?\d+), Localkey: (.*?), ttr: (-?\d+)$", b)
        if not m:
            return
        self.third_lines.append({
            "ts": rec.ts, "t": rec.t, "line": rec.line_no,
            "state": int(m.group(1)), "part_id": int(m.group(2), 16), "part_id_raw": m.group(2),
            "valid": int(m.group(3)), "localkey": m.group(4), "ttr": int(m.group(5)),
            "ev": _ev(rec),
        })

    # ---- 其它/启动 --------------------------------------------------------

    def _feed_other(self, rec: Rec) -> None:
        b = rec.body.strip()
        # 噪声：控制字符或替换字符
        if any((ord(ch) < 0x20 and ch not in "\t") or ch == "\ufffd" for ch in b):
            self.noise.append(_ev(rec))
            return
        if "nmea output timeout!!!" in b or "gnss open failed!" in b or "gnss nmea parser init failed." in b:
            if "nmea output timeout!!!" in b:
                typ = "nmea_output_timeout"
            elif "gnss open failed!" in b:
                typ = "gnss_open_failed"
            else:
                typ = "nmea_parser_init_failed"
            self.loc_events.append({"ts": rec.ts, "t": rec.t, "line": rec.line_no, "type": typ, "text": b[:200], "ev": _ev(rec)})
            return
        if b.startswith("***********acc_quiet GET!") or "acc_quiet GET!" in b:
            item = {"ts": rec.ts, "t": rec.t, "line": rec.line_no, "ev": _ev(rec)}
            self.imu_acc_quiet.append(item)
            return
        m = re.match(r"Dynamic calibration done: offset=([-0-9.eE]+),([-0-9.eE]+),([-0-9.eE]+) rps", b)
        if m:
            self.imu_done.append({
                "ts": rec.ts, "t": rec.t, "line": rec.line_no,
                "offset": [float(m.group(1)), float(m.group(2)), float(m.group(3))], "ev": _ev(rec),
            })
            return
        if b.startswith("CHIP type:"):
            self.imu_other_events.append({"ts": rec.ts, "line": rec.line_no, "text": b, "ev": _ev(rec)})
            return
        if "imu timer start" in b or "Begin angle calibration" in b or "Angle calibration finish" in b or "imu_result.write_angle_flag" in b:
            self.imu_other_events.append({"ts": rec.ts, "line": rec.line_no, "text": b, "ev": _ev(rec)})
            return
        if b.startswith("ql_securedata_store") or b.startswith("ql_securedata_read"):
            item = {"ts": rec.ts, "line": rec.line_no, "text": b, "ev": _ev(rec)}
            self.imu_other_events.append(item)
            if "fail" in b:
                self.imu_failures.append(item)
            return
        m = re.match(r"tire bind len: (-?\d+)", b)
        if m:
            self.tire_aux.append({"ts": rec.ts, "line": rec.line_no, "text": b, "value": int(m.group(1)), "ev": _ev(rec)})
            return
        if b.startswith("Len:") and len(b) < 30:
            self.tire_aux.append({"ts": rec.ts, "line": rec.line_no, "text": b, "ev": _ev(rec)})
            return
        if b.startswith("mqtt_bts_event_report"):
            self.bts_event_report_count += 1
            return
        if b.startswith("trsnsfer_len:"):
            self.transfer_len_count += 1
            return
        if b.startswith("data:") or b.startswith("temp_des.p_data:"):
            self.other_counts["mqtt_report_aux"] += 1
            return
        if b.startswith("ik_icoe_get_agps_data_from_http"):
            self.gnss_other_events.append({"ts": rec.ts, "line": rec.line_no, "text": b, "ev": _ev(rec)})
            return
        if b.startswith("5JDAZ") or re.match(r"^[0-9A-Z]{10,}\.$", b):
            self.startup_markers.append({"ts": rec.ts, "line": rec.line_no, "text": b, "ev": _ev(rec)})
            return
        if "read_install_angle" in b or "read_vcu_install_angle" in b:
            self.startup_markers.append({"ts": rec.ts, "line": rec.line_no, "text": b, "ev": _ev(rec)})
            self.imu_other_events.append({"ts": rec.ts, "line": rec.line_no, "text": b, "ev": _ev(rec)})
            return
        if b.startswith("ota_ack,power reset") or b.startswith("*** ssl init fail") or b.startswith("*** ssl hand shake"):
            item = {"ts": rec.ts, "line": rec.line_no, "text": b, "ev": _ev(rec)}
            self.ota_events.append(item)
            if "fail" in b:
                self.ota_errors.append(item)
            elif "ota_ack,power reset" in b:
                self.reset_events.append({"ts": rec.ts, "line": rec.line_no, "text": b, "kind": "ota_reset", "ev": _ev(rec)})
            return
        if b.startswith("Monitor FILE:") or b.startswith("Monitor len report") or b.startswith("Monitor report data") or b.startswith("Monitor report gnss messaege"):
            # IMU 读安装角/云端或 GNSS 上报的长度/时间调试打印，不是故障
            self.gnss_other_events.append({"ts": rec.ts, "line": rec.line_no, "text": b[:180], "ev": _ev(rec)})
            return
        if b.startswith("CC1161W") or b.startswith("cc1161W"):
            self.noise.append(_ev(rec))
            return
        cmd_text = re.sub(r"^\d+,", "", b).strip()
        m_cmd = re.match(
            r"^(MONITOR|MQTT|BLE|_5AA5|IOV|OTA|IAP|COMM|LOC|LOG|LCC|GNSS|ODM|BLE_FILE|IMU)_DEBUG_(ENABLE|DISABLE|DIABLE)$",
            cmd_text,
        )
        m_odm = re.match(r"^ODM_(NTC_SNYC|CHECK_PAIR_INFO|CLEAR_PAIR_INFO)(_DISABLE)?$", cmd_text)
        if m_cmd or m_odm:
            self.debug_switch_commands.append(_ev(rec, text=f"{cmd_text}  (原始行: {rec.raw[:160]})"))
            if m_cmd:
                pfx2, state2 = m_cmd.group(1), m_cmd.group(2)
                tag_map = {"MONITOR": "Monitor", "BLE_FILE": "BLEFile"}
                tag2 = tag_map.get(pfx2, pfx2)
                self.debug_switch_states.append({"ts": rec.ts, "line": rec.line_no, "cmd": cmd_text, "channel": tag2, "action": "on" if state2 == "ENABLE" else "off"})
            return
        # 未识别行：保留前若干条供排查
        if len(self.unknown) < 50:
            self.unknown.append({"tag": rec.tag, "ev": _ev(rec)})

    # ---- 汇总模块 ---------------------------------------------------------

    def _block_mode_duration(self) -> Optional[float]:
        if self.blocks and self.blocks[0].get("t") is not None and self.blocks[-1].get("t") is not None:
            return self.blocks[-1]["t"] - self.blocks[0]["t"]
        return None

    def _build_modules(self) -> Dict[str, Dict[str, Any]]:
        modules: Dict[str, Dict[str, Any]] = {}
        modules["ecu"] = self._mod_ecu()
        modules["power"] = self._mod_power()
        modules["mqtt"] = self._mod_mqtt()
        modules["gnss"] = self._mod_gnss()
        modules["bt"] = self._mod_bt()
        modules["uart"] = self._mod_uart()
        modules["bms"] = self._mod_bms()
        modules["tire"] = self._mod_tire()
        modules["ota"] = self._mod_ota()
        modules["file_transfer"] = self._mod_file()
        modules["imu"] = self._mod_imu()
        modules["third_party"] = self._mod_third()
        modules["voice"] = self._mod_voice()
        return modules

    # ---- ECU --------------------------------------------------------------

    def _mod_ecu(self) -> Dict[str, Any]:
        timeline: List[Dict[str, Any]] = []
        last = None
        for b in self.blocks:
            m = b.get("ecu_mode")
            if m != last:
                timeline.append({"ts": b.get("ts"), "line": b.get("line"), "mode": m, "name": ECU_MODE_NAMES.get(m, str(m)), "ev": b.get("ecu_mode_ev")})
                last = m
        # MODE 独立行
        mode_timeline: List[Dict[str, Any]] = []
        lastm = None
        for ml in self.mode_lines:
            if ml["mode"] != lastm:
                mode_timeline.append({"ts": ml["ts"], "line": ml["line"], "mode": ml["mode"], "name": ECU_MODE_NAMES.get(ml["mode"], str(ml["mode"])), "ev": ml["ev"]})
                lastm = ml["mode"]
        latest_block = self.blocks[-1] if self.blocks else None
        latest_mode = latest_block.get("ecu_mode") if latest_block else (self.mode_lines[-1]["mode"] if self.mode_lines else None)
        ev: List[Dict[str, Any]] = []
        if latest_block:
            ev.append({"ts": latest_block["ts"], "line": latest_block["line"], "text": f"Monitor [LCC]:ecu_mode:{latest_block['ecu_mode']}"})
        if latest_block and latest_block.get("task_ev"):
            ev.append(latest_block["task_ev"])
        if self.mode_lines:
            ev.append(self.mode_lines[-1]["ev"])
        # 关键模式迁移事件
        for pe in self.power_events:
            ts, t, line, text = pe
            if any(k in text for k in ("monitor waking successfully", "ECU enter fast mode", "MONITOR_PWRSAVE", "Enter into sleep", "Fall into PowerSave", "monitor stop mode enter", "stop exit type", "FAIL", "power reset")):
                if len(ev) < 10:
                    ev.append({"ts": ts, "line": line, "text": text[:200]})
        # 周期断层
        gaps: List[Dict[str, Any]] = []
        if len(self.blocks) >= 2:
            for a, b in zip(self.blocks, self.blocks[1:]):
                if a.get("t") is None or b.get("t") is None:
                    continue
                gap = b["t"] - a["t"]
                if gap > 5.0:
                    gaps.append({"from": a["ts"], "to": b["ts"], "seconds": round(gap, 3), "from_line": a["line"], "to_line": b["line"]})
        bt_msgs = [x for x in self.power_events if "PowerSaving count down" in x[3] or "Falling count down" in x[3] or "stop mode count down" in x[3]]
        notes: List[str] = []
        if gaps:
            notes.append(
                "Monitor 1Hz 块存在时间断层: "
                + "; ".join(f"{g['from']} → {g['to']} (约 {_fmt_duration(g['seconds'])})" for g in gaps[:4])
                + "。优先排查抓包暂停/串口阻塞/休眠期间无 CDC 输出/日志拼接，不应直接判 ECU 故障。"
            )
        if self.task_create_fails:
            notes.append("存在任务创建失败打印: " + "; ".join(f"{x['task']} code={x['code']}" for x in self.task_create_fails[:4]))
        if self.reset_events:
            notes.append("存在复位/重置打印线索: " + "; ".join(f"{x['ts']} {x['text'][:80]}" for x in self.reset_events[:4]))
        # 重复初始化
        init_results = [x for x in self.imu_init_events if "initialized" in x["text"]]
        if len(init_results) >= 2:
            notes.append(f"启动窗口出现 {len(init_results)} 次 LSM6DS initialized（可能启动流程重复调用/抓包含多次启动，需结合完整 banner 判断，不直接判 ECU 重启）。")
        facts = {"ecu_mode": latest_mode, "latest_mode": latest_mode}
        if latest_mode == 4:
            return _module(
                "ok", "ECU_MODE_FAST(4)", "1Hz Monitor 周期块正常输出，当前处于 FAST 正常模式。", ev[:6],
                {
                    "blocks": len(self.blocks), "mode_lines": len(self.mode_lines), "timeline": timeline, "mode_timeline": mode_timeline,
                    "gaps_over_5s": gaps, "power_events_count": len(self.power_events), "power_events_tail": [
                        {"ts": x[0], "line": x[2], "text": x[3]} for x in self.power_events[-8:]
                    ],
                }, notes, facts,
            )
        if latest_mode == 8:
            rt = latest_block.get("set") if latest_block else None
            rtv = rt.get("rtstate_bool2") if rt else None
            notes.append("尾部进入 POWERSAVE 省电模式；CDC 在省电/休眠期间可能停止输出，样本可能在此结束。需更长抓包确认后续唤醒/休眠/停放流程。")
            if rtv is not None:
                notes.append(f"RTSTATE_BOOL2=0x{rtv:x} 解码: {decode_bits(rtv, RTSTATE_BOOL2_BITS) or '无位'}")
            return _module(
                "transient", "省电模式：ECU_MODE_PWRSAVE(8)（抓包尾部）",
                "最后 Monitor 块 ecu_mode=8，RTSTATE_BOOL2 bit0(POWERSAVE)=1；未见后续 PWRWELL/休眠/复位日志，样本仅到进入省电。",
                ev[:6],
                {
                    "blocks": len(self.blocks), "mode_lines": len(self.mode_lines), "timeline": timeline, "mode_timeline": mode_timeline,
                    "gaps_over_5s": gaps, "rtstate_bool2": rtv,
                }, notes, facts,
            )
        if latest_mode == 1:
            return _module("idle", "休眠：ECU_MODE_SLEEP(1)", "ECU 在休眠模式，CDC 可能无输出。", ev[:5], {"timeline": timeline, "gaps_over_5s": gaps}, notes, facts)
        if latest_mode == 9:
            return _module("info", "停放模式：ECU_MODE_STOP(9)", "ECU 处于停放模式（低功耗/监控），CDC 打印可能减少。", ev[:5], {"timeline": timeline, "gaps_over_5s": gaps}, notes, facts)
        if latest_mode in (2, 3, 5, 6, 7, 10, 11):
            return _module("transient", f"过渡/低功耗进行中：{ECU_MODE_NAMES.get(latest_mode, latest_mode)}", "ECU 模式处于过渡或低功耗流程。", ev[:6], {"timeline": timeline, "mode_timeline": mode_timeline, "gaps_over_5s": gaps}, notes, facts)
        if latest_mode == 0:
            return _module("unknown", "ECU_MODE_NULL(0)", "ecu_mode=0，可能为 FCT/特殊状态或未初始化。", ev[:6], {"timeline": timeline, "gaps_over_5s": gaps}, notes, facts)
        return _module("unknown", "未观察到 ECU 模式", "日志中缺少 `Monitor [LCC]:ecu_mode` 和 `Monitor MODE` 打印，可能是片段日志/过滤/未进入周期打印。", ev[:5], {"blocks": len(self.blocks), "mode_lines": len(self.mode_lines)}, notes, facts)

    # ---- 电源 / 电量 --------------------------------------------------------

    def _mod_power(self) -> Dict[str, Any]:
        signals = [b["signal"] for b in self.blocks if b.get("signal")]
        if not signals:
            return _module("unknown", "未观察到电源/Signal 打印", "日志中缺少 `Monitor Signal PWR...` 行。", [], {}, ["需包含完整 1Hz Monitor 块或启动窗口。"], {"pwr": None})
        latest = signals[-1]
        latest_block = next((b for b in reversed(self.blocks) if b.get("signal")), None)
        bat_vals = [x["bat"] for x in signals if x.get("bat") is not None]
        volt_vals = [x["volt"] for x in signals if x.get("volt") is not None]
        ev = []
        if latest_block and latest_block.get("signal"):
            ev.append({"ts": latest_block["ts"], "line": latest_block["line"], "text": "Signal PWR:%d ACC:%d AUTO:%d CHGing:%d CHGDone:%d OCB:%d,4VOUT:%d, Bat:%d, Volt:%d" % (
                latest["pwr"], latest["acc"], latest["auto"], latest["chging"], latest["chgdone"], latest["ocb"], latest["vout4"], latest["bat"], latest["volt"])})
        for pe in self.power_events[-6:]:
            ev.append({"ts": pe[0], "line": pe[2], "text": pe[3][:180]})
        notes = [
            "Volt 字段为 g_MC20CmdMap[MC20_INF_18650_VOLT]，源码由 mV 读数 /10 得到，单位 0.01V（409 ≈ 4.09V）；本报告的 V 值 = 原始值/100。",
            "Bat 为 SOC 百分比（g_MC20CmdMap[MC20_INF_18650_SOC]），由 calc_batSoc_byVol 按电芯电压换算（V_FULL=4100mV, V_EMPTY=2750mV）；高 SOC 可能对应已充电状态，需结合充电/主电状态看。",
            "CHGing/CHGDone/OCB/AUTO 按原始 0/1 打印；样例无充电、主电存在时均属正常运行态；PWR 来自 B_POWER_STA。",
        ]
        if latest["pwr"] == 1:
            detail = f"主电存在(PWR=1)；Bat {min(bat_vals)}–{max(bat_vals)}%，Volt {min(volt_vals)/100:.2f}–{max(volt_vals)/100:.2f} V；ACC={latest['acc']}，CHGing={latest['chging']}，CHGDone={latest['chgdone']}，OCB={latest['ocb']}，4VOUT={latest['vout4']}。"
            return _module("ok", "主电存在，电源/SOC 读数正常范围", detail, ev[:5], {
                "latest": latest, "bat_min": min(bat_vals), "bat_max": max(bat_vals),
                "volt_raw_min": min(volt_vals), "volt_raw_max": max(volt_vals),
                "volt_min_v": min(volt_vals) / 100.0, "volt_max_v": max(volt_vals) / 100.0,
                "samples": len(signals),
            }, notes, {"pwr": latest["pwr"], "acc": latest["acc"], "charging": latest["chging"], "charge_done": latest["chgdone"]})
        # PWR=0 需要结合模式
        detail = f"主电不存在(PWR=0)；可能处于电池供电/休眠/停放流程，需结合 ECU 模式与硬件状态确认。Bat {min(bat_vals)}–{max(bat_vals)}%，Volt {min(volt_vals)/100:.2f}–{max(volt_vals)/100:.2f} V。"
        return _module("warn", "未检测到主电(PWR=0)", detail, ev[:5], {
            "latest": latest, "bat_min": min(bat_vals), "bat_max": max(bat_vals),
            "volt_min_v": min(volt_vals) / 100.0, "volt_max_v": max(volt_vals) / 100.0, "samples": len(signals),
        }, notes, {"pwr": latest["pwr"]})

    # ---- MQTT -------------------------------------------------------------

    def _mqtt_list(self, typ: str) -> List[Dict[str, Any]]:
        return [x for x in self.mqtt_events if x["type"] == typ]

    def _mod_mqtt(self) -> Dict[str, Any]:
        # task mqtt states
        mqtt_timeline: List[Dict[str, Any]] = []
        last = None
        mqtt_state_counts = collections.Counter()
        mqtt_state_ev: Optional[Dict[str, Any]] = None
        for b in self.blocks:
            task = b.get("task")
            if not task:
                continue
            st = task.get("mqtt")
            mqtt_state_counts[st] += 1
            if st != last:
                mqtt_timeline.append({"ts": b["ts"], "line": b["line"], "state": st, "name": MQTT_STATE_NAMES.get(st, str(st)), "ev": b.get("task_ev") or b.get("ecu_mode_ev")})
                last = st
            mqtt_state_ev = b.get("task_ev") or b.get("ecu_mode_ev")
        latest_task_state = self.blocks[-1]["task"]["mqtt"] if (self.blocks and self.blocks[-1].get("task")) else None
        reg_success = self._mqtt_list("register_success")
        reg_fail = self._mqtt_list("register_fail_retry")
        connect_success = self._mqtt_list("connect_success")
        connect_failed = self._mqtt_list("connect_failed")
        connack = self._mqtt_list("connack")
        connack_bad = [x for x in connack if x.get("ret") != 0]
        connack_codes = collections.Counter(x.get("ret") for x in connack)
        tcp_ok = self._mqtt_list("tcp_connect_success")
        tcp_fail = self._mqtt_list("tcp_connect_fail")
        server_reg_fail = self._mqtt_list("server_register_failed")
        sub_fail = self._mqtt_list("subscribe_failed")
        server_conn_fail = self._mqtt_list("server_connect_failed")
        rets = self._mqtt_list("ret")
        ret_bad = [x for x in rets if x.get("ret") != 0]
        ret_values = collections.Counter(x.get("ret") for x in rets)
        nw_max = max([x.get("nw_error_count", 0) for x in rets], default=0)
        nw_nonzero = [x for x in rets if x.get("nw_error_count", 0) != 0]
        pub_ok = self._mqtt_list("publish_ok")
        pub_err = self._mqtt_list("publish_error")
        pub_failed = self._mqtt_list("pub_data_failed")
        ntp_cb = self._mqtt_list("ntp_callback")
        ntp_ok = [x for x in ntp_cb if x.get("status") == 0]
        ntp_bad = [x for x in ntp_cb if x.get("status") != 0]
        dns_fail = self._mqtt_list("dns_fail")
        reset_dc = self._mqtt_list("reset_data_call")
        hw_err = self._mqtt_list("conn_hw_error")
        pg_err = self._mqtt_list("conn_pg_error")
        net_fail = self._mqtt_list("network_register_fail")
        datacall_fail = self._mqtt_list("datacall_fail")
        other_attention = self._mqtt_list("other_attention")
        ip_items = self._mqtt_list("ip")
        profile_items = self.mqtt_profile_statuses

        # 重试间隔：连续 RC 非0/connect_failed 的时间差
        fail_times = sorted({round(x.get("t") or 0, 3) for x in (connack_bad + connect_failed) if x.get("t")})
        fail_gaps = [round(b - a, 3) for a, b in zip(fail_times, fail_times[1:]) if b - a > 0]
        significant_ips = []
        for x in ip_items:
            if x.get("ip") not in significant_ips:
                significant_ips.append(x.get("ip"))

        metrics: Dict[str, Any] = {
            "latest_mqtt_state": latest_task_state,
            "mqtt_state_counts": dict(mqtt_state_counts),
            "mqtt_state_timeline": mqtt_timeline,
            "register_success": len(reg_success),
            "register_fail_retry": len(reg_fail),
            "connect_success": len(connect_success),
            "connect_failed": len(connect_failed),
            "connack_return_codes": {str(k): v for k, v in connack_codes.items()},
            "connack_nonzero": len(connack_bad),
            "tcp_connect_success": len(tcp_ok),
            "tcp_connect_fail": len(tcp_fail),
            "server_register_failed": len(server_reg_fail),
            "server_subscribe_failed": len(sub_fail),
            "server_connect_failed": len(server_conn_fail),
            "ret_values": {str(k): v for k, v in ret_values.items()},
            "ret_nonzero": len(ret_bad),
            "nw_error_count_max": nw_max,
            "nw_error_nonzero_prints": len(nw_nonzero),
            "connect_manage_prints": len(self._mqtt_list("connect_manage")),
            "publish_success": len(pub_ok),
            "publish_error": len(pub_err),
            "pub_data_failed": len(pub_failed),
            "ntp_callback_zero": len(ntp_ok),
            "ntp_callback_nonzero": len(ntp_bad),
            "ntp_callback_values": {str(k): v for k, v in collections.Counter(x.get("status") for x in ntp_cb).items()},
            "dns_fail": len(dns_fail),
            "network_register_fail": len(net_fail),
            "datacall_fail": len(datacall_fail),
            "reset_data_call": len(reset_dc),
            "conn_hw_error": len(hw_err),
            "conn_pg_error": len(pg_err),
            "other_attention": len(other_attention),
            "fail_event_interval_seconds": fail_gaps[:10],
            "profile_status_transitions": [(x["ts"], x.get("profile"), x.get("status")) for x in profile_items[:20]],
            "ips": significant_ips[:12],
        }
        ev: List[Dict[str, Any]] = []
        if mqtt_state_ev:
            ev.append(mqtt_state_ev)
        def add_ev(items: List[Dict[str, Any]], n: int = 2) -> None:
            for it in items[-n:]:
                if len(ev) < 12:
                    ev.append(it["ev"])
        add_ev(connack_bad, 2)
        add_ev(connect_failed, 2)
        add_ev(server_reg_fail, 1)
        add_ev(connect_success, 1)
        add_ev(reg_success, 1)
        add_ev(reg_fail, 1)
        add_ev(pub_err, 1)
        add_ev(ntp_cb, 1)
        notes: List[str] = [
            "mqtt 状态来自 Monitor Task monitor 的 mqtt 字段（mqtt_state_e）；TCP `mqtt server connect successfully` 不等于 MQTT 会话已连接（还需 CONNACK/登录/订阅成功）。",
            "Return code 4 是 MQTT CONNACK 返回码 4，通常对应认证/鉴权类失败（用户名/密码/客户端认证配置），不要直接判为硬件故障。",
        ]
        if latest_task_state == 3:
            detail = f"MQTT 已连接 CONNECTED(3)；connect 成功打印 {len(connect_success)} 次，publish 成功 {len(pub_ok)} 次。"
            if pub_err or pub_failed:
                notes.append(f"存在发布错误打印: publish_error {len(pub_err)} 次，MQTT_PUB_DATA failed {len(pub_failed)} 次。")
                return _module("warn", "MQTT 已连接，但存在发布错误", detail, ev[:8], metrics, notes, {"mqtt_state": latest_task_state})
            if reg_fail or connect_failed or connack_bad or ret_bad:
                notes.append("历史上出现过失败/重试打印，当前最终状态为 CONNECTED。")
            return _module("ok", "MQTT 已连接 CONNECTED(3)", detail, ev[:8], metrics, notes, {"mqtt_state": latest_task_state})
        # 非 3
        failed = bool(connack_bad or connect_failed or server_reg_fail or server_conn_fail or sub_fail or tcp_fail or datacall_fail or net_fail or hw_err or pg_err)
        if latest_task_state in (1, 2) and failed:
            parts = [f"mqtt={latest_task_state}({MQTT_STATE_NAMES.get(latest_task_state)})"]
            if connack_bad:
                codes = collections.Counter(x.get("ret") for x in connack_bad)
                parts.append(f"CONNACK 非0 {len(connack_bad)} 次(返回码 " + ", ".join(f"{k}×{v}" for k, v in sorted(codes.items())) + ")")
            if connect_failed:
                parts.append(f"CONNECT failed {len(connect_failed)} 次")
            if server_reg_fail:
                parts.append(f"mqtt_server_register failed {len(server_reg_fail)} 次")
            if ret_bad:
                parts.append(f"MQTT ret 非0 {len(ret_bad)} 次")
            if reg_success:
                parts.append(f"注网注册成功打印 {len(reg_success)} 次（仅到 REGISTER 状态）")
            detail = "；".join(parts) + "。未到达 CONNECTED(3)。"
            if ntp_ok:
                detail += f" NTP 同步回调成功 {len(ntp_ok)} 次（辅助，不弥补 MQTT 会话失败）。"
            if fail_gaps:
                notes.append(f"失败/重试事件相邻时间差: {fail_gaps[:8]} 秒（源码通常 20s 重试，可在日志中核对冷却/切 CFUN/重注册）。")
            notes.append("源码: 单次注网后连续连接失败 3 次会重新注网(cfun/反注册)；累计失败 10 次可能触发 MONITOR_RESET（OTA/IAP/FCT 除外）；注网失败计数达到阈值也会复位。日志中有相应打印才可确认已触发。")
            return _module("fail", "MQTT 连接失败并重试（未连接）", detail, ev[:10], metrics, notes, {"mqtt_state": latest_task_state, "connect_failed": True})
        if latest_task_state == 1:
            return _module("transient", "MQTT 已注网 REGISTER(1)，连接结果未定", "当前 mqtt=1；未观察到 CONNECTED 或明确 CONNECT 失败打印，可能在等待/连接中或抓包截断/DEBUG 关闭。", ev[:8], metrics, notes, {"mqtt_state": latest_task_state})
        if latest_task_state == 2:
            return _module("transient", "MQTT 连接中 CONNECT(2)", "当前 mqtt=2，处于连接中。", ev[:8], metrics, notes, {"mqtt_state": latest_task_state})
        if latest_task_state == 0:
            if net_fail or datacall_fail or reg_fail or hw_err:
                return _module("fail", "MQTT_CLOSED(0)，网络注册/数据呼叫失败", f"mqtt=0；网络注册失败 {len(net_fail)}，datacall 失败 {len(datacall_fail)}，register 失败重试 {len(reg_fail)} 次。", ev[:8], metrics, notes, {"mqtt_state": latest_task_state})
            if len(mqtt_state_counts) and not reg_success and not connect_success:
                return _module("warn", "MQTT_CLOSED(0)，未观察到注网/连接成功", f"全程 mqtt=0（或最终为0），注册成功 0 次；可能网络未注网/任务未启动/DEBUG 未开启。", ev[:8], metrics, notes, {"mqtt_state": latest_task_state})
            return _module("transient", "MQTT_CLOSED(0)（短暂关闭/未注册）", "当前 mqtt=0；可能处于重注册/切换 CFUN 的过渡态。", ev[:8], metrics, notes, {"mqtt_state": latest_task_state})
        # latest_task_state None
        if failed:
            return _module("fail", "观察到 MQTT 失败打印（未取到 mqtt 状态字段）", f"CONNACK 非0 {len(connack_bad)} 次，connect_failed {len(connect_failed)} 次；日志缺少 Task monitor mqtt 字段。", ev[:8], metrics, notes, {"mqtt_state": None})
        if connect_success or reg_success:
            return _module("transient", "观察到 MQTT 成功事件但缺少 Monitor mqtt 状态", f"connect 成功打印 {len(connect_success)} 次，注册成功打印 {len(reg_success)} 次；无法确认最终状态，抓包可能不含 Monitor 块。", ev[:8], metrics, notes, {"mqtt_state": None})
        return _module("unknown", "未观察到 MQTT 打印", "日志中没有 MQTT_DEBUG 或 Monitor Task monitor mqtt 字段；可能为片段日志/任务未启动/DEBUG 关闭。", ev[:5], metrics, notes, {"mqtt_state": None})

    # ---- GNSS / LOC -------------------------------------------------------

    def _mod_gnss(self) -> Dict[str, Any]:
        timeline: List[Dict[str, Any]] = []
        last = None
        gnss_counts = collections.Counter()
        for b in self.blocks:
            task = b.get("task")
            if not task:
                continue
            st = task.get("gnss")
            gnss_counts[st] += 1
            if st != last:
                timeline.append({"ts": b["ts"], "line": b["line"], "state": st, "name": LOC_STATE_NAMES.get(st, str(st)), "ev": b.get("task_ev") or b.get("ecu_mode_ev")})
                last = st
        latest_state = self.blocks[-1]["task"]["gnss"] if (self.blocks and self.blocks[-1].get("task")) else None
        latest_bms2 = self.blocks[-1].get("bms2") if self.blocks else None
        latest_flag = latest_bms2.get("gnss_flag") if latest_bms2 else None
        flag_counts = collections.Counter()
        flag_timeline: List[Dict[str, Any]] = []
        lastf = None
        for b in self.blocks:
            bm = b.get("bms2")
            if bm:
                flag_counts[bm.get("gnss_flag")] += 1
                if bm.get("gnss_flag") != lastf:
                    flag_timeline.append({"ts": b["ts"], "flag": bm.get("gnss_flag"), "line": b["line"]})
                    lastf = bm.get("gnss_flag")
        open_success = [x for x in self.loc_events if x["type"] == "open_success"]
        open_failed = [x for x in self.loc_events if x["type"] == "open_failed"]
        close_failed = [x for x in self.loc_events if x["type"] in ("close_failed", "scan_close_failed", "fix_close_failed")]
        nmea_timeout = [x for x in self.loc_events if "nmea" in x["type"].lower() or "timeout" in x.get("text", "").lower()]
        gnss_fail_events: List[Dict[str, Any]] = []
        # 直接输出/调试行中的明确 GNSS 失败事件（裸 ik_printf 或 LOC 前缀）
        for x in self.loc_events:
            if x.get("type") in ("open_failed", "close_failed", "scan_close_failed", "fix_close_failed", "nmea_output_timeout", "gnss_open_failed", "nmea_parser_init_failed"):
                gnss_fail_events.append(x)
        latest_fix = self.gnss_fix_lines[-1] if self.gnss_fix_lines else None
        latest_fix_ev = latest_fix["ev"] if latest_fix else None
        st_latest = self.gnss_st_latest
        csq_latest = self.gnss_csq_latest
        ev: List[Dict[str, Any]] = []
        if timeline:
            ev.append(timeline[-1]["ev"] or {"ts": timeline[-1]["ts"], "line": timeline[-1]["line"], "text": f"gnss={timeline[-1]['state']}"})
        if latest_fix:
            ev.append(latest_fix["ev"])
        if open_success:
            ev.append(open_success[-1]["ev"])
        if self.gnss_fwver_ev:
            ev.append(_ev(self.gnss_fwver_ev))
        if st_latest:
            ev.append(st_latest["ev"])
        if csq_latest:
            ev.append(csq_latest["ev"])
        ev = ev[:10]
        metrics: Dict[str, Any] = {
            "latest_gnss_state": latest_state,
            "gnss_state_counts": dict(gnss_counts),
            "gnss_state_timeline": timeline,
            "gnss_flag_latest": latest_flag,
            "gnss_flag_counts": dict(flag_counts),
            "gnss_flag_timeline": flag_timeline,
            "open_success": len(open_success),
            "open_failed": len(open_failed),
            "close_failed": len(close_failed),
            "gnss_fail_or_timeout_events": len(gnss_fail_events),
            "fix_detail_lines": len(self.gnss_fix_lines),
            "fix_latest": {k: latest_fix[k] for k in ("ts", "line", "fix", "sig", "lat", "lon", "alt", "sate_use", "gp_view", "gb_view", "hdop")} if latest_fix else None,
            "ignore_gnss_lines": self.gnss_ignore_count,
            "gnss_raw_fragments": self.gnss_raw_fragments,
            "gnss_fw_version": self.gnss_fwver,
            "gnss_uart_open_rets": {str(k): v for k, v in self.gnss_uart_ret.items()},
            "gnss_uart_open_events": len(self.gnss_uart_events),
            "gnss_flag_print_values": {k: v for k, v in collections.Counter(x.get("flag") for x in self.gnss_flag_events).items()},
            "gnss_st_latest": {"ts": st_latest["ts"], "time": st_latest["time"], "stamp": st_latest["stamp"]} if st_latest else None,
            "gnss_csq_latest": {k: csq_latest[k] for k in ("ts", "csq", "sig", "gp_view", "gb_view")} if csq_latest else None,
            "cell_changed_events": len(self.gnss_cell_events),
            "bracket_events": [(x["ts"], x["tag"], x["msg"][:80]) for x in self.gnss_bracket_events[:10]],
        }
        notes: List[str] = [
            "gnss 字段是 loc_state_e: 0 CLOSED / 1 GNSS_SCAN(搜星) / 2 GNSS_FIX(已定位)；GNSS_FLAG 只是 gnss_open_flag，不等于定位成功。",
            "必须看到 gnss=2 或 `LOC LOC_GNSS_FIX` 明细（Fix/lat/lon/HDOP/卫星数）才能判定位成功。`Ignore GNSS` 只是被忽略/转发的原始 NMEA 调试输出，不是错误。",
            "gnss_uart_open ret:-2 在样例中常与 ret:0 并存，具体语义未确认，不单独判失败；GNSS_DEBUG 默认可能未使能（运行时可命令行打开）。",
        ]
        if self.fopen_fails:
            agps_cfg = [x for x in self.fopen_fails if "cfg" in x["path"].lower()]
        else:
            agps_cfg = []
        last_fail_t = None
        last_fail_ev = None
        for x in gnss_fail_events:
            if last_fail_ev is None or (x.get("line") or 0) > (last_fail_ev.get("line") or 0):
                last_fail_ev = x
        last_fix_line = latest_fix["line"] if latest_fix else -1
        last_fail_line = last_fail_ev["line"] if last_fail_ev else -1
        # 明确失败且之后没有成功定位修复
        if last_fail_ev and last_fail_line > last_fix_line:
            return _module("fail", "GNSS 明确异常/超时事件", f"{last_fail_ev['type']}（行 {last_fail_line}）; open_failed={len(open_failed)}, close_failed={len(close_failed)}; 之后未见定位成功明细。", ev[:8] + [last_fail_ev["ev"]], metrics, notes, {"gnss_state": latest_state, "fix": False})
        if latest_state == 2:
            if latest_fix:
                detail = (
                    f"定位成功 GNSS_FIX(2)，Fix:{latest_fix['fix']} sig:{latest_fix['sig']} "
                    f"lat:{latest_fix['lat']:.7f} lon:{latest_fix['lon']:.7f} HDOP:{latest_fix['hdop']:.3f} "
                    f"Sate use:{latest_fix['sate_use']} View: gp{latest_fix['gp_view']} - gb{latest_fix['gb_view']}；"
                    f"共 {len(self.gnss_fix_lines)} 条 LOC_GNSS_FIX 明细。"
                )
                notes.append("Fix 为 NMEA fix quality；Sate use/HDOP 等按原始打印展示，不修正固件数值（样例 Sate use=32 可疑但按原值报告）。")
                return _module("ok", "GNSS 已定位 GNSS_FIX(2)", detail, ev[:8], metrics, notes, {"gnss_state": 2, "fix": True})
            return _module("warn", "gnss=2 但缺少 LOC_GNSS_FIX 定位明细", "Monitor 报 gnss=2，但日志窗口内未观察到 `LOC LOC_GNSS_FIX` 明细，可能片段抓包/打印缺失，需补充日志确认经纬度/Fix 质量。", ev[:8], metrics, notes, {"gnss_state": 2, "fix": False})
        if latest_state == 1:
            detail = f"GNSS 已打开并搜星扫描中 GNSS_SCAN(1)，尚未定位(FIX)。open_success={len(open_success)}，Ignore GNSS 原始输出 {self.gnss_ignore_count} 条"
            if self.gnss_fwver:
                detail += f"，GNSS 模块 FWVer {self.gnss_fwver}"
            detail += "；GNSS_FLAG=" + str(latest_flag) + "。"
            if self.gnss_uart_ret:
                detail += " gnss_uart_open ret 分布 " + str(dict(self.gnss_uart_ret)) + "。"
            return _module("transient", "GNSS 搜星中 GNSS_SCAN(1)，未定位", detail, ev[:9], metrics, notes, {"gnss_state": 1, "fix": False})
        if latest_state == 0:
            if open_success:
                return _module("transient", "GNSS 当前关闭(CLOSED=0)，日志中曾打开", f"当前 gnss=0/GNSS_FLAG={latest_flag}；open_success={len(open_success)}，Ignore GNSS {self.gnss_ignore_count} 条，无定位成功。可能轮询关闭/省电/关闭测试步骤。", ev[:8], metrics, notes, {"gnss_state": 0, "fix": False})
            if latest_fix:
                return _module("transient", "GNSS 当前关闭(CLOSED=0)，历史曾定位", f"当前 gnss=0；历史 LOC_GNSS_FIX {len(self.gnss_fix_lines)} 条，可能测试关闭/省电。", ev[:8], metrics, notes, {"gnss_state": 0, "fix": False})
            return _module("idle", "GNSS 关闭(CLOSED=0)/未启动", "gnss=0 且未见打开成功/定位明细；可能未配置/未打开。GNSS_FLAG=" + str(latest_flag) + "。", ev[:6], metrics, notes, {"gnss_state": 0, "fix": False})
        if self.gnss_fix_lines:
            return _module("transient", "观察到定位明细但缺少 Monitor gnss 字段", f"LOC_GNSS_FIX {len(self.gnss_fix_lines)} 条；日志可能为片段，无法确认最终 loc_state。", ev[:8], metrics, notes, {"gnss_state": None, "fix": True})
        if self.gnss_ignore_count:
            return _module("unknown", "有 Ignore GNSS 原始输出但缺少状态字段", f"Ignore GNSS {self.gnss_ignore_count} 条，GNSS_FLAG 未取到；无法判断 SCAN/FIX，需完整 Monitor 或 GNSS 状态日志。", ev[:6], metrics, notes, {"gnss_state": None, "fix": False})
        return _module("unknown", "未观察到 GNSS/LOC 打印", "日志中没有 LOC/GNSS 状态或原始 NMEA；可能为片段、未启用/DEBUG 关闭。", ev[:5], metrics, notes, {"gnss_state": None, "fix": False})

    # ---- BT / BLE ---------------------------------------------------------

    def _mod_bt(self) -> Dict[str, Any]:
        # BT task status = Task monitor BLE field
        timeline: List[Dict[str, Any]] = []
        last = None
        bt_counts = collections.Counter()
        for b in self.blocks:
            task = b.get("task")
            if not task:
                continue
            st = task.get("ble")
            bt_counts[st] += 1
            if st != last:
                timeline.append({"ts": b["ts"], "line": b["line"], "state": st, "name": BT_STATE_NAMES.get(st, str(st)), "ev": b.get("task_ev") or b.get("ecu_mode_ev")})
                last = st
        latest_state = self.blocks[-1]["task"]["ble"] if (self.blocks and self.blocks[-1].get("task")) else None
        latest_bt = self.bt_auth[-1] if self.bt_auth else None
        auth_counts = collections.Counter(x["auth_allow"] for x in self.bt_auth)
        conn_counts = collections.Counter(x["conn_status"] for x in self.bt_auth)
        crypt_counts = collections.Counter(x["crypto_status"] for x in self.bt_auth)
        unlock_counts = collections.Counter(x["unlock_enable"] for x in self.bt_auth)
        vers = collections.Counter(x["ver"] for x in self.bt_auth)
        latest_conn_bits = decode_bits(latest_bt["conn_status"], BT_CONN_BITS) if latest_bt else []
        connected_bits = (latest_bt["conn_status"] & BT_CONNECTED_BITS) if latest_bt else 0
        connecting_bits = (latest_bt["conn_status"] & BT_CONNECTING_BITS) if latest_bt else 0
        connected = bool(connected_bits)
        ev: List[Dict[str, Any]] = []
        if timeline:
            ev.append(timeline[-1]["ev"] or {"ts": timeline[-1]["ts"], "line": timeline[-1]["line"], "text": f"BLE:{timeline[-1]['state']}"})
        if latest_bt:
            ev.append(latest_bt["ev"])
        for item in self.bt_events[-4:]:
            if len(ev) < 9:
                ev.append(item["ev"])
        for item in self.bt_reboots[-2:]:
            if len(ev) < 10:
                ev.append(item["ev"])
        metrics: Dict[str, Any] = {
            "bt_task_state_latest": latest_state,
            "bt_task_state_counts": dict(bt_counts),
            "bt_task_timeline": timeline,
            "bt_auth_count": len(self.bt_auth),
            "auth_allow_counts": dict(auth_counts),
            "conn_status_counts": {f"0x{k:02x}": v for k, v in conn_counts.items()},
            "crypt_status_counts": dict(crypt_counts),
            "unlock_enable_counts": dict(unlock_counts),
            "bt_auth_versions": dict(vers),
            "latest_bt_auth": {k: latest_bt[k] for k in ("ts", "line", "auth_allow", "conn_status", "crypto_status", "unlock_enable", "br_rt", "br_ref", "le_rt", "le_ref", "user_index", "ver")} if latest_bt else None,
            "latest_conn_bits": latest_conn_bits,
            "bt_reboot_count": len(self.bt_reboots),
            "bt_reboot_reasons": dict(collections.Counter(x["reason"] for x in self.bt_reboots)),
            "bt_events": [(x["ts"], x["line"], x.get("text", "")[:120]) for x in self.bt_events[:20]],
            "bt_errors": len(self.bt_errors),
            "ble_prefix_events": len(self.ble_events),
        }
        if vers:
            notes = [
                f"BT auth 打印 ver:{next(iter(vers))}（当前仓库 FW_VERSION=0x{CURRENT_FW_VERSION:04x}，版本差异不是故障；新固件日志可能无 BT auth 打印）。",
                "Monitor 的 BLE 字段是 get_bttask_status() 蓝牙任务状态，不是连接状态；conn st 才是连接位掩码。",
                "conn st 0x10=LE 广播/发现流程中，不是已连接；auth[n]=bts_unlock_allow() 布尔值，不是配对/认证阶段；auth[0] 可能仅因未连接/unlock_enable=0/RSSI 条件不满足。",
                "crypto_status: 0 NULL,1 PRE_INF,2 SET_PASSWORD,3 AUTH,4 DATA；unlock_enable=0 表示解锁功能未使能；RSSI 为 0 表示无读数/无参考，不是负数 RSSI。",
            ]
        else:
            notes = [
                "Monitor 的 BLE 字段是 get_bttask_status() 蓝牙任务状态，不是连接状态；本日志未出现 `BT auth` 行，无法从该行读取 conn st/unlock/RSSI（可能 BT_DEBUG 配置/版本差异）。",
                "BT_DEBUG 在 odm_log_control_init 中默认开启，但新日志未打印 BT auth 可能任务/配置/固件不同；不要仅凭其缺失判故障。",
            ]
        if latest_state == 2:
            if latest_bt:
                bits_txt = ", ".join(latest_conn_bits) if latest_conn_bits else "无连接位"
                crypt_txt = CRYPTO_NAMES.get(latest_bt["crypto_status"], str(latest_bt["crypto_status"]))
                detail = (
                    f"蓝牙任务已开启 BT_STATE_OPENED(2)；conn st=0x{latest_bt['conn_status']:02x} [{bits_txt}]；"
                    f"crypt st={latest_bt['crypto_status']}({crypt_txt})；unlock_en={latest_bt['unlock_enable']}；"
                    f"auth[{latest_bt['auth_allow']}]（解锁允许条件）；user_index={latest_bt['user_index']}；"
                    f"br rssi rt/ref={latest_bt['br_rt']}/{latest_bt['br_ref']}，le rssi rt/ref={latest_bt['le_rt']}/{latest_bt['le_ref']}。"
                )
                if connected:
                    level = "ok"
                    status = "蓝牙任务开启，存在连接位"
                    if latest_bt["auth_allow"] == 1:
                        status = "蓝牙任务开启，存在连接且解锁条件允许"
                    else:
                        notes.append("存在连接位但 auth=0（bts_unlock_allow 为假）：请核对 unlock_enable、RSSI 读数/参考与 crypt 状态；不等同认证失败。")
                    if self.bt_errors or self.bt_reboots:
                        level = "warn"
                        notes.append(f"存在蓝牙错误/复位事件: bt_errors={len(self.bt_errors)}, bt_reboot={len(self.bt_reboots)}; 需关注。")
                else:
                    if connecting_bits:
                        level = "transient"
                        status = "蓝牙任务开启，连接流程中/广播发现中（未连接）"
                    else:
                        level = "ok"
                        status = "蓝牙任务开启，当前未连接（广播/空闲）"
                    if latest_bt["conn_status"] & 0x10:
                        notes.append("conn st 包含 0x10(STATE_LE_AVD_GOING)：LE 广播/发现流程中，不是已连接；auth[0]/unlock_en=0 与此一致。")
                    notes.append("若测试期望 BLE 已连接，请以 conn st 的 0x01(LE)/0x08(BR ACL)/0x40(BR HID) 位或平台连接事件为准；仅 BLE:2 不能证明连接。")
                if self.bt_reboots:
                    level = "warn" if level == "ok" else level
                    notes.append(f"检测到 BT bt_reboot 事件 {len(self.bt_reboots)} 次，reason={'/'.join(sorted(set(x['reason'] for x in self.bt_reboots)))}；具体原因需按固件版本确认，不直接等同 ECU 整机重启。")
                if self.bt_errors:
                    level = "warn"
                return _module(level, status, detail, ev[:9], metrics, notes, {
                    "bt_task_state": 2, "bt_connected": connected, "bt_unlock_allowed": bool(latest_bt["auth_allow"] == 1),
                    "conn_status": latest_bt["conn_status"],
                })
            # BLE task opened but no auth
            return _module("ok", "蓝牙任务已开启 BT_STATE_OPENED(2)", "BLE:2；无 BT auth 明细，无法判断连接/解锁状态（连接请结合 conn st 事件/平台日志）。", ev[:8], metrics, notes, {"bt_task_state": 2, "bt_connected": None})
        if latest_state == 0:
            close_cfg = [x for x in self.bt_events if "bt_close" in x.get("text", "") or "Save bt flag: 1" in x.get("text", "") or "BT close" in x.get("text", "")]
            if close_cfg:
                return _module("idle", "蓝牙任务关闭 BT_STATE_CLOSED(0)，配置关闭线索", "发现 BT close/Save bt flag 线索，蓝牙可能被配置关闭（bt_close_flag=1）。", ev[:8], metrics, notes, {"bt_task_state": 0, "bt_connected": False})
            notes.append("BLE:0 只表示蓝牙任务未开启/关闭；可能由 ecu_config 关闭、任务未启动或抓包窗口不包含开启过程，不应直接判蓝牙硬件故障。若测试要求蓝牙开启，请关注。")
            if self.bt_errors or self.bt_reboots:
                notes.append(f"同时存在蓝牙错误/复位事件: bt_errors={len(self.bt_errors)}, bt_reboot={len(self.bt_reboots)}。")
            return _module("warn", "蓝牙任务未开启 BT_STATE_CLOSED(0)，需关注", "Task monitor BLE=0 全程/最终；未见连接/解锁过程；非直接硬件故障，需结合蓝牙配置/测试期望确认。", ev[:8], metrics, notes, {"bt_task_state": 0, "bt_connected": False})
        if latest_state in (1, 3, 4, 5):
            level = "transient" if latest_state in (1, 4, 5) else "info"
            return _module(level, f"蓝牙任务状态：{BT_STATE_NAMES.get(latest_state, latest_state)}", "蓝牙任务处于过渡/休眠状态。", ev[:8], metrics, notes, {"bt_task_state": latest_state, "bt_connected": False})
        # no state field
        if latest_bt:
            if connected:
                return _module("ok", "观察到 BT auth 连接位（无 Monitor BLE 字段）", f"conn st=0x{latest_bt['conn_status']:02x} [{', '.join(latest_conn_bits)}]；auth={latest_bt['auth_allow']}。", ev[:8], metrics, notes, {"bt_task_state": None, "bt_connected": True})
            return _module("transient", "观察到 BT auth（无 Monitor BLE 字段），未连接/广播中", f"conn st=0x{latest_bt['conn_status']:02x} [{', '.join(latest_conn_bits) or '无连接位'}]；auth={latest_bt['auth_allow']}。", ev[:8], metrics, notes, {"bt_task_state": None, "bt_connected": False})
        if self.bt_events:
            return _module("unknown", "观察到蓝牙事件但缺少任务/连接状态", f"蓝牙事件 {len(self.bt_events)} 条；无 Monitor BLE 字段或 BT auth。", ev[:8], metrics, notes, {"bt_task_state": None, "bt_connected": None})
        return _module("unknown", "未观察到蓝牙/BLE 打印", "日志中没有 Task monitor BLE 字段、BT auth 或蓝牙事件。", [], metrics, notes, {"bt_task_state": None, "bt_connected": None})

    # ---- UART -------------------------------------------------------------

    def _mod_uart(self) -> Dict[str, Any]:
        timeline: List[Dict[str, Any]] = []
        last = None
        counts = collections.Counter()
        for b in self.blocks:
            task = b.get("task")
            if not task:
                continue
            st = task.get("uart")
            counts[st] += 1
            if st != last:
                timeline.append({"ts": b["ts"], "line": b["line"], "state": st, "name": UART_NAMES.get(st, str(st)), "ev": b.get("task_ev") or b.get("ecu_mode_ev")})
                last = st
        latest_state = self.blocks[-1]["task"]["uart"] if (self.blocks and self.blocks[-1].get("task")) else None
        ev: List[Dict[str, Any]] = []
        if timeline:
            ev.append(timeline[-1]["ev"] or {"ts": timeline[-1]["ts"], "line": timeline[-1]["line"], "text": f"uartComm:{timeline[-1]['state']}"})
        for x in self.uart_failures[-3:]:
            ev.append(x["ev"])
        if self.aa55_rx_latest:
            ev.append(_ev(self.aa55_rx_latest))
        metrics = {
            "latest_uartComm": latest_state,
            "uartComm_counts": dict(counts),
            "uartComm_timeline": timeline,
            "comm_events": len(self.uart_events),
            "comm_failures": len(self.uart_failures),
            "aa55_receive_count": self.aa55_rx_count,
            "aa55_cmd_counts": dict(self.aa55_cmd_counts),
            "aa55_checksum_ok_prints": sum(1 for x in self.uart_events if "checksum OK" in x["text"]),
            "uart_failure_samples": [x["text"][:150] for x in self.uart_failures[:3]],
        }
        notes = [
            "uartComm 字段是 UART 通信任务状态（0 CLOSED / 1 OPEN），不是某个外设应答结果；`uartComm:1` 只说明通信任务已开启。",
            "COMM_DEBUG 在 odm_log_control_init 中默认未开启（NINEBOT_COMM_LOG 未置1，需通过 CDC 命令 COMM_DEBUG_ENABLE 打开）；没有 COMM 行不能推断无串口活动。",
            "_5AA5 Receive 只证明收到帧，需结合 cmd/业务字段/应答判断外设是否成功；COMM 5AA5 checksum OK 同理是链路线索。",
        ]
        if self.uart_failures:
            return _module("fail", "UART/COMM 明确失败打印", f"COMM 失败/错误打印 {len(self.uart_failures)} 条: " + "; ".join(x["text"][:120] for x in self.uart_failures[:3]), ev[:8], metrics, notes, {"uart_state": latest_state})
        if latest_state == 1:
            detail = f"UART 通信任务已开启 uartComm=1；_5AA5 收到帧 {self.aa55_rx_count} 次；未见 COMM 级错误打印。"
            return _module("ok", "UART 通信任务开启（uartComm=1）", detail, ev[:8], metrics, notes, {"uart_state": 1})
        if latest_state == 0:
            return _module("warn", "UART 通信任务关闭（uartComm=0）", "Monitor 报 uartComm=0；串口通信任务未开启/关闭，若预期外设通信则异常/未启动。", ev[:8], metrics, notes, {"uart_state": 0})
        return _module("unknown", "未观察到 uartComm 状态", "日志缺少 Monitor Task monitor uartComm 字段；仅能报告 _5AA5/COMM 事件。", ev[:6], metrics, notes, {"uart_state": None})

    # ---- BMS / 整车状态 ----------------------------------------------------

    def _mod_bms(self) -> Dict[str, Any]:
        blocks_bms = [b for b in self.blocks if b.get("bms2")]
        latest_block = blocks_bms[-1] if blocks_bms else None
        latest_bms2 = latest_block["bms2"] if latest_block else None
        latest_mqtt_upd = (self.blocks[-1].get("mqtt_upd") if self.blocks else None)
        latest_dvr = self.dvr_lines[-1] if self.dvr_lines else None
        bms20_vals = collections.Counter(b["bms2"]["bms20"] for b in blocks_bms)
        ecu_bool_vals = collections.Counter(b["bms2"]["ecu_bool"] for b in blocks_bms)
        url_vals = collections.Counter(b["bms2"]["url"] for b in blocks_bms)
        nb_vals = collections.Counter(b["mqtt_upd"]["nb_inf_bool"] for b in self.blocks if b.get("mqtt_upd"))
        heap_vals = [b["bms2"]["heap"] for b in blocks_bms]
        cpu_vals = [b["bms2"]["cpu"] for b in blocks_bms]
        fs_vals = collections.Counter(b["bms2"]["fs"] for b in blocks_bms)
        gnss_flag_vals = collections.Counter(b["bms2"]["gnss_flag"] for b in blocks_bms)
        poll_vals = collections.Counter(b["bms2"]["poll"] for b in blocks_bms)
        ev: List[Dict[str, Any]] = []
        if latest_block:
            ev.append({"ts": latest_block["ts"], "line": latest_block["line"], "text": f"BMS2.0:{latest_bms2['bms20']} BOOL:{latest_bms2['ecu_bool_raw']} URL:{latest_bms2['url']} GNSS_FLAG:{latest_bms2['gnss_flag']} poll:{latest_bms2['poll']}"})
            if latest_block.get("task_ev"):
                ev[-1]["text"] = latest_block.get("raw_samples", [latest_block["ts"]])[0] if False else ev[-1]["text"]
        if latest_mqtt_upd:
            ev.append({"ts": self.blocks[-1]["ts"], "line": self.blocks[-1].get("line"), "text": f"NB_INF_BOOL 0x{latest_mqtt_upd['nb_inf_bool']:x} mqtt_upd:{latest_mqtt_upd['mqtt_upd']} CHG_online:{latest_mqtt_upd['chg_online']} TFT_upd:{latest_mqtt_upd['tft_upd']} online:{latest_mqtt_upd['online']} send:{latest_mqtt_upd['send']}"})
        for x in self.bms_plug_lost[-3:]:
            ev.append(x["ev"])
        for x in self.bms_events[-3:]:
            if x["ev"] not in ev:
                ev.append(x["ev"])
        if len(ev) < 6 and self.bms_ala_limit and self.bms_ala_limit[-1]["ev"] not in ev:
            ev.append(self.bms_ala_limit[-1]["ev"])
        metrics: Dict[str, Any] = {
            "blocks_with_bms": len(blocks_bms),
            "bms20_values": dict(bms20_vals),
            "latest_bms20": latest_bms2["bms20"] if latest_bms2 else None,
            "latest_ecu_bool_raw": latest_bms2["ecu_bool_raw"] if latest_bms2 else None,
            "latest_ecu_bool_bits": decode_bits(latest_bms2["ecu_bool"], ECU_BOOL_BITS) if latest_bms2 else [],
            "ecu_bool_values": {f"0x{k:04x}": v for k, v in ecu_bool_vals.items()},
            "latest_nb_inf_bool_raw": f"0x{latest_mqtt_upd['nb_inf_bool']:x}" if latest_mqtt_upd else None,
            "latest_nb_inf_bool_bits": decode_bits(latest_mqtt_upd["nb_inf_bool"], NB_INF_BOOL_BITS) if latest_mqtt_upd else [],
            "nb_inf_bool_values": {f"0x{k:x}": v for k, v in nb_vals.items()},
            "url_values": {str(k): v for k, v in url_vals.items()},
            "url_latest_name": URL_NAMES.get(latest_bms2["url"], str(latest_bms2["url"])) if latest_bms2 else None,
            "heap_min_max": [min(heap_vals), max(heap_vals)] if heap_vals else None,
            "cpu_min_max": [min(cpu_vals), max(cpu_vals)] if cpu_vals else None,
            "fs_values": dict(fs_vals),
            "gnss_flag_values": dict(gnss_flag_vals),
            "poll_values": dict(poll_vals),
            "latest_mqtt_upd": latest_mqtt_upd,
            "dvr_latest": latest_dvr,
            "bms_moni_way": dict(collections.Counter(x.get("value") for x in self.bms_events if x.get("type") == "bms_moni_way")),
            "bms_err_ala_values": self.bms_err_ala_values,
            "bms_report_way_count": self.bms_metrics.get("bms_report_way", 0),
            "bms_report_zero": self.bms_metrics.get("bms_report_zero", 0),
            "bms_plug_lost_events": [(x["ts"], x["bms"], x["event"]) for x in self.bms_plug_lost],
            "package_bms_info_prints": self.bms_metrics.get("package_bms_info", 0),
            "ala_bms_report_limit_prints": len(self.bms_ala_limit),
            "powerUp_commit_flag_prints": self.bms_metrics.get("powerUp_commit_flag", 0),
            "acc_off_poll_prints": self.bms_metrics.get("acc off poll", 0),
            "socread_steps": [{"ts": x[0], "line": x[2], "step": x[3]} for x in self.socread_steps],
            "socread_distinct_in_order": list(dict.fromkeys(x[3] for x in self.socread_steps)),
        }
        notes = [
            "BMS2.0 字段=0 表示当前为子部件/非 BMS2.0 上报方式（0 子系统，1 BMS2.0），不是故障。",
            "ECU_BOOL 是 g_MC20CmdMap[MC20_INF_ECU_BOOL] 位掩码；NB_INF_BOOL 是 g_NBCmdMap[NB_INF_BOOL] 位掩码，按位解释见报告。",
            "bms_moni_way/package_bms_info/powerUp_commit_flag/ala_bms_report_limit/SOCREAD step 属于轮询/上报辅助，不单独证明 BMS 通信成功；BMS 真实数据需结合 BMS 应答帧/协议日志。",
            "File fopen failed 是启动配置文件首次不存在时的读取失败（固件通常回退默认配置），不直接判文件系统/外设故障。",
        ]
        if latest_bms2:
            url_name = URL_NAMES.get(latest_bms2["url"], str(latest_bms2["url"]))
            ecu_bits = decode_bits(latest_bms2["ecu_bool"], ECU_BOOL_BITS)
            nb_bits = decode_bits(latest_mqtt_upd["nb_inf_bool"], NB_INF_BOOL_BITS) if latest_mqtt_upd else []
            detail_parts = [
                f"BMS2.0={latest_bms2['bms20']}（非 BMS2.0 模式/默认值，不是故障）",
                f"ECU_BOOL=0x{latest_bms2['ecu_bool']:04x} [{', '.join(ecu_bits) or '无位'}]",
                f"URL={latest_bms2['url']}({url_name})",
                f"NB_INF_BOOL=0x{latest_mqtt_upd['nb_inf_bool']:x} [{', '.join(nb_bits) or '无位'}]" if latest_mqtt_upd else "NB_INF_BOOL 无",
            ]
            if self.bms_err_ala_values:
                detail_parts.append(f"bms_err_ala_nums 打印值 {self.bms_err_ala_values[-3:]}")
            if self.bms_plug_lost:
                detail_parts.append("插拔事件 " + ", ".join(f"{x['bms']} {x['event']}@{x['ts']}" for x in self.bms_plug_lost[-3:]))
            if self.socread_steps:
                detail_parts.append("SOCREAD steps: " + "→".join(dict.fromkeys(x[3] for x in self.socread_steps)))
            detail = "；".join(detail_parts) + "。"
            if any(v > 0 for v in self.bms_err_ala_values):
                return _module("warn", "出现 BMS 告警数量/关注打印", detail, ev[:8], metrics, notes, {"bms_alarm": True})
            if self.bms_plug_lost:
                return _module("info", "存在 BMS 插拔事件，未见告警打印", detail, ev[:8], metrics, notes, {"bms_alarm": False})
            return _module("unknown", "BMS 未见明确告警打印（无法仅凭 CDC 确认通信正常）", detail, ev[:8], metrics, notes, {"bms_alarm": None})
        return _module("unknown", "未观察到 BMS/Monitor 字段", "日志缺少 Monitor BMS2.0/ECU_BOOL 字段。", ev[:6], metrics, notes, {"bms_alarm": None})

    # ---- 胎压 -------------------------------------------------------------

    def _tire_status_decode(self, status: int) -> Dict[str, Any]:
        front = (status >> 8) & 0xFF
        behind = status & 0xFF
        return {
            "raw": f"0x{status:04x}",
            "front": {"value": f"0x{front:02x}", "bits": decode_bits(front, TIRE_STATUS_BITS)},
            "behind": {"value": f"0x{behind:02x}", "bits": decode_bits(behind, TIRE_STATUS_BITS)},
        }

    def _mod_tire(self) -> Dict[str, Any]:
        snaps = self.tire_snapshots
        latest = snaps[-1] if snaps else None
        bt_vals = collections.Counter(x.get("bt") for x in snaps)
        mac_vals = collections.Counter(x.get("mac") for x in snaps)
        scan_vals = collections.Counter(x.get("scan") for x in snaps)
        status_vals = collections.Counter(x.get("status") for x in snaps if x.get("status") is not None)
        rt_vals = collections.Counter(x.get("rt_press") for x in snaps if x.get("rt_press") is not None)
        temp_vals = collections.Counter(x.get("temp") for x in snaps if x.get("temp") is not None)
        count_vals = collections.Counter(x.get("count") for x in snaps if x.get("count") is not None)
        ev: List[Dict[str, Any]] = []
        if latest:
            ev.extend(latest.get("evs", [])[:4])
        for x in self.tire_events[-3:]:
            ev.append(x["ev"])
        for x in self.tire_aux[-2:]:
            ev.append(x["ev"])
        ev = ev[:9]
        metrics: Dict[str, Any] = {
            "snapshots": len(snaps),
            "bt_values": dict(bt_vals),
            "mac_values": dict(mac_vals),
            "scan_values": dict(scan_vals),
            "status_values": {f"0x{k:04x}": v for k, v in status_vals.items()},
            "rt_press_values": {f"0x{k:04x}": v for k, v in rt_vals.items()},
            "temp_values": {f"0x{k:04x}": v for k, v in temp_vals.items()},
            "count_values": {f"0x{k:04x}": v for k, v in count_vals.items()},
            "latest_snapshot": {
                "ts": latest.get("ts"), "line": latest.get("line"), "bt": latest.get("bt"), "mac": latest.get("mac"), "scan": latest.get("scan"),
                "rt_press": latest.get("rt_press"), "temp": latest.get("temp"), "status": latest.get("status"),
                "status_decoded": self._tire_status_decode(latest["status"]) if latest.get("status") is not None else None,
                "high": latest.get("high"), "low": latest.get("low"), "count": latest.get("count"),
            } if latest else None,
            "scan_events": [(x["ts"], x["event"]) for x in self.tire_events[:10]],
            "tire_aux": [(x["ts"], x.get("text", "")) for x in self.tire_aux[:6]],
        }
        notes = [
            "胎压字段: bt 1=ECU_WITH_BT,2=TFT_WITH_BT；mac 0=BT_MAC_INVALID(未绑定/无效),1=有效；scan 0=OFF,1=ON。",
            "status 高字节=前轮、低字节=后轮；每位: 0x01 BONDED,0x02 胎压低,0x04 胎压高,0x08 高温,0x10 漏气,0x20 超时,0x40 电压低。",
            "mac=0/scan=0/status=0 且未配置时，不能判胎压传感器故障；RT press/temp 的原始值（示例 temp 0x2828）在未绑定时可能是默认/未初始化值，不应当真实温度。",
            "阈值 high/low 与 COUNT 的高低字节也按前/后轮拆分（以当前源码 tire_pressure.c/ecu_memoryMap.h 为准）。",
        ]
        if not latest:
            return _module("unknown", "未观察到胎压 Monitor 打印", "缺少 TIREPRESS/RT press/status/COUNT 行。", ev[:5], metrics, notes, {"tire_bound": None, "tire_alarm": None})
        bt = latest.get("bt")
        mac = latest.get("mac")
        scan = latest.get("scan")
        status = latest.get("status")
        st_dec = self._tire_status_decode(status) if status is not None else None
        alarm_bits = (((status >> 8) & 0xFE) | (status & 0xFE)) if status is not None else 0  # 前/后轮去掉 BONDED(0x01) 位
        bt_name = TIRE_BT_NAMES.get(bt, str(bt))
        if bt != 1 and bt != 2:
            return _module("unknown", f"胎压 bt_type 未知({bt})", f"bt={bt}，无法按已知 ECU/TFT BT 方案解释。", ev[:8], metrics, notes, {"tire_bound": mac == 1 if mac is not None else None, "tire_alarm": bool(alarm_bits)})
        if mac == 0 and scan == 0:
            if alarm_bits:
                return _module("warn", "未绑定但胎压 status 有非0位", f"bt={bt}({bt_name})，mac=0(未绑定)，scan=0，status={st_dec}；请核对是否残留/上报异常状态位。", ev[:8], metrics, notes, {"tire_bound": False, "tire_alarm": True})
            detail = (
                f"bt={bt}({bt_name})；mac=0(BT_MAC_INVALID，未绑定)；本地扫描 scan=0(OFF)；"
                f"status=0x{status:04x} 无告警位；COUNT=0x{(latest.get('count') or 0):04x}；"
                f"RT press=0x{(latest.get('rt_press') or 0):04x}，temp=0x{(latest.get('temp') or 0):04x}（未绑定上下文，仅原始值）。"
            )
            return _module("idle", "胎压未绑定/未扫描（未配置）", detail, ev[:8], metrics, notes, {"tire_bound": False, "tire_alarm": False})
        if mac == 0 and scan == 1:
            return _module("transient", "胎压扫描中（未绑定）", f"bt={bt}({bt_name})，mac=0(未绑定)，scan=1(ON，本地扫描开启)；尚无绑定 MAC。", ev[:8], metrics, notes, {"tire_bound": False, "tire_alarm": bool(alarm_bits)})
        # mac == 1 or other
        if mac == 1:
            if alarm_bits:
                return _module("warn", "胎压已绑定但存在告警位", f"bt={bt}({bt_name})，mac=1(已绑定)，scan={scan}，status={st_dec}；前轮 {'/'.join(st_dec['front']['bits']) or '无'}；后轮 {'/'.join(st_dec['behind']['bits']) or '无'}。", ev[:8], metrics, notes, {"tire_bound": True, "tire_alarm": True})
            return _module("ok", "胎压已绑定，无告警位", f"bt={bt}({bt_name})，mac=1(已绑定)，scan={scan}，status={st_dec}（仅/无告警位），COUNT=0x{(latest.get('count') or 0):04x}。", ev[:8], metrics, notes, {"tire_bound": True, "tire_alarm": False})
        return _module("unknown", f"胎压 mac 值未知({mac})", f"bt={bt}，mac={mac}，scan={scan}。", ev[:8], metrics, notes, {"tire_bound": None, "tire_alarm": bool(alarm_bits)})

    # ---- OTA / IAP --------------------------------------------------------

    def _mod_ota(self) -> Dict[str, Any]:
        ota_blocks = [b for b in self.blocks if b.get("ota")]
        latest = ota_blocks[-1]["ota"] if ota_blocks else None
        active_any = [b for b in ota_blocks if b["ota"]["ota_flag"] or b["ota"]["iap_flag"] or b["ota"]["iap_convert"] or b["ota"]["ota_status"]]
        latest_block = ota_blocks[-1] if ota_blocks else None
        val_counts = collections.Counter((b["ota"]["ota_flag"], b["ota"]["iap_flag"], b["ota"]["iap_convert"], b["ota"]["ota_status"]) for b in ota_blocks)
        ev: List[Dict[str, Any]] = []
        if latest_block:
            ev.append({"ts": latest_block["ts"], "line": latest_block["line"], "text": f"Monitor OTA flag:{latest['ota_flag']}, IAP flag:{latest['iap_flag']}, IAP convert:{latest['iap_convert']}, OTA status:{latest['ota_status_raw']}"})
        for x in self.ota_errors[-3:]:
            ev.append(x.get("ev"))
        for x in self.ota_success[-2:]:
            ev.append(x.get("ev"))
        for x in self.ota_events[:3]:
            if len(ev) < 10 and x.get("ev") not in ev:
                ev.append(x.get("ev"))
        metrics: Dict[str, Any] = {
            "blocks_with_ota": len(ota_blocks),
            "latest": latest,
            "value_combinations": [
                {"ota_flag": k[0], "iap_flag": k[1], "iap_convert": k[2], "ota_status": f"0x{k[3]:x}", "count": v}
                for k, v in val_counts.items()
            ],
            "ota_status_bits_latest": decode_bits(latest["ota_status"], OTA_FLAG_BITS) if latest else [],
            "ota_flag_history": sorted(set(f"0x{b['ota']['ota_status']:x}" for b in ota_blocks)),
            "ota_events_count": len(self.ota_events),
            "ota_errors_count": len(self.ota_errors),
            "ota_success_events": [(x["ts"], x.get("text", "")[:140]) for x in self.ota_success[:8]],
            "ota_event_samples": [(x["ts"], x.get("prefix"), x.get("text", "")[:140]) for x in self.ota_events[:12]],
            "debug_prefix_available": self.debug_counts.get("OTA", 0) + self.debug_counts.get("IAP", 0),
        }
        notes = [
            "Monitor 的 `OTA flag/IAP flag/IAP convert` 是 g_bool 布尔值；`OTA status` 是 ota_flag 位掩码（目标对象），不是 OTA 进度状态枚举。",
            "ota_flag 位: 0x1 DIS,0x2 BMS1,0x4 BMS2,0x8 BMS3,0x10 ECU,0x20 BFG,0x40 MCU,0x80 CHG,0x100 VCU,0x200 ABS,0x400 TFT,0x800 HEP,0x1000 RWABS,0x2000-0x8000 BMS_FINDMY1-3,0x10000 SWITCH_LEFT,0x20000 SWITCH_RIGHT,0x40000 HEP_BEHIND,0x80000-0x200000 SHU1-3,0x400000 FL_APL,0x800000 HEAT_TE,0x1000000 BLE_SPEAKER,0x2000000 SPL,0x4000000 SFAL。",
            "OTA_DEBUG_ENABLE/IAP_DEBUG_ENABLE 在 odm_log_control_init 默认未开启（值为0），可通过 CDC 命令动态打开；看不到 OTA/IAP 详细打印不等于没有流程，需以 Monitor 标志位和已打开 DEBUG 的日志为准。",
        ]
        if latest is None:
            if self.ota_errors or self.ota_events:
                return _module("fail" if self.ota_errors else "unknown", "观察到 OTA/IAP 事件但缺少 Monitor 标志", f"OTA/IAP 事件 {len(self.ota_events)} 条，错误 {len(self.ota_errors)} 条；无法确认当前标志位。", ev[:8], metrics, notes, {"ota_active": None})
            return _module("unknown", "未观察到 OTA/IAP 状态", "日志缺少 Monitor OTA flag 行，也无 OTA/IAP DEBUG 事件。", [], metrics, notes, {"ota_active": None})
        active = bool(latest["ota_flag"] or latest["iap_flag"] or latest["iap_convert"] or latest["ota_status"])
        bits_txt = ", ".join(decode_bits(latest["ota_status"], OTA_FLAG_BITS)) or "无"
        if active:
            metric_txt = f"OTA flag={latest['ota_flag']}，IAP flag={latest['iap_flag']}，IAP convert={latest['iap_convert']}，OTA status=0x{latest['ota_status']:x} [{bits_txt}]"
            if self.ota_errors:
                return _module("fail", "OTA/IAP 进行中存在错误打印", metric_txt + f"；同时观察到 OTA/IAP 错误事件 {len(self.ota_errors)} 条。", ev[:8], metrics, notes, {"ota_active": True})
            return _module("transient", "OTA/IAP 流程进行中", metric_txt + "。", ev[:8], metrics, notes, {"ota_active": True})
        # all zero latest
        if self.ota_errors:
            return _module("warn", "当前 OTA/IAP 标志为0，但观察到错误打印", f"最新四项均为0；历史 OTA/IAP 错误事件 {len(self.ota_errors)} 条，需结合流程日志核对是否已恢复/失败。", ev[:8], metrics, notes, {"ota_active": False})
        detail = "OTA flag=0, IAP flag=0, IAP convert=0, OTA status=0：当前无 OTA/IAP 流程（待机）。"
        if self.ota_success:
            detail += f" 窗口内观察到完成事件 {len(self.ota_success)} 条。"
        if self.debug_counts.get("OTA", 0) + self.debug_counts.get("IAP", 0) == 0:
            detail += " 未观察到 OTA / IAP 前缀 DEBUG 行（默认可能关闭，可 CDC 命令打开）。"
        return _module("ok", "OTA/IAP 待机（无升级流程）", detail, ev[:8], metrics, notes, {"ota_active": False})

    # ---- 文件传输 ---------------------------------------------------------

    def _mod_file(self) -> Dict[str, Any]:
        steps = self.task_step_lines
        latest = steps[-1] if steps else None
        combos = collections.Counter((x["step"], x["code"]) for x in steps)
        transitions: List[Dict[str, Any]] = []
        last = None
        for x in steps:
            cur = (x["step"], x["code"])
            if cur != last:
                transitions.append({"ts": x["ts"], "line": x["line"], "step": x["step"], "step_name": FILE_STEP_NAMES.get(x["step"], str(x["step"])), "code": x["code"], "code_name": FILE_CODE_NAMES.get(x["code"], hex(x["code"]))})
                last = cur
        ev: List[Dict[str, Any]] = []
        if latest:
            ev.append(latest["ev"])
        for x in self.file_errors[-4:]:
            ev.append(x["ev"])
        for x in self.file_events[-5:]:
            if len(ev) < 9:
                ev.append(x["ev"])
        metrics: Dict[str, Any] = {
            "task_step_lines": len(steps),
            "latest": {"ts": latest["ts"], "line": latest["line"], "step": latest["step"], "code": latest["code"], "step_name": FILE_STEP_NAMES.get(latest["step"]), "code_name": FILE_CODE_NAMES.get(latest["code"], hex(latest["code"]))} if latest else None,
            "step_code_combinations": [{"step": k[0], "code": k[1], "count": v} for k, v in combos.items()],
            "transitions": transitions,
            "debug_events": len(self.file_events),
            "debug_error_events": len(self.file_errors),
            "debug_event_samples": [(x["ts"], x["line"], x["text"][:140]) for x in self.file_events[:12]],
            "ble_file_debug_events": len(self.ble_file_events),
            "ble_file_debug_error_events": len(self.ble_file_errors),
            "fopen_failed_paths": len(self.fopen_fails),
            "fwrite_failed": len(self.fwrite_fails),
            "fread_failed": len(self.fread_fails),
        }
        notes = [
            "Task step: 0 NONE 空闲，1 BEGIN，2 TRANS，3 CRC，4 FN 结束；code: 0 OK，1 SIZE，2 FLASH_ERASE，3 FLASH_WR，4 UPDATE(无需)，5 INDEX，6 BUSY，7 FORMAT，8 CHECK，0x10 REACK，0x11 SYS，0x12 TIMEOUT。",
            "Trans task/Step/trans crc32 等调试行仅说明过程，不等同完成；0x10 REACK 可能是重复应答/重发而非终态失败。",
            "`File fopen failed` 常见于启动配置读取（固件回退默认），不单独判文件系统故障；`File fwrite/fread failed` 与 BLE_FILE_DEBUG 的 `FILE_DEBUG_LOG ` 过程错误会作为关注线索。",
        ]
        pre_warn: List[str] = []
        if self.fwrite_fails or self.fread_fails:
            pre_warn.append(f"File fwrite 失败 {len(self.fwrite_fails)} 次 / fread 失败 {len(self.fread_fails)} 次")
        if self.ble_file_errors:
            pre_warn.append(f"FILE_DEBUG_LOG 过程错误 {len(self.ble_file_errors)} 条")
        warn_detail = ("；" + "；".join(pre_warn)) if pre_warn else ""
        if pre_warn:
            notes.append("File/BLE 文件读写失败线索: " + "；".join(f"{x['path']}[{x['code']}]" for x in (self.fwrite_fails + self.fread_fails)[-3:]) + ("；" + "; ".join(x["text"][:100] for x in self.ble_file_errors[:3]) if self.ble_file_errors else ""))
        if latest is None:
            if self.file_errors or self.fwrite_fails or self.fread_fails or self.ble_file_errors:
                return _module("fail", "观察到文件读写/传输错误打印但缺少 Task step", f"debug error {len(self.file_errors)} 条{warn_detail}。", ev[:8], metrics, notes, {"file_step": None})
            if self.file_events or self.ble_file_events:
                return _module("info", "观察到文件/BLE_FILE DEBUG 事件但缺少 Task step", f"Monitor 文件传输调试事件 {len(self.file_events)} 条、FILE_DEBUG_LOG 事件 {len(self.ble_file_events)} 条，无法确认是否终态成功。", ev[:8], metrics, notes, {"file_step": None})
            return _module("unknown", "未观察到文件传输打印", "缺少 Monitor Task step/code 及文件传输调试行。", [], metrics, notes, {"file_step": None})
        step, code = latest["step"], latest["code"]
        if code != 0 and code != 0x10 and (step != 0 or code != 0):
            return _module("fail", f"文件传输错误码 code=0x{code:x}({FILE_CODE_NAMES.get(code, '未知')})", f"最新 step={step}({FILE_STEP_NAMES.get(step)})，code=0x{code:x}({FILE_CODE_NAMES.get(code, '未知')})。", ev[:8], metrics, notes, {"file_step": step})
        if step == 4 and code == 0:
            if pre_warn:
                return _module("warn", "文件传输完成（step=4 FN,code=0），但存在文件读写/过程错误线索", "资源/文件传输完成" + warn_detail + "。", ev[:8], metrics, notes, {"file_step": 4, "file_done": True})
            return _module("ok", "文件传输完成（step=4 FN,code=0 OK）", "资源/文件传输完成。", ev[:8], metrics, notes, {"file_step": 4, "file_done": True})
        if code == 0x10:
            return _module("transient", "文件传输中（code=0x10 REACK 重复应答/重发）", f"step={step}({FILE_STEP_NAMES.get(step)})，code=0x10 REACK；可能为重发过程，不直接判终态失败。" + (" 历史 error 调试事件 " + str(len(self.file_errors)) + " 条。" if self.file_errors else ""), ev[:8], metrics, notes, {"file_step": step})
        if step == 0 and code == 0:
            if self.file_errors or pre_warn:
                return _module("warn", "文件传输空闲，但存在历史错误调试打印", "最终 Task step=0,code=0；历史 error 调试事件 " + str(len(self.file_errors)) + " 条" + warn_detail + "。", ev[:8], metrics, notes, {"file_step": 0})
            return _module("ok", "文件传输空闲（step=0,code=0，无发送任务）", f"最新 Task step=0(NONE),code=0(OK)；全程 {len(steps)} 条 Task step 均为空闲" if all(x["step"] == 0 and x["code"] == 0 for x in steps) else "最新 Task step=0,code=0；此前存在过渡/历史状态，见 transitions。", ev[:8], metrics, notes, {"file_step": 0})
        # code 0 and step 1..3 or 4 with nonzero handled
        return _module("transient", f"文件传输进行中：{FILE_STEP_NAMES.get(step, step)}", f"最新 step={step}，code=0；尚未观察到 FN 完成(step=4)。" + warn_detail, ev[:8], metrics, notes, {"file_step": step})

    # ---- IMU --------------------------------------------------------------

    def _mod_imu(self) -> Dict[str, Any]:
        dyn = self.imu_dynamic
        done = self.imu_done
        inits = self.imu_init_events
        init_start = [x for x in inits if "init start" in x["text"]]
        init_initialized = [x for x in inits if "initialized" in x["text"]]
        detected = [x for x in inits if "Detected:" in x["text"]]
        ev: List[Dict[str, Any]] = []
        if inits:
            ev.extend(x["ev"] for x in inits[:3])
        if done:
            ev.append(done[-1]["ev"])
        if self.imu_acc_quiet:
            ev.append(self.imu_acc_quiet[-1]["ev"])
        if dyn:
            ev.append(dyn[-1]["ev"])
        for x in self.imu_failures[-2:]:
            ev.append(x["ev"])
        ev = ev[:10]
        metrics: Dict[str, Any] = {
            "dynamic_calib_prints": len(dyn),
            "dynamic_calib_latest": {k: dyn[-1][k] for k in ("ts", "line", "accel_mg", "gyro_dps", "accel_sd", "gyro_sd", "static_delay")} if dyn else None,
            "dynamic_calib_static_delay_max": self.imu_dynamic_max_delay if dyn else None,
            "acc_quiet_get_count": len(self.imu_acc_quiet),
            "dynamic_calibration_done_count": len(done),
            "dynamic_calibration_done": [{"ts": x["ts"], "line": x["line"], "offset": x["offset"]} for x in done],
            "lsm6ds_init_start_count": len(init_start),
            "lsm6ds_initialized_count": len(init_initialized),
            "lsm6ds_detected": [x["text"] for x in detected[:3]],
            "lsm6ds_init_events": [(x["ts"], x["line"], x["text"][:120]) for x in inits[:12]],
            "imu_failures": [(x["ts"], x["line"], x["text"][:120]) for x in self.imu_failures[:6]],
            "startup_read_install_angle": [x for x in self.startup_markers if "read_install_angle" in x.get("text", "")][:5],
            "other_imu_events": [(x.get("ts"), x.get("line"), x.get("text", "")[:120]) for x in self.imu_other_events[:12]],
        }
        notes = [
            "`Dynamic Calib` 是 IMU 采样/动态零偏校准过程打印，高频出现正常；`acc_quiet GET!` 表示检测到静止，`Dynamic calibration done` 表示动态校准完成一次。",
            "启动时重复出现 LSM6DS init/initialized 可能是启动流程重复读取/多任务调用或抓包包含多次启动，需结合完整 banner/复位日志判断，不直接判故障。",
            "`ql_securedata_store(bd) fail` / `ql_securedata_read fail` 为标定数据存储/读取失败，需关注；LSM6DS_CHIP_NONE=0 是常量打印，不是故障。",
        ]
        if self.task_create_fails:
            for x in self.task_create_fails:
                if "IMU" in x["task"]:
                    return _module("fail", "IMU 任务创建失败", f"Monitor {x['text']}", ev[:8], metrics, notes, {"imu_ok": False})
        if self.imu_failures:
            return _module("warn", "IMU 存在失败/读取异常打印", f"IMU 失败事件 {len(self.imu_failures)} 条: " + "; ".join(x["text"][:100] for x in self.imu_failures[:3]), ev[:8], metrics, notes, {"imu_ok": False})
        if done and (dyn or self.imu_acc_quiet or inits):
            latest_done = done[-1]
            detail = f"IMU 采样/动态校准运行中；已完成动态校准 {len(done)} 次，最近 offset=({latest_done['offset'][0]:.6f},{latest_done['offset'][1]:.6f},{latest_done['offset'][2]:.6f}) rps @ {latest_done['ts']}；Dynamic Calib 打印 {len(dyn)} 次，acc_quiet GET {len(self.imu_acc_quiet)} 次。"
            if inits:
                detail += f" LSM6DS init start {len(init_start)} 次/initialized {len(init_initialized)} 次。"
            return _module("ok", "IMU 采样/动态校准正常（已完成校准）", detail, ev[:9], metrics, notes, {"imu_ok": True, "imu_calibrated": True})
        if dyn or self.imu_acc_quiet:
            return _module("transient", "IMU 采样/动态校准进行中（未完成一次校准）", f"Dynamic Calib {len(dyn)} 次，acc_quiet GET {len(self.imu_acc_quiet)} 次，done 0 次；可能尚未满足静止/校准完成条件。", ev[:8], metrics, notes, {"imu_ok": True, "imu_calibrated": False})
        if inits:
            return _module("info", "观察到 IMU/LSM6DS 初始化，但无校准完成过程", f"init start {len(init_start)} 次、initialized {len(init_initialized)} 次；未观察到 Dynamic Calib/动态校准 done。可能抓包窗口不足或 IMU 静止条件未触发。", ev[:8], metrics, notes, {"imu_ok": None, "imu_calibrated": False})
        return _module("unknown", "未观察到 IMU 初始化/校准打印", "日志中无 LSM6DS/Dynamic Calib/acc_quiet；可能为片段日志、IMU_DEBUG 关闭（默认未开启）或包含启动窗口不足。", [], metrics, notes, {"imu_ok": None, "imu_calibrated": False})

    # ---- 三方外设绑定 -----------------------------------------------------

    def _mod_third(self) -> Dict[str, Any]:
        lines = self.third_lines
        snapshots: List[List[Dict[str, Any]]] = []
        for i in range(0, len(lines) - (len(lines) % 10), 10):
            snapshots.append(lines[i:i + 10])
        partial = lines[len(snapshots) * 10:]
        idle_slots = 0
        active_slots = 0
        active_details: List[Dict[str, Any]] = []
        for snap in snapshots:
            for slot, item in enumerate(snap):
                is_idle = item["state"] == 0 and item["part_id"] == 0 and item["valid"] == 0 and item["localkey"] == "" and item["ttr"] == 0
                if is_idle:
                    idle_slots += 1
                else:
                    active_slots += 1
                    active_details.append({
                        "snapshot_ts": snap[0]["ts"], "slot": slot, "state": item["state"], "PartID": item["part_id_raw"],
                        "valid": item["valid"], "Localkey": item["localkey"], "ttr": item["ttr"], "line": item["line"],
                    })
        last_snap = snapshots[-1] if snapshots else None
        ev: List[Dict[str, Any]] = []
        if active_details:
            ev.extend(next(x["ev"] for x in lines if x["line"] == a["line"]) for a in active_details[:6])
        elif last_snap:
            ev.append(last_snap[0]["ev"])
            ev.append(last_snap[-1]["ev"])
        poll_summary = [{"request": k, "count": v, "last_ts": self.poll_latest_ev.get(k, {}).get("ts")} for k, v in self.poll_requests.most_common(40)]
        metrics: Dict[str, Any] = {
            "state_lines": len(lines),
            "snapshots_of_10": len(snapshots),
            "partial_slot_lines": len(partial),
            "idle_slots": idle_slots,
            "active_slots": active_slots,
            "active_slot_details": active_details[:40],
            "latest_snapshot_ts": last_snap[0]["ts"] if last_snap else None,
            "empty_slot_shape": "state=0, PartID=0, valid=0, Localkey=<空>, ttr=0",
            "poll_requests_total": self.poll_total,
            "poll_requests": poll_summary,
        }
        # active slot classification
        busy = [a for a in active_details if a["state"] == 1]
        enabled = [a for a in active_details if a["valid"] == 1]
        inconsistent = [a for a in active_details if a["state"] == 0 and a["valid"] == 0 and (a["PartID"] not in ("0", "00") or a["Localkey"] != "" or a["ttr"] != 0)]
        notes = [
            "`part_bind_display()` 一次输出 10 行(槽位 0..9)，本解析器每 10 行归为一个快照；行内没有槽位号，槽位顺序按输出顺序推断。",
            "`state:0 PartID:0 valid:0 Localkey:<空> ttr:0` 表示槽位空闲/未绑定（未配置），不能判外设故障，也不代表外设测试成功。",
            "`Monitor Read dvr/SPL/...` 仅是轮询请求发起，不证明外设存在/应答成功；需结合 5AA5/应答帧或外设返回数据。",
        ]
        if len(lines) == 0:
            return _module("unknown", "未观察到三方外设绑定槽位打印", "缺少 state:...PartID... 行（可能未调用 part_bind_display/抓包片段）。", ev[:5], metrics, notes, {"third_party_all_idle": None})
        if not snapshots:
            return _module("unknown", "三方外设槽位行不足10行（不完整快照）", f"仅有 {len(partial)} 行 state 槽位打印，不足一轮 10 槽，无法确认全部槽位状态；需补抓完整 part_bind_display 输出。", ev[:5], metrics, notes, {"third_party_all_idle": None})
        if active_slots == 0:
            detail = f"共 {len(snapshots)} 个完整快照({len(lines)} 行，未成组 {len(partial)} 行)，10 槽全部空闲/未绑定，无绑定记录或已启用槽位；轮询请求 {self.poll_total} 次（仅为请求，不证明外设应答）。"
            return _module("idle", "三方外设绑定槽位全部空闲/未绑定（未配置）", detail, ev[:5], metrics, notes, {"third_party_all_idle": True})
        detail = f"共 {len(snapshots)} 个快照，发现 {active_slots} 个非空闲槽位（valid=1 {len(enabled)} 个，state=BUSY {len(busy)} 个）；" + "; ".join(f"槽{a['slot']} PartID={a['PartID']} state={a['state']} valid={a['valid']} Localkey={a['Localkey']!r} ttr={a['ttr']}" for a in active_details[:5])
        if busy:
            return _module("transient", "三方外设存在绑定/轮询处理中槽位", detail, ev[:8], metrics, notes, {"third_party_all_idle": False})
        if inconsistent:
            return _module("warn", "三方外设槽位状态不一致（state=0 valid=0 但有 PartID/Localkey/ttr）", detail, ev[:8], metrics, notes, {"third_party_all_idle": False})
        return _module("ok", "三方外设存在已启用/已绑定槽位", detail, ev[:8], metrics, notes, {"third_party_all_idle": False})

    # ---- 语音辅助 ----------------------------------------------------------

    def _mod_voice(self) -> Dict[str, Any]:
        voices_match = [x for x in self.voice_events if x.get("type") == "Voices match"]
        sends = self.voice_sends
        errors = self.voice_errors
        ev: List[Dict[str, Any]] = []
        if errors:
            ev.extend(x.get("ev") for x in errors[-3:] if x.get("ev"))
        if sends:
            ev.extend(x.get("ev") for x in sends[-3:] if x.get("ev"))
        if voices_match:
            ev.append(voices_match[-1]["ev"])
        for x in self.voice_events[-3:]:
            if len(ev) < 8 and x.get("ev") is not None:
                ev.append(x["ev"])
        metrics: Dict[str, Any] = {
            "voices_match_count": len(voices_match),
            "voices_match_values": collections.Counter(tuple(x.get("values", [])) for x in voices_match).most_common(5),
            "voice_send_events": len(sends),
            "voice_send_error_events": len(errors),
            "voice_event_samples": [(x.get("ts"), x.get("line"), x.get("text", "")[:140] or str(x.get("type"))) for x in self.voice_events[:15]],
        }
        notes = [
            "`Voice...`、`VOICESEND_*` 为音效/自定义语音发送辅助打印；`Voices match` 仅是开关/匹配计数，不是故障。",
            "音频/音效文件传输的详细 DEBUG（若开启 BLE_FILE/IMU/LOG 等）结合协议应答判断，不能仅凭 miss/计数判失败。",
        ]
        if errors:
            return _module("fail", "语音/音效发送错误打印", f"VOICESEND/发送失败事件 {len(errors)} 条: " + "; ".join(x.get("text", "")[:100] for x in errors[:3]), ev[:8], metrics, notes, {"voice_error": True})
        if sends:
            return _module("transient", "观察到语音/音效发送流程", f"发送过程打印 {len(sends)} 条；需结合完成/错误事件确认结果。", ev[:8], metrics, notes, {"voice_error": False})
        if voices_match:
            vals = collections.Counter(tuple(x.get("values", [])) for x in voices_match).most_common(3)
            return _module("info", "仅观察到音效匹配计数（无发送流程）", f"Voices match 打印 {len(voices_match)} 次，取值 {vals}；未出现 VOICESEND 流程或失败打印。", ev[:6], metrics, notes, {"voice_error": False})
        if self.voice_events:
            return _module("info", "观察到音效/语音辅助事件（无错误）", f"语音辅助事件 {len(self.voice_events)} 条，未见失败/超时打印。", ev[:6], metrics, notes, {"voice_error": False})
        return _module("unknown", "未观察到语音/音效打印", "日志无 Voices match / VOICESEND 流程（可能未配置音效或未触发）。", [], metrics, notes, {"voice_error": None})

    # ---- 汇总信息 ----------------------------------------------------------

    def _prelude_info(self) -> Dict[str, Any]:
        # 版本/启动配置缺失等
        versions = sorted(set(x["ver"] for x in self.bt_auth))
        startup_first_last = {}
        for key in ("read_install_angle",):
            arr = [x for x in self.startup_markers if key in x.get("text", "")]
            if arr:
                startup_first_last[key] = [(x["ts"], x["line"], x["text"]) for x in arr[:6]]
        # 文件配置缺失，仅启动阶段且非写入失败，信息级
        missing = []
        seen = set()
        for x in self.fopen_fails:
            if x["path"] not in seen:
                seen.add(x["path"])
                missing.append({"path": x["path"], "first_ts": x["ts"], "line": x["line"], "count": sum(1 for y in self.fopen_fails if y["path"] == x["path"])})
        return {
            "firmware_hint_bt_auth_ver": versions,
            "firmware_current_repo": f"0x{CURRENT_FW_VERSION:04x}",
            "startup_markers": startup_first_last,
            "startup_read_install_angle_count": sum(1 for x in self.startup_markers if "read_install_angle" in x.get("text", "")),
            "fopen_failed_paths": missing,
            "fwrite_failed": [(x["ts"], x["line"], x["path"], x["code"]) for x in self.fwrite_fails[:10]],
            "fread_failed": [(x["ts"], x["line"], x["path"], x["code"]) for x in self.fread_fails[:10]],
            "ble_file_debug_events": len(self.ble_file_events),
            "ble_file_debug_errors": [(x["ts"], x["line"], x["text"][:140]) for x in self.ble_file_errors[:10]],
            "reset_events": [(x["ts"], x["line"], x["text"][:160], x.get("kind")) for x in self.reset_events[:10]],
            "task_create_failures": [(x["ts"], x["line"], x["task"], x["code"]) for x in self.task_create_fails[:10]],
            "mqtt_bts_event_report_count": self.bts_event_report_count,
            "transfer_len_count": self.transfer_len_count,
            "hexdump_count": self.hexdump_count,
            "hexdump_latest": self.hexdump_latest[-2:],
            "gnss_raw_fragments": self.gnss_raw_fragments,
            "misc_counts": dict(self.misc_counts),
            "debug_switch_commands": self.debug_switch_commands[:10],
            "debug_switch_states": self.debug_switch_states[:10],
        }

    def _debug_channels(self) -> List[Dict[str, Any]]:
        # 通道说明/默认开关（当前 logger_config + odm_logger.c）
        channel_info = {
            "Monitor": ("MONI_DEBUG", "默认开 (odm_log_control_init NINEBOT_MONITOR_LOG=1)"),
            "MQTT": ("MQTT_DEBUG", "默认开 (NINEBOT_MQTT_LOG=1)"),
            "BT": ("BT_DEBUG", "默认开 (NINEBOT_BT_LOG=1)，odm 命令表无 BT 开关"),
            "BLE": ("BLE_DEBUG", "默认开 (NINEBOT_BLE_LOG=1)"),
            "_5AA5": ("_5AA5_DEBUG", "默认开 (NINEBOT__5AA5_LOG=1)"),
            "IOV": ("IOV_DEBUG", "默认开 (NINEBOT_IOV_LOG=1)"),
            "LOC": ("LOC_DEBUG", "默认开 (NINEBOT_LOC_LOG=1)"),
            "GNSS": ("GNSS_DEBUG", "默认关，CDC 命令 GNSS_DEBUG_ENABLE"),
            "OTA": ("OTA_DEBUG", "默认关，CDC 命令 OTA_DEBUG_ENABLE"),
            "IAP": ("IAP_DEBUG", "默认关，CDC 命令 IAP_DEBUG_ENABLE"),
            "COMM": ("COMM_DEBUG", "默认关，CDC 命令 COMM_DEBUG_ENABLE"),
            "LOG": ("LOG_DEBUG", "默认关，CDC 命令 LOG_DEBUG_ENABLE"),
            "LCC": ("LCC_DEBUG", "默认关，CDC 命令 LCC_DEBUG_ENABLE"),
            "ODM": ("ODM_DEBUG", "默认关，CDC 命令 ODM_DEBUG_ENABLE"),
            "IMU": ("IMU_DEBUG", "默认关，CDC 命令 IMU_DEBUG_ENABLE"),
            "BLEFile": ("BLE_FILE_DEBUG", "默认关，CDC 命令 BLE_FILE_DEBUG_ENABLE；输出前缀 FILE_DEBUG_LOG"),
            "File": ("FILE_DEBUG(file.c)", "common/file.c 固定使能，输出前缀 File （fopen/fread/fwrite 失败）"),
        }
        rows: List[Dict[str, Any]] = []
        for tag, (macro, default) in channel_info.items():
            rows.append({
                "channel": tag, "macro": macro, "default": default,
                "count": int(self.debug_counts.get(tag, 0)),
                "seen_in_log": self.debug_counts.get(tag, 0) > 0,
            })
        rows.append({
            "channel": "DynamicCalib/IMU raw", "macro": "ik_printf (IMU_ReadData.c)",
            "default": "始终由代码直接输出（不受 DEBUG 宏控制）",
            "count": len(self.imu_dynamic) + len(self.imu_acc_quiet) + len(self.imu_done),
            "seen_in_log": bool(self.imu_dynamic or self.imu_acc_quiet or self.imu_done),
        })
        rows.append({
            "channel": "Bracket logs", "macro": "ik_printf/LOG 标签 (gnss_uart_init/ik_gnss_task 等)",
            "default": "直接输出/任务日志", "count": sum(self.bracket_counts.values()),
            "seen_in_log": sum(self.bracket_counts.values()) > 0,
            "details": dict(self.bracket_counts),
        })
        return rows

    def _build_summary(self, modules: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        order = ["ecu", "power", "mqtt", "gnss", "bt", "uart", "bms", "tire", "ota", "file_transfer", "imu", "third_party", "voice"]
        labels = {
            "ecu": "ECU 模式", "power": "电源/电量", "mqtt": "MQTT", "gnss": "GNSS/定位", "bt": "蓝牙/BLE",
            "uart": "仪表/外设串口 UART", "bms": "BMS/整车状态", "tire": "胎压", "ota": "OTA/IAP",
            "file_transfer": "文件/资源传输", "imu": "IMU/动态校准", "third_party": "三方外设绑定", "voice": "语音/音效(辅助)",
        }
        rows = []
        counts = collections.Counter()
        for key in order:
            m = modules[key]
            counts[m["level"]] += 1
            rows.append({
                "key": key, "label": labels[key], "level": m["level"], "level_cn": LEVEL_CN.get(m["level"], m["level"]),
                "status": m["status"], "detail": m["detail"],
                "evidence": m["evidence"][:1],
            })
        fails = [r for r in rows if r["level"] == "fail"]
        warns = [r for r in rows if r["level"] == "warn"]
        transients = [r for r in rows if r["level"] == "transient"]
        unknowns = [r for r in rows if r["level"] == "unknown"]
        idles = [r for r in rows if r["level"] == "idle"]
        return {
            "counts": dict(counts), "rows": rows, "order": order, "labels": labels,
            "fail_modules": [r["label"] for r in fails], "warn_modules": [r["label"] for r in warns],
            "transient_modules": [r["label"] for r in transients], "unknown_modules": [r["label"] for r in unknowns],
            "idle_modules": [r["label"] for r in idles],
        }


LEVEL_CN = {
    "ok": "正常", "info": "说明/正常", "transient": "进行中/瞬态", "warn": "关注/警告",
    "fail": "失败/明确异常", "idle": "空闲/未配置", "unknown": "未知/日志不足",
}

# ---------------------------------------------------------------------------
# 期望核对
# ---------------------------------------------------------------------------

EXPECT_HELP = """期望对照 (--expect module=value，可重复；部分支持别名):
  ecu=fast | ecu=powersave | ecu=sleep | ecu=mode:N
  power=main_present
  mqtt=connected | mqtt=register | mqtt=closed | mqtt=not_failed
  gnss=fix | gnss=scan | gnss=closed | gnss=not_failed
  bt=opened | bt=closed | bt=connected | bt=unlock_allowed | bt=not_connected
  uart=open
  tire=bound | tire=unbound | tire=no_alarm
  ota=idle | ota=active
  file=idle | file=done | file=active | file=no_error
  imu=calibrated | imu=not_failed
  third_party=all_idle | third_party=bound
  bms=no_alarm
  voice=no_error
也可以直接使用 module=任意 facts 键=值 或 module=level:ok/fail/... 形式。
"""


def _module_fact(modules: Dict[str, Dict[str, Any]], key: str, fact: str, wanted: Any) -> Tuple[bool, str]:
    if key not in modules:
        return False, f"未知模块 {key}"
    m = modules[key]
    facts = m.get("facts", {})
    # level expectation
    if fact == "level":
        return (m["level"] == wanted), f"实际 level={m['level']}（{LEVEL_CN.get(m['level'], m['level'])}）"
    # direct fact
    if fact in facts:
        actual = facts[fact]
        if isinstance(actual, bool) or actual is None:
            w = wanted
            if isinstance(wanted, str):
                wl = wanted.lower()
                if wl in ("true", "1", "yes", "y"): w = True
                elif wl in ("false", "0", "no", "n"): w = False
                elif wl in ("none", "null", "unknown"): w = None
            ok = (actual == w)
        else:
            try:
                ok = (int(actual) == int(wanted))
            except Exception:
                ok = (str(actual) == str(wanted))
        return ok, f"实际 facts[{fact}]={actual}，期望 {wanted}"
    # semantic aliases
    actual_desc = f"状态={m['status']} detail={m['detail']}"
    ok = False
    reason = f"未满足 {key}={wanted}（{actual_desc}）"
    if key == "ecu":
        mode = facts.get("ecu_mode")
        if wanted == "fast":
            ok = (mode == 4); reason = f"实际 ecu_mode={mode}"
        elif wanted == "powersave":
            ok = (mode == 8); reason = f"实际 ecu_mode={mode}"
        elif wanted == "sleep":
            ok = (mode == 1); reason = f"实际 ecu_mode={mode}"
        elif wanted.startswith("mode:"):
            ok = (str(mode) == wanted.split(":", 1)[1]); reason = f"实际 ecu_mode={mode}"
    elif key == "power":
        pwr = facts.get("pwr")
        if wanted == "main_present":
            ok = (pwr == 1); reason = f"实际 PWR={pwr}"
    elif key == "mqtt":
        st = facts.get("mqtt_state")
        if wanted == "connected":
            ok = (st == 3); reason = f"实际 mqtt_state={st}"
        elif wanted == "register":
            ok = (st == 1); reason = f"实际 mqtt_state={st}"
        elif wanted == "closed":
            ok = (st == 0); reason = f"实际 mqtt_state={st}"
        elif wanted == "not_failed":
            ok = not (m["level"] == "fail" and "失败" in m["status"]); reason = f"实际 level={m['level']} status={m['status']}"
    elif key == "gnss":
        st = facts.get("gnss_state")
        if wanted == "fix":
            ok = bool(facts.get("fix")) and m["level"] == "ok"; reason = f"实际 gnss_state={st}, fix={facts.get('fix')}, level={m['level']}"
        elif wanted == "scan":
            ok = (st == 1); reason = f"实际 gnss_state={st}"
        elif wanted == "closed":
            ok = (st == 0); reason = f"实际 gnss_state={st}"
        elif wanted == "not_failed":
            ok = m["level"] != "fail"; reason = f"实际 level={m['level']} status={m['status']}"
    elif key == "bt":
        st = facts.get("bt_task_state")
        if wanted == "opened":
            ok = (st == 2); reason = f"实际 bt_task_state={st}"
        elif wanted == "closed":
            ok = (st == 0); reason = f"实际 bt_task_state={st}"
        elif wanted == "connected":
            ok = bool(facts.get("bt_connected")); reason = f"实际 bt_connected={facts.get('bt_connected')}"
        elif wanted == "unlock_allowed":
            ok = bool(facts.get("bt_unlock_allowed")); reason = f"实际 bt_unlock_allowed={facts.get('bt_unlock_allowed')}"
        elif wanted == "not_connected":
            ok = not bool(facts.get("bt_connected")); reason = f"实际 bt_connected={facts.get('bt_connected')}"
    elif key == "uart":
        if wanted == "open":
            ok = (facts.get("uart_state") == 1); reason = f"实际 uartComm={facts.get('uart_state')}"
    elif key == "tire":
        if wanted == "bound":
            ok = bool(facts.get("tire_bound")); reason = f"实际 tire_bound={facts.get('tire_bound')}"
        elif wanted == "unbound":
            ok = (facts.get("tire_bound") is False); reason = f"实际 tire_bound={facts.get('tire_bound')}"
        elif wanted == "no_alarm":
            ok = (facts.get("tire_alarm") is False); reason = f"实际 tire_alarm={facts.get('tire_alarm')}"
    elif key == "ota":
        st = facts.get("ota_active")
        if wanted == "idle":
            ok = (st is False); reason = f"实际 ota_active={st}"
        elif wanted == "active":
            ok = (st is True); reason = f"实际 ota_active={st}"
    elif key == "file" or key == "file_transfer":
        step = facts.get("file_step")
        if wanted == "idle":
            ok = (step == 0) and not bool(facts.get("file_done")); reason = f"实际 file_step={step}"
        elif wanted == "done":
            ok = bool(facts.get("file_done")); reason = f"实际 file_done={facts.get('file_done')}"
        elif wanted == "active":
            ok = (step in (1, 2, 3)); reason = f"实际 file_step={step}"
        elif wanted == "no_error":
            ok = m["level"] != "fail"; reason = f"实际 level={m['level']} status={m['status']}"
    elif key == "imu":
        if wanted == "calibrated":
            ok = bool(facts.get("imu_calibrated")); reason = f"实际 imu_calibrated={facts.get('imu_calibrated')}"
        elif wanted == "not_failed":
            ok = m["level"] != "fail"; reason = f"实际 level={m['level']} status={m['status']}"
    elif key == "third_party":
        idle = facts.get("third_party_all_idle")
        if wanted == "all_idle":
            ok = (idle is True); reason = f"实际 third_party_all_idle={idle}"
        elif wanted == "bound":
            ok = (idle is False); reason = f"实际 third_party_all_idle={idle}"
    elif key == "bms":
        if wanted == "no_alarm":
            ok = not bool(facts.get("bms_alarm")); reason = f"实际 bms_alarm={facts.get('bms_alarm')}"
    elif key == "voice":
        if wanted == "no_error":
            ok = not bool(facts.get("voice_error")); reason = f"实际 voice_error={facts.get('voice_error')}"
    return ok, reason


def check_expectations(modules: Dict[str, Dict[str, Any]], expects: Sequence[str]) -> List[Dict[str, Any]]:
    results = []
    for spec in expects:
        if "=" not in spec:
            results.append({"spec": spec, "met": False, "message": "期望格式应为 module=value"})
            continue
        key, wanted = spec.split("=", 1)
        key = key.strip()
        if key == "file":
            key = "file_transfer"
        if key not in modules and key == "file_transfer":
            key = "file"
        wanted = wanted.strip()
        if key not in modules:
            results.append({"spec": spec, "met": False, "message": f"未知模块 `{key}`"})
            continue
        m = modules[key]
        if "=" in wanted:
            fact, val = wanted.split("=", 1)
            ok, msg = _module_fact(modules, key, fact, val)
        elif wanted.startswith("level:"):
            ok, msg = _module_fact(modules, key, "level", wanted.split(":", 1)[1])
        else:
            ok, msg = _module_fact(modules, key, "__semantic__", wanted)
        results.append({"spec": spec, "met": ok, "message": msg, "module_status": m["status"], "module_level": m["level"]})
    return results


# ---------------------------------------------------------------------------
# 报告渲染
# ---------------------------------------------------------------------------


def render_text(result: Dict[str, Any]) -> str:
    fi = result["file"]
    out: List[str] = []
    out.append("# QDM562EA CDC 状态判定报告")
    out.append("")
    dur = fi["time_range"].get("duration_seconds")
    out.append(f"- 文件: `{fi['path']}`")
    out.append(f"- 大小: {fi['size']} bytes；编码: {fi['encoding']}；总行数: {fi['total_lines']}（空行 {fi['blank_lines']}，无时间戳 {fi['no_timestamp_lines']}）")
    out.append(f"- 抓包时间: {_fmt_ts_short(fi['time_range']['start'])} → {_fmt_ts_short(fi['time_range']['end'])}" + (f"（约 {_fmt_duration(dur)}）" if dur is not None else ""))
    out.append(f"- 有效打印段: {fi['valid_print_count']}；噪声行: {len(result['noise'])}；未识别行样本: {len(result['unknown'])}")
    pre = result["prelude"]
    if pre["firmware_hint_bt_auth_ver"]:
        out.append(f"- 固件线索: BT auth ver {', '.join(pre['firmware_hint_bt_auth_ver'])}（当前仓库 FW_VERSION={pre['firmware_current_repo']}）")
    if pre["fopen_failed_paths"]:
        out.append("- 启动配置 fopen failed（启动读取失败，固件通常回退默认，不直接判故障）: " + ", ".join(f"{x['path']}×{x['count']}" for x in pre["fopen_failed_paths"]))
    if pre["reset_events"]:
        out.append("- 复位/重置打印线索: " + "; ".join(f"{x[0]} {x[1]} {x[2][:100]}" for x in pre["reset_events"][:4]))
    if pre["task_create_failures"]:
        out.append("- 任务创建失败打印: " + "; ".join(f"{x[0]} {x[2]} code={x[3]}" for x in pre["task_create_failures"][:4]))
    out.append("")
    # 速览表
    out.append("## 状态速览")
    out.append("")
    out.append("| 模块 | 判定 | 关键状态/说明 |")
    out.append("|---|---|---|")
    for row in result["summary"]["rows"]:
        status = row["status"].replace("|", "/")
        detail = row["detail"].replace("|", "/").replace("\n", " ")
        if len(detail) > 150:
            detail = detail[:147] + "..."
        out.append(f"| {row['label']} | **{row['level_cn']}** | {status}；{detail} |")
    out.append("")
    s = result["summary"]
    out.append(f"汇总: 正常/说明 {s['counts'].get('ok',0)+s['counts'].get('info',0)} 个；瞬态/进行中 {s['counts'].get('transient',0)} 个；关注/警告 {s['counts'].get('warn',0)} 个；失败 {s['counts'].get('fail',0)} 个；空闲/未配置 {s['counts'].get('idle',0)} 个；未知 {s['counts'].get('unknown',0)} 个。")
    if s["fail_modules"]:
        out.append(f"- 明确失败/异常: **{', '.join(s['fail_modules'])}**")
    if s["warn_modules"]:
        out.append(f"- 关注/警告: {', '.join(s['warn_modules'])}")
    if s["transient_modules"]:
        out.append(f"- 进行中/瞬态: {', '.join(s['transient_modules'])}")
    out.append("")
    # 期望
    if result.get("expectations"):
        out.append("## 期望核对")
        out.append("")
        for e in result["expectations"]:
            mark = "✅ 满足" if e["met"] else "❌ 不满足"
            out.append(f"- {mark} `{e['spec']}` — {e.get('message','')}")
        out.append("")
    # 详情
    out.append("## 各模块详情")
    out.append("")
    order = result["summary"]["order"]
    labels = result["summary"]["labels"]
    modules = result["modules"]
    for key in order:
        m = modules[key]
        out.append(f"### {labels[key]} — {LEVEL_CN.get(m['level'], m['level'])}：{m['status']}")
        out.append("")
        if m.get("detail"):
            out.append(m["detail"])
            out.append("")
        for n in m.get("notes", []):
            out.append(f"- 说明: {n}")
        if m.get("notes"):
            out.append("")
        ev = m.get("evidence", [])
        if ev:
            out.append("证据:")
            for e in ev[:8]:
                if not e:
                    continue
                out.append(f"- `[{_fmt_ts_short(e.get('ts'))}]` L{e.get('line')}: `{str(e.get('text','')).replace('`','\\`')[:220]}`")
            out.append("")
    # DEBUG 通道
    out.append("## DEBUG/模块前缀通道统计")
    out.append("")
    out.append("| 通道 | 宏/来源 | 默认开关/打开方式 | 本次条数 |")
    out.append("|---|---|---|---|")
    for row in result["debug_channels"]:
        out.append(f"| {row['channel']} | {row['macro']} | {row['default']} | {row['count']} |")
    out.append("")
    out.append("说明: OTA/IAP/COMM/GNSS/LOG/LCC/ODM/BLE_FILE/IMU 等 DEBUG 在 `odm_log_control_init()` 默认未开启，但可在 CDC 口输入对应 `*_DEBUG_ENABLE` 命令动态打开；`BT_DEBUG` 默认开启但当前命令表无 BT 开关。未看到对应前缀打印不代表模块未运行，需先确认 DEBUG 开关或通过 Monitor 周期块判断。")
    out.append("")
    # 原始时间线补充
    extra = result.get("extra_timeline")
    if extra:
        out.append("## 关键事件时间线")
        out.append("")
        for line in extra[:40]:
            out.append(f"- {line}")
        out.append("")
    # 未识别/噪声
    if result["unknown"]:
        out.append("## 未识别行样本（可能为片段/其它调试打印，不臆测）")
        out.append("")
        for u in result["unknown"][:8]:
            e = u["ev"]
            out.append(f"- `[{_fmt_ts_short(e.get('ts'))}]` L{e.get('line')}: `{str(e.get('text',''))[:180].replace('`','\\`')}`")
        out.append("")
    if result["noise"]:
        out.append("## 噪声/控制字符行")
        out.append("")
        for e in result["noise"][:5]:
            out.append(f"- L{e.get('line')}: `{str(e.get('text',''))[:120]}`")
        out.append("")
    out.append("> 结论均为基于 CDC 文本打印的经验规则判定，不是强制作业验收；失败/警告请结合抓包时间范围、DEBUG 开关和硬件复测确认。")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# 额外时间线（给文本报告用）
# ---------------------------------------------------------------------------


def build_extra_timeline(result: Dict[str, Any], analyzer: Analyzer) -> List[str]:
    lines: List[str] = []
    # 合并重要事件，按时序
    events: List[Tuple[Optional[float], Optional[str], int, str]] = []
    for tl in result["modules"]["ecu"]["metrics"].get("timeline", []):
        events.append((None, tl["ts"], tl["line"], f"ECU mode -> {tl['mode']} ({tl['name']})"))
    for tl in result["modules"]["gnss"]["metrics"].get("gnss_state_timeline", []):
        events.append((None, tl["ts"], tl["line"], f"GNSS loc_state -> {tl['state']} ({tl['name']})"))
    for tl in result["modules"]["mqtt"]["metrics"].get("mqtt_state_timeline", []):
        events.append((None, tl["ts"], tl["line"], f"MQTT state -> {tl['state']} ({tl['name']})"))
    for e in analyzer.loc_events:
        if e["type"] in ("open_success", "open_failed", "scan_close_failed", "fix_close_failed", "close_failed", "nmea_output_timeout"):
            events.append((None, e["ts"], e["line"], f"LOC {e['type']}"))
    for e in analyzer.mqtt_events:
        if e["type"] in ("connack", "connect_failed", "connect_success", "register_success", "register_fail_retry", "pub_data_failed", "publish_error", "conn_hw_error", "reset_data_call"):
            extra = f" ret={e.get('ret')}" if e.get("ret") is not None else ""
            events.append((e.get("t"), e["ts"], e["line"], f"MQTT {e['type']}{extra}"))
    for e in analyzer.bt_reboots:
        events.append((None, e["ts"], e["line"], f"BT bt_reboot reason={e['reason']}"))
    for e in analyzer.imu_done:
        events.append((e.get("t"), e["ts"], e["line"], "IMU Dynamic calibration done"))
    for e in analyzer.ota_errors + analyzer.ota_success:
        events.append((None, e.get("ts"), e.get("line"), "OTA/IAP " + e.get("text", "")[:100]))
    for e in analyzer.reset_events:
        events.append((None, e.get("ts"), e.get("line"), "RESET " + e.get("text", "")[:100]))
    # 按 ts 字符串排序（格式可字典序）
    def sort_key(x: Tuple[Optional[float], Optional[str], int, str]) -> Tuple[str, int]:
        return (x[1] or "", x[2] or 0)
    seen = set()
    for _, ts, line, text in sorted(events, key=sort_key):
        k = (ts, line, text)
        if k in seen:
            continue
        seen.add(k)
        lines.append(f"`[{_fmt_ts_short(ts)}]` L{line}: {text}")
    return lines


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def analyze_file(path: str) -> Tuple[Dict[str, Any], Analyzer]:
    a = Analyzer(path)
    res = a.analyze()
    res["extra_timeline"] = build_extra_timeline(res, a)
    return res, a


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="QDM562EA USB CDC 打印状态解析/判定（软件测试辅助）。",
        epilog=EXPECT_HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("paths", nargs="+", help="CDC 抓包文本文件路径（支持多个）。")
    parser.add_argument("--json", action="store_true", help="输出 JSON 而非中文文本报告。")
    parser.add_argument("--expect", action="append", default=[], metavar="MODULE=VALUE", help="期望状态对照，可重复。")
    parser.add_argument("--focus", action="append", default=[], metavar="MODULE", help="仅保留这些模块（仍会解析全部以保证关联字段）。")
    parser.add_argument("--no-timeline", action="store_true", help="文本报告不输出关键事件时间线。")
    parser.add_argument("-o", "--output", metavar="PATH", help="把文本/JSON 结果以 UTF-8 写入文件（避免 PowerShell 重定向生成 UTF-16）。")
    parser.add_argument("--strict", action="store_true", help="存在 fail 模块或未满足期望时返回非0退出码（默认返回0）。")
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    args = parser.parse_args(argv)

    outputs: List[Dict[str, Any]] = []
    any_fail = False
    any_expect_unmet = False
    for path in args.paths:
        try:
            res, _ = analyze_file(path)
        except Exception as exc:
            print(f"ERROR: 无法分析 {path}: {exc}", file=sys.stderr)
            return 2
        if args.expect:
            res["expectations"] = check_expectations(res["modules"], args.expect)
            if any(not e["met"] for e in res["expectations"]):
                any_expect_unmet = True
        if any(m["level"] == "fail" for m in res["modules"].values()):
            any_fail = True
        if args.no_timeline:
            res.pop("extra_timeline", None)
        if args.focus:
            keep = set()
            for f in args.focus:
                keep.add(f)
                if f == "file":
                    keep.add("file_transfer")
                elif f == "file_transfer":
                    keep.add("file")
            res["modules"] = {k: v for k, v in res["modules"].items() if k in keep}
            res["summary"]["rows"] = [r for r in res["summary"]["rows"] if r["key"] in keep]
            res["summary"]["order"] = [k for k in res["summary"]["order"] if k in keep]
        outputs.append(res)
    if args.json:
        rendered = json.dumps(outputs[0] if len(outputs) == 1 else outputs, ensure_ascii=False, indent=2)
    else:
        rendered = "\n".join(render_text(res) for res in outputs)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write(rendered + "\n")
    else:
        try:
            print(rendered)
        except UnicodeEncodeError:
            sys.stdout.buffer.write((rendered + "\n").encode("utf-8", errors="replace"))
    if args.strict and (any_fail or any_expect_unmet):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
