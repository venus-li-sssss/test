# -*- coding: utf-8 -*-
"""ZLCAN 适配层 —— 把外置的 zlgcan 文件夹封装成一个干净的对象，抓 CAN 日志只跟它打交道。

为什么不把 ZLG 的 ctypes 代码抄进来：
  外置的 `zlgcan` 文件夹（`zlgcan_init.py` + `zlgcan_x64/` + `zlgcan_x86/` + `kerneldlls/`）
  是跟着 exe 一起发出去的那一份，官方升级只换文件夹、不用改 skill。
  本文件只做三件事：**找到它** → **import 它** → **把设备和帧包成本 skill 自己的对象**。
  所以上层（capture_can_log.py）不 import ctypes、不认识任何 ZCAN 结构体。

⚠️ 没有这个文件夹 = **只是不能抓 CAN**，串口 / RTT / RTK 抓取完全不受影响
   （capture_serial_log.py 不 import 本文件）。

用法::

    bus = CanBus()                       # 自动找 zlgcan 文件夹
    bus.open(device="USBCAN2")           # 打开设备
    bus.add_channel(0, baud=500000)      # 起一路 500k
    for f in bus.read():                 # f 是普通 dict
        print(f["id"], f["data"].hex())
    bus.close()

帧 dict 字段：
    chn    通道号（0 基，和设备一致）
    id     帧 ID（int，已去掉 eff 标志位）
    eff    1=扩展帧 0=标准帧
    rtr    1=远程帧 0=数据帧
    fd     1=CANFD 0=经典 CAN
    dlc    数据长度（FD 帧是真实字节数）
    data   bytes
    ts     相对第一帧的秒数（6 位小数，和 ZCANPRO 的 ASC 一致）
    ts_raw 硬件原始时间戳（0.1ms 为单位）
    dir    "Rx" / "Tx"
"""
import importlib.util
import io
import os
import sys
import time
from contextlib import redirect_stdout

ADAPTER_VERSION = "1.0"

# 跟 exe 放一起的文件夹名（允许改，用 --zlcan-dir / ZLCAN_DIR 覆盖）
FOLDER_NAME = "zlgcan"

# 设备类型名 -> zlgcan_init 里的常量名后缀（名字习惯和 ZCANPRO 下拉一致）
DEVICE_ALIASES = {
    "USBCAN1": "ZCAN_USBCAN1",
    "USBCAN2": "ZCAN_USBCAN2",
    "CANLITE": "ZCAN_CANLITE",
    "CANETTCP": "ZCAN_CANETTCP",
    "CANETUDP": "ZCAN_CANETUDP",
    "USBCAN_E_U": "ZCAN_USBCAN_E_U",
    "USBCAN_2E_U": "ZCAN_USBCAN_2E_U",
    "USBCAN_4E_U": "ZCAN_USBCAN_4E_U",
    "USBCAN_8E_U": "ZCAN_USBCAN_8E_U",
    "CANDTU_100UR": "ZCAN_CANDTU_100UR",
    "CANDTU_200UR": "ZCAN_CANDTU_200UR",
    "CANDTU_NET": "ZCAN_CANDTU_NET",
    "CANDTU_NET_400": "ZCAN_CANDTU_NET_400",
    "USBCANFD_100U": "ZCAN_USBCANFD_100U",
    "USBCANFD_200U": "ZCAN_USBCANFD_200U",
    "USBCANFD_MINI": "ZCAN_USBCANFD_MINI",
    "USBCANFD_400U": "ZCAN_USBCANFD_400U",
    "USBCANFD_800U": "ZCAN_USBCANFD_800U",
    "CANFDNET_200U_TCP": "ZCAN_CANFDNET_200U_TCP",
    "CANFDNET_200U_UDP": "ZCAN_CANFDNET_200U_UDP",
    "CANFDNET_400U_TCP": "ZCAN_CANFDNET_400U_TCP",
    "CANFDNET_400U_UDP": "ZCAN_CANFDNET_400U_UDP",
    "CANFDNET_800U_TCP": "ZCAN_CANFDNET_800U_TCP",
    "CANFDNET_800U_UDP": "ZCAN_CANFDNET_800U_UDP",
    "PCIE_CANFD_100U": "ZCAN_PCIE_CANFD_100U",
    "PCIE_CANFD_200U": "ZCAN_PCIE_CANFD_200U",
    "PCIE_CANFD_400U": "ZCAN_PCIE_CANFD_400U",
    "VIRTUAL": "ZCAN_VIRTUAL_DEVICE",
}

# 网络型设备（要先配 work_mode/local_port，起来后等 3 秒）
NETWORK_DEVICES = {
    "CANETTCP", "CANETUDP", "CANDTU_100UR", "CANDTU_NET", "CANDTU_NET_400",
    "CANFDNET_200U_TCP", "CANFDNET_200U_UDP", "CANFDNET_400U_TCP",
    "CANFDNET_400U_UDP", "CANFDNET_800U_TCP", "CANFDNET_800U_UDP",
}

# ZCANPRO 波特率下拉里常见的档位（CANFD 的仲裁域也用它）
BAUD_RATES = [1000000, 800000, 500000, 250000, 125000, 100000, 50000, 20000, 10000]
FD_DATA_RATES = [5000000, 4000000, 2000000, 1000000, 500000]

# 经典 CAN 硬件时间戳单位：0.1ms（ZCANPRO 的 ASC 也是这个精度，见 0.000800 这种间隔）
TS_UNIT_CAN = 0.0001
TS_UNIT_FD = 0.0001


class ZlcanNotAvailable(RuntimeError):
    """zlgcan 文件夹不存在 / 位数不匹配 —— 只是抓不了 CAN，别的功能照常。"""


# ---------------------------------------------------------------- 找文件夹
def _bit():
    return "x64" if sys.maxsize > 2 ** 32 else "x86"


def _dir_ok(d):
    """一个合法的 ZLCAN 文件夹：有 zlgcan_init.py + 对应位数的 dll + kerneldlls。"""
    if not d or not os.path.isdir(d):
        return False
    if not os.path.isfile(os.path.join(d, "zlgcan_init.py")):
        return False
    sub = os.path.join(d, "zlgcan_" + _bit())
    return (os.path.isfile(os.path.join(sub, "zlgcan.dll"))
            and os.path.isdir(os.path.join(sub, "kerneldlls")))


def _tool_dirs():
    """和 exe 同级的目录（工具目录），脚本自己的 assets 目录也认。"""
    out = []
    try:                                  # 复用串口抓取的「工具目录」判定，别维护第二套
        import capture_serial_log as csl
        out.append(csl.TOOL_DIR)
        out.append(csl.FALLBACK_TOOL_DIR)
        out.append(os.path.join(csl.WORKSPACE, "串口日志抓取"))
    except Exception:
        out.append(r"C:\QuecAgentTools\串口日志抓取")
    here = os.path.dirname(os.path.abspath(__file__))
    out.append(os.path.join(here, "..", "assets"))
    out.append(os.path.join(here, ".."))
    return [os.path.abspath(p) for p in out]


def tool_dir():
    """和 exe 放一起的那个目录（复用串口抓取的判定，别维护第二套）。"""
    try:
        import capture_serial_log as csl
        return csl.TOOL_DIR
    except Exception:
        return r"C:\QuecAgentTools\串口日志抓取"


def sync_to_tool_dir(src):
    """把外置的 ZLCAN 文件夹复制到 <工具目录>/zlgcan —— 这样才能跟着 exe 一起发出去。"""
    import shutil

    dst = os.path.join(tool_dir(), FOLDER_NAME)
    if os.path.abspath(src) == os.path.abspath(dst):
        return dst
    os.makedirs(dst, exist_ok=True)
    init_py = os.path.join(src, "zlgcan_init.py")
    if os.path.isfile(init_py):
        shutil.copy2(init_py, os.path.join(dst, "zlgcan_init.py"))
    for bit in ("x64", "x86"):
        sub = os.path.join(src, "zlgcan_" + bit)
        if os.path.isdir(sub):
            shutil.copytree(sub, os.path.join(dst, "zlgcan_" + bit), dirs_exist_ok=True)
    return dst if _dir_ok(dst) else src


def find_dir(extra=None):
    """按顺序找 ZLCAN 文件夹，返回路径或 None。

    顺序：--zlcan-dir → $ZLCAN_DIR → <工具目录>/zlgcan → C:\\QuecAgentTools\\串口日志抓取\\zlgcan
          → 脚本同级 / assets → 本机项目里的 zlgcan 副本（仅本机开发方便，不在分发版里）
    """
    cands = [extra, os.environ.get("ZLCAN_DIR")]
    for base in _tool_dirs():
        cands.append(os.path.join(base, FOLDER_NAME))
    cands += [
        r"D:\work\551\脚本\自动化测试\V06\zlgcan",
        r"D:\work\551\脚本\自动化测试\V07\zlgcan",
        r"D:\work\551\脚本\自动化测试\V06\zlgcan_旧库",
    ]
    seen = set()
    for c in cands:
        if not c:
            continue
        p = os.path.abspath(os.path.expanduser(c))
        if p in seen:
            continue
        seen.add(p)
        if _dir_ok(p):
            return p
    return None


def status(extra=None):
    """给 --check / --list-devices 用的体检信息（不抛异常）。"""
    d = find_dir(extra)
    if not d:
        return {
            "ok": False,
            "bit": _bit(),
            "searched": [os.path.join(b, FOLDER_NAME) for b in _tool_dirs()],
            "reason": "没找到 ZLCAN 文件夹（%s）。没有它只是抓不了 CAN 日志，串口/RTT/RTK 照常。"
                      % ("zlgcan_init.py + zlgcan_%s/zlgcan.dll + kerneldlls" % _bit()),
        }
    mod = _load(d)
    types = _device_types(mod)
    return {"ok": True, "bit": _bit(), "dir": d,
            "dll": os.path.join(d, "zlgcan_" + _bit(), "zlgcan.dll"),
            "devices": sorted(types), "reason": ""}


# ---------------------------------------------------------------- import 它
_CACHE = {}


def _load(dir_path):
    """把一个外置文件夹里的 zlgcan_init.py 当成模块载进来（按路径，互不干扰）。"""
    dir_path = os.path.abspath(dir_path)
    if dir_path in _CACHE:
        return _CACHE[dir_path]
    if not _dir_ok(dir_path):
        raise ZlcanNotAvailable(
            "ZLCAN 文件夹不可用: %s（需要 zlgcan_init.py + zlgcan_%s/zlgcan.dll + kerneldlls）"
            % (dir_path, _bit()))
    init_py = os.path.join(dir_path, "zlgcan_init.py")
    name = "zlcan_ext_%d" % abs(hash(dir_path))
    spec = importlib.util.spec_from_file_location(name, init_py)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    # zlgcan_init.py 载入 dll 时会 print("64 - bit Python")，别把日志搅乱
    with redirect_stdout(io.StringIO()):
        spec.loader.exec_module(mod)
    _CACHE[dir_path] = mod
    return mod


def _device_types(mod):
    """{名字: c_uint 设备类型}，从 zlgcan_init 的常量里自动收集。"""
    out = {}
    for alias, const in DEVICE_ALIASES.items():
        v = getattr(mod, const, None)
        if v is not None:
            out[alias] = v
    return out


# ---------------------------------------------------------------- 主对象
class CanBus(object):
    """一台 ZLG CAN 卡（可挂多路通道）。所有 ctypes 细节都烂在 _load 出来的模块里。"""

    def __init__(self, zlcan_dir=None, ts_unit=None):
        d = zlcan_dir or find_dir()
        if not d:
            raise ZlcanNotAvailable(status(zlcan_dir).get("reason"))
        self.dir = d
        self._m = _load(d)
        self.types = _device_types(self._m)
        with redirect_stdout(io.StringIO()):
            self.lib = self._m.ZCAN()
        self.dev_handle = 0
        self.device = None
        self.channels = {}            # chn -> chn_handle
        self.fd_channels = set()      # 只有按 CANFD 起的通道才取 FD 缓冲（见 read()）
        self.info = {}
        self.ts_unit = ts_unit or TS_UNIT_CAN
        self._t0 = None

    # ---------------- 设备
    def open(self, device="USBCAN2", dev_index=0):
        """打开设备。device 可写名字（USBCAN2）或数字（4）。"""
        if isinstance(device, str):
            key = device.strip().upper().replace("-", "_").replace(" ", "")
            if key not in self.types:
                raise ZlcanNotAvailable("不认识的设备类型 %r，可选：%s"
                                        % (device, ", ".join(sorted(self.types))))
            dtype = self.types[key]
            self.device = key
        else:
            dtype = device
            self.device = next((k for k, v in self.types.items()
                                if int(getattr(v, "value", v)) == int(device)), str(device))
        self.dev_handle = self.lib.OpenDevice(dtype, int(dev_index), 0)
        if not self.dev_handle:
            raise ZlcanNotAvailable(
                "打开设备失败（%s index=%s）：① CAN 卡没插或驱动没装 ② 被 ZCANPRO 等软件占用 "
                "③ 设备类型选错（--device）" % (self.device, dev_index))
        self.info = self.lib.GetDeviceInf(self.dev_handle)
        return self.describe()

    def describe(self):
        """设备信息（普通 dict，调用方不需要认识 ZCAN_DEVICE_INFO）。"""
        i = self.info
        if isinstance(i, (tuple, list)) and i:
            i = i[0]
        if isinstance(i, dict):
            return i
        if i is None:
            return {"device": self.device, "can_num": 0}
        return {"device": self.device, "hw_type": i.hw_type, "sn": i.serial,
                "fw": i.fw_version, "can_num": i.can_num}

    @property
    def is_network(self):
        return self.device in NETWORK_DEVICES

    # ---------------- 通道
    def add_channel(self, chn, baud=500000, canfd=False, dbaud=2000000,
                    work_mode=1, local_port="12345"):
        """起一路通道：写波特率 → InitCAN → StartCAN（网络设备还要先配 work_mode/port）。"""
        if not self.dev_handle:
            raise RuntimeError("还没 open() 设备")
        if self.is_network:
            self.lib.ZCAN_SetValue(self.dev_handle, "0/work_mode",
                                   str(work_mode).encode("utf-8"))
            self.lib.ZCAN_SetValue(self.dev_handle, "0/local_port",
                                   str(local_port).encode("utf-8"))
        else:
            key = "%d/%s" % (chn, "abit_baud_rate" if canfd else "baud_rate")
            self.lib.ZCAN_SetValue(self.dev_handle, key, str(int(baud)).encode("utf-8"))
            if canfd:
                self.lib.ZCAN_SetValue(self.dev_handle, "%d/dbit_baud_rate" % chn,
                                       str(int(dbaud)).encode("utf-8"))
        cfg = self._m.ZCAN_CHANNEL_INIT_CONFIG()
        ch = self.lib.InitCAN(self.dev_handle, int(chn), cfg)
        if not ch:
            raise RuntimeError("InitCAN 失败（通道 %d）" % chn)
        if not self.lib.StartCAN(ch):
            raise RuntimeError("StartCAN 失败（通道 %d）：端口被占用或波特率不被支持" % chn)
        self.channels[chn] = ch
        if canfd:
            self.fd_channels.add(chn)
            self.ts_unit = TS_UNIT_FD
        else:
            self.ts_unit = TS_UNIT_CAN
        if self.is_network:
            time.sleep(3)
        return ch

    # ---------------- 收帧
    def read(self, chns=None, maxn=8192, wait_ms=1):
        """把当前缓冲区里的帧全部取出来，返回帧 dict 列表（按到达顺序）。

        ⚠️ 只对**按 CANFD 起的通道**调 ReceiveFD：在经典 CAN 通道上调 ZCAN_ReceiveFD
           会直接把进程打崩（实测 0xC0000409 STATUS_STACK_BUFFER_OVERRUN）。
        """
        out = []
        for chn in (chns if chns is not None else sorted(self.channels)):
            h = self.channels.get(chn)
            if not h:
                continue
            out.extend(self._drain_can(chn, h, maxn, wait_ms))
            if chn in self.fd_channels:
                out.extend(self._drain_fd(chn, h, maxn, wait_ms))
        return out

    def _drain_can(self, chn, h, maxn, wait_ms):
        n = self.lib.GetReceiveNum(h, self._m.ZCAN_TYPE_CAN)
        if not n:
            return []
        n = min(int(n), maxn)
        msgs, got = self.lib.Receive(h, n, wait_ms)
        out = []
        for i in range(int(got)):
            fr = msgs[i].frame
            ts = int(msgs[i].timestamp)
            out.append({
                "chn": chn, "id": int(fr.can_id) & 0x1FFFFFFF,
                "eff": int(fr.eff), "rtr": int(fr.rtr), "fd": 0,
                "dlc": int(fr.can_dlc),
                "data": bytes(bytearray(fr.data[:int(fr.can_dlc)])),
                "ts_raw": ts, "ts": self._rel(ts), "dir": "Rx",
            })
        return out

    def _drain_fd(self, chn, h, maxn, wait_ms):
        n = self.lib.GetReceiveNum(h, self._m.ZCAN_TYPE_CANFD)
        if not n:
            return []
        n = min(int(n), maxn)
        msgs, got = self.lib.ReceiveFD(h, n, wait_ms)
        out = []
        for i in range(int(got)):
            fr = msgs[i].frame
            ts = int(msgs[i].timestamp)
            ln = min(int(fr.len), 64)
            out.append({
                "chn": chn, "id": int(fr.can_id) & 0x1FFFFFFF,
                "eff": int(fr.eff), "rtr": int(fr.rtr), "fd": 1,
                "dlc": ln,
                "data": bytes(bytearray(fr.data[:ln])),
                "ts_raw": ts, "ts": self._rel(ts), "dir": "Rx",
            })
        return out

    def _rel(self, ts_raw):
        if self._t0 is None:
            self._t0 = ts_raw
        return round((ts_raw - self._t0) * self.ts_unit, 6)

    # ---------------- 发帧（可选，抓日志一般不用）
    def send(self, chn, can_id, data=b"", eff=1, rtr=0, fd=False):
        h = self.channels.get(chn)
        if not h:
            raise RuntimeError("通道 %d 没起" % chn)
        data = bytes(data)
        if fd:
            msgs = (self._m.ZCAN_TransmitFD_Data * 1)()
            msgs[0].transmit_type = 0
            msgs[0].frame.eff = eff
            msgs[0].frame.rtr = rtr
            msgs[0].frame.can_id = int(can_id)
            msgs[0].frame.len = len(data)
            for j, b in enumerate(data):
                msgs[0].frame.data[j] = b
            return self.lib.TransmitFD(h, msgs, 1)
        msgs = (self._m.ZCAN_Transmit_Data * 1)()
        msgs[0].transmit_type = 0
        msgs[0].frame.eff = eff
        msgs[0].frame.rtr = rtr
        msgs[0].frame.can_id = int(can_id)
        msgs[0].frame.can_dlc = len(data)
        for j, b in enumerate(data):
            msgs[0].frame.data[j] = b
        return self.lib.Transmit(h, msgs, 1)

    # ---------------- 收尾
    def close(self):
        for h in list(self.channels.values()):
            try:
                self.lib.ResetCAN(h)
            except Exception:
                pass
        self.channels.clear()
        if self.dev_handle:
            try:
                self.lib.CloseDevice(self.dev_handle)
            except Exception:
                pass
            self.dev_handle = 0

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


if __name__ == "__main__":
    import json
    print(json.dumps(status(), ensure_ascii=False, indent=2))
