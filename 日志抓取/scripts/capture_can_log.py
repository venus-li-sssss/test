#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""抓 CAN 日志：把 ZLG CAN 卡收到的帧落成 **ZCANPRO 同款** 的 .asc / Excel。

格式和 ZCANPRO 导出的文件逐字对齐，直接用 ZCANPRO 打开或给别人看都行：

ASC（ZCANPRO「保存 → ASC」的格式）::

    date Wed Nov 13 10:15:00 AM 2026
    base hex timestamps absolute
    // version 7.0.0
    0.000000 1 41 Rx d 8 00 00 00 34 00 00 00 34
    0.000800 1 40 Rx d 8 00 00 00 00 00 00 00 00

Excel / CSV（ZCANPRO「导出 → Excel」的格式，GBK 编码，Excel 直接双击不乱码）::

    序号,时间标识,源通道,帧ID,帧类型,帧格式,CAN类型,方向,长度,数据
    0,2026/02/05 14:39:43.722.,CAN1,0x0041,数据帧,标准帧,CAN,Rx,8,00 00 00 34 00 00 00 34

硬件走的是**外置的 zlgcan 文件夹**（跟 exe 放一起的那份，见 zlcan_adapter.py）。
没有这个文件夹只是抓不了 CAN，串口 / RTT / RTK 抓取完全不受影响。

用法::

    python capture_can_log.py --device USBCAN2 --chn 0 --baud 500000 --format asc,csv --sec 30
    python capture_can_log.py --format excel --launch        # 后台常驻抓
    python capture_can_log.py --status / --stop
    python capture_can_log.py --list-devices                 # 看插了什么卡
    python capture_can_log.py --check                        # 只看 ZLCAN 文件夹在不在
    python capture_can_log.py --sim --format asc,csv --sec 3 # 无硬件自检格式

退出码: 0 成功; 2 ZLCAN 文件夹缺失 / 设备打不开; 3 抓到了但一帧都没有; 4 参数错误
"""
import argparse
import datetime
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import zlcan_adapter as zl                            # noqa: E402
from zlcan_adapter import CanBus, ZlcanNotAvailable    # noqa: E402

TASK_NAME = "QPAW_CANCapture"
FORMAT_ALIASES = {
    "asc": "asc",
    "csv": "csv", "excel": "csv", "xls": "csv", "zcanpro": "csv",
    "xlsx": "xlsx", "excelx": "xlsx",
}
DEFAULT_ENC = "gbk"          # ZCANPRO 导出的 CSV 就是 ANSI/GBK，Excel 双击不乱码


def log(msg=""):
    try:
        print(msg, flush=True)
    except UnicodeEncodeError:
        print(msg.encode("gbk", "replace").decode("gbk"), flush=True)


def workspace():
    try:
        import capture_serial_log as csl
        return csl.WORKSPACE
    except Exception:
        d = HERE
        for _ in range(6):
            if os.path.isdir(os.path.join(d, "skills")):
                return d
            p = os.path.dirname(d)
            if p == d:
                break
            d = p
        return os.getcwd()


# ================================================================== 格式输出
def asc_id(f):
    """ZCANPRO/Vector ASCII 的 ID 写法：小写、去前导 0，扩展帧后缀 x。"""
    s = "%x" % int(f["id"])
    if f.get("eff") or int(f["id"]) > 0x7FF:
        s += "x"
    return s


def asc_line(f, chn_index=0):
    data = " ".join("%02x" % b for b in f["data"])
    line = "%.6f %d %s %s d %d" % (f["ts"], chn_index + 1, asc_id(f), f.get("dir", "Rx"), f["dlc"])
    if data:
        line += " " + data
    return line + " "          # ZCANPRO 每行结尾留一个空格，别省


def csv_id(f):
    w = 8 if (f.get("eff") or int(f["id"]) > 0x7FF) else 4
    return "0x%0*X" % (w, int(f["id"]))


def csv_wallclock(f, t0_wall):
    """时间标识：ZCANPRO 写成 2026/02/05 14:39:43.722. —— 毫秒后面还带个点，别“修”掉。"""
    dt = t0_wall + datetime.timedelta(seconds=float(f["ts"]))
    return "%s.%03d." % (dt.strftime("%Y/%m/%d %H:%M:%S"), dt.microsecond // 1000)


CSV_HEADER = ["序号", "时间标识", "源通道", "帧ID", "帧类型", "帧格式",
              "CAN类型", "方向", "长度", "数据"]


def csv_row(f, seq, t0_wall, chn_index=0):
    return [
        str(seq),
        csv_wallclock(f, t0_wall),
        "CAN%d" % (chn_index + 1),
        csv_id(f),
        "远程帧" if f.get("rtr") else "数据帧",
        "扩展帧" if (f.get("eff") or int(f["id"]) > 0x7FF) else "标准帧",
        "CANFD" if f.get("fd") else "CAN",
        f.get("dir", "Rx"),
        str(f["dlc"]),
        " ".join("%02X" % b for b in f["data"]) + (" " if f["data"] else ""),
    ]


class ChannelWriter(object):
    """一路通道的一组文件（asc / csv / xlsx 可同时开）。"""

    def __init__(self, out_dir, alias, chn, formats, encoding=DEFAULT_ENC,
                 max_mb=200, t0_wall=None, t0_ts=None, seq0=0):
        self.out_dir = out_dir
        self.alias = alias
        self.chn = chn
        self.formats = formats
        self.encoding = encoding
        self.max_mb = max_mb
        self.t0_wall = t0_wall or datetime.datetime.now()
        self.t0_ts = t0_ts
        self.seq = seq0
        self.frames = 0
        self.skipped_fd = 0
        self.files = {}
        self._part = 1
        self._fp = {}
        self._wb = None
        self._ws = None
        self._open_all()

    # ---------------- 文件
    def _paths(self):
        stamp = self.t0_wall.strftime("%Y%m%d_%H%M%S")
        suffix = "" if self._part == 1 else "_%d" % self._part
        base = "%s_%s%s" % (self.alias, stamp, suffix)
        return {fmt: os.path.join(self.out_dir, base + "." + fmt) for fmt in self.formats}

    def _open_all(self):
        os.makedirs(self.out_dir, exist_ok=True)
        paths = self._paths()
        self.files = paths
        if "asc" in paths:
            self._fp["asc"] = open(paths["asc"], "w", encoding="utf-8", newline="")
            self._fp["asc"].write("date %s\n" % self.t0_wall.strftime("%a %b %d %I:%M:%S %p %Y"))
            self._fp["asc"].write("base hex timestamps absolute\n")
            self._fp["asc"].write("// version 7.0.0\n")
        if "csv" in paths:
            self._fp["csv"] = open(paths["csv"], "w", encoding=self.encoding,
                                   newline="", errors="replace")
            self._fp["csv"].write(",".join(CSV_HEADER) + "\r\n")
        if "xlsx" in paths:
            try:
                from openpyxl import Workbook
            except ImportError:
                raise RuntimeError("--format xlsx 需要 openpyxl（pip install openpyxl）；"
                                   "不想装就用 csv，ZCANPRO 导出的 Excel 本来就是 csv")
            self._wb = Workbook()
            self._ws = self._wb.active
            self._ws.title = self.alias[:28]
            self._ws.append(CSV_HEADER)
            widths = [8, 24, 9, 10, 8, 8, 9, 6, 6, 40]
            for i, w in enumerate(widths, start=1):
                self._ws.column_dimensions[chr(64 + i) if i <= 26 else "A"].width = w
            self._ws.freeze_panes = "A2"

    def _rotate(self):
        self._close_files(save=True)
        self._part += 1
        self._open_all()

    def _close_files(self, save=True):
        for k, fp in list(self._fp.items()):
            try:
                fp.close()
            except Exception:
                pass
        self._fp.clear()
        if self._wb is not None and save:
            try:
                self._wb.save(self.files["xlsx"])
            except Exception as e:
                log("[warn] 写 xlsx 失败: %s" % e)
        self._wb = None
        self._ws = None

    def _size(self):
        total = 0
        for p in self.files.values():
            try:
                total += os.path.getsize(p)
            except OSError:
                pass
        return total + (self._ws.max_row if self._ws is not None else 0)

    # ---------------- 写帧
    def write(self, f):
        if f.get("fd") and f["dlc"] > 8 and "asc" in self.formats:
            # ASC 经典格式没有 FD 长帧的位置：这类帧只进 csv/xlsx
            self.skipped_fd += 1
            if "csv" not in self.formats and "xlsx" not in self.formats:
                return
        if self.t0_ts is None:
            self.t0_ts = f["ts"]
        if self.max_mb and self._size() > self.max_mb * 1024 * 1024:
            self._rotate()
        if "asc" in self._fp:
            self._fp["asc"].write(asc_line(f, self.chn) + "\n")
        row = csv_row(f, self.seq, self.t0_wall, self.chn)
        if "csv" in self._fp:
            self._fp["csv"].write(",".join(row) + "\r\n")
        if self._ws is not None:
            self._ws.append(row)
        self.seq += 1
        self.frames += 1

    def flush(self):
        for fp in self._fp.values():
            try:
                fp.flush()
            except Exception:
                pass

    def close(self):
        self._close_files(save=True)


# ================================================================== 采集
def build_bus(args):
    bus = CanBus(zlcan_dir=args.zlcan_dir)
    info = bus.open(args.device, args.dev_index)
    chns = [int(c) for c in str(args.chn).replace(" ", "").split(",") if c != ""]
    for c in chns:
        bus.add_channel(c, baud=args.baud, canfd=args.canfd, dbaud=args.dbaud,
                        work_mode=args.work_mode, local_port=args.local_port)
    return bus, info, chns


def parse_ids(text):
    if not text:
        return None
    out = set()
    for seg in text.replace(";", ",").split(","):
        seg = seg.strip().lower().replace("0x", "")
        if seg:
            try:
                out.add(int(seg, 16))
            except ValueError:
                raise ValueError("--id 里的 %r 不是十六进制" % seg)
    return out or None


def capture(args, bus, chns, writers, deadline, status_path=None, started=None):
    """主循环：收帧 → 过滤 → 写文件。返回 (帧数, 过滤掉多少, 各通道统计)。"""
    ids = parse_ids(args.id)
    t_start = started or time.time()
    stat = {c: {"frames": 0, "filtered": 0} for c in chns}
    last_status = 0.0
    while True:
        now = time.time()
        if deadline and now >= deadline:
            break
        frames = bus.read(wait_ms=args.wait_ms)
        for f in frames:
            chn = f["chn"]
            if ids is not None and int(f["id"]) not in ids:
                stat[chn]["filtered"] += 1
                continue
            w = writers.get(chn)
            if w is None:
                continue
            w.write(f)
            stat[chn]["frames"] += 1
        for w in writers.values():
            w.flush()
        if status_path and now - last_status >= 1.0:
            last_status = now
            write_status(status_path, bus, writers, stat, t_start, deadline)
        if not frames:
            time.sleep(args.poll)
    for w in writers.values():
        w.close()
    return stat


def write_status(path, bus, writers, stat, t_start, deadline, state="running"):
    total = sum(s["frames"] for s in stat.values())
    doc = {
        "state": state,
        "pid": os.getpid(),
        "elapsed_sec": round(time.time() - t_start, 1),
        "device": bus.device if bus else "",
        "zlcan_dir": bus.dir if bus else "",
        "totals": {"frames": total,
                   "filtered": sum(s["filtered"] for s in stat.values()),
                   "channels": len(writers)},
        "channels": [
            {"chn": c, "alias": w.alias,
             "frames": stat.get(c, {}).get("frames", 0),
             "filtered": stat.get(c, {}).get("filtered", 0),
             "files": dict(w.files),
             "bytes": sum(_size(p) for p in w.files.values())}
            for c, w in sorted(writers.items())
        ],
        "updated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except Exception:
        pass
    return doc


def _size(p):
    try:
        return os.path.getsize(p)
    except OSError:
        return 0


# ================================================================== 自检（无硬件）
SIM_PATTERN = [
    (0x41, "00 00 00 34 00 00 00 34", 0.0),
    (0x40, "00 00 00 00 00 00 00 00", 0.0008),
    (0x90, "1e 14 3f 40 29 01 00 db", 0.011),
    (0x92, "17 18 00 00 df ff 00 00", 0.0113),
    (0x1CEF1716, "01 02 03 04 05", 0.020),
]


def sim_frames(dur, gap=0.005):
    """生成和真实 QDM551 总线节奏接近的模拟帧，用来验证输出格式。"""
    out = []
    t = 0.0
    i = 0
    while t < dur:
        can_id, data_hex, dt = SIM_PATTERN[i % 5]
        i += 1
        t += max(dt, gap)
        eff = 1 if can_id > 0x7FF else 0
        dlc = len(data_hex.split())
        out.append({"chn": 0, "id": can_id, "eff": eff, "rtr": 0, "fd": 0, "dlc": dlc,
                    "data": bytes(int(b, 16) for b in data_hex.split()),
                    "ts": round(t, 6), "ts_raw": int(t / 1e-4), "dir": "Rx"})
    return out


def run_sim(args, out_dir):
    """无硬件自检：造帧 → 走和真实抓取完全相同的写出路径（含 --id 过滤）。"""
    t0_wall = datetime.datetime.now()
    writers = {0: ChannelWriter(out_dir, args.alias or "CAN1", 0, args.formats,
                                encoding=args.encoding, max_mb=args.max_mb, t0_wall=t0_wall)}
    ids = parse_ids(args.id)
    frames = sim_frames(max(int(args.sec or 3), 1))
    kept = filtered = 0
    for f in frames:
        if ids is not None and int(f["id"]) not in ids:
            filtered += 1
            continue
        writers[0].write(f)
        kept += 1
    writers[0].close()
    return {0: {"frames": kept, "filtered": filtered}}, writers


# ================================================================== 列表 / 体检
def list_devices(args):
    st = zl.status(args.zlcan_dir)
    if not st.get("ok"):
        log("[can] " + st.get("reason", ""))
        return 2
    log("[can] ZLCAN 文件夹: %s（%s）" % (st["dir"], st["bit"]))
    bus = CanBus(zlcan_dir=args.zlcan_dir)
    found, seen_net = [], []
    for name in sorted(bus.types):
        if name == "VIRTUAL" and not args.all_devices:
            continue                      # 虚拟卡永远能“打开”，会误导
        is_net = name in zl.NETWORK_DEVICES
        if is_net and not args.all_devices:
            continue                      # 网络型要 IP/work_mode，默认不探，免得刷一堆假的
        try:
            h = bus.lib.OpenDevice(bus.types[name], args.dev_index, 0)
        except Exception:
            h = 0
        if not h:
            continue
        try:
            info = bus.lib.GetDeviceInf(h)
            online = None
            if is_net:
                try:
                    online = bus.lib.DeviceOnLine(h) == 2      # 2 = 在线
                except Exception:
                    online = None
            desc = ""
            if info:
                desc = " ".join(x for x in [info.hw_type, "sn=%s" % info.serial if info.serial else "",
                                            "fw=%s" % info.fw_version, "can=%d" % info.can_num] if x)
            # USB 卡要有型号或序列号才算真插着；网络卡要 DeviceOnLine 说在线
            real = bool((info and (info.hw_type or info.serial))) if not is_net else bool(online)
            if real:
                log("  ✓ %-20s %s" % (name, desc))
                found.append({"device": name, "info": desc})
            elif is_net:
                seen_net.append(name)
        finally:
            bus.lib.CloseDevice(h)
    if not found:
        log("  ✗ 没找到已插入的 CAN 卡（查：卡插了吗 / 驱动装了吗 / ZCANPRO 是否占着）")
        if seen_net:
            log("    网络型设备（需 IP/work_mode，本机没在线）：%s" % ", ".join(seen_net))
        log("    插好后可先跑 `--device USBCAN2 --sec 5` 试抓；网络卡用 `--all-devices` 探")
        return 3
    log("[can] 共 %d 个设备可用" % len(found))
    return 0


# ================================================================== 常驻（--launch/--status/--stop）
def live_dir_of(args):
    return os.path.abspath(args.live_dir or os.path.join(workspace(), "can_logs", "live"))


def read_status(live):
    p = os.path.join(live, "status.json")
    if not os.path.isfile(p):
        return None
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    return r.returncode == 0, (r.stdout or "") + (r.stderr or "")


def _alive(pid):
    try:
        r = subprocess.run(["tasklist", "/FI", "PID eq %s" % pid],
                           capture_output=True, text=True, errors="replace")
        return str(pid) in (r.stdout or "")
    except Exception:
        return False


def launch(args):
    """用计划任务把抓取进程甩出命令执行器的 job（否则命令一结束就被连带杀掉）。"""
    live = live_dir_of(args)
    os.makedirs(live, exist_ok=True)
    old = read_status(live)
    if old and old.get("pid") and _alive(old["pid"]):
        log("[launch] 停掉已在跑的实例 pid=%s" % old["pid"])
        stop(args)
        time.sleep(1.5)
    _run(["schtasks", "/delete", "/tn", TASK_NAME, "/f"])
    st = os.path.join(live, "status.json")
    if os.path.exists(st):
        try:
            os.remove(st)
        except Exception:
            pass
    argv = [sys.executable, os.path.abspath(__file__),
            "--serve", "--sec", "0",
            "--device", args.device, "--dev-index", str(args.dev_index),
            "--chn", str(args.chn), "--baud", str(args.baud),
            "--format", ",".join(args.formats), "--encoding", args.encoding,
            "--out", live, "--instance", args.instance,
            "--poll", str(args.poll), "--wait-ms", str(args.wait_ms),
            "--max-mb", str(args.max_mb)]
    if args.canfd:
        argv += ["--canfd", "--dbaud", str(args.dbaud)]
    if args.zlcan_dir:
        argv += ["--zlcan-dir", args.zlcan_dir]
    if args.alias:
        argv += ["--alias", args.alias]
    if args.id:
        argv += ["--id", args.id]
    # bat 必须是 GBK：cmd 按 GBK 解析，UTF-8 写的中文路径会变乱码，进程静默起不来
    bat = os.path.join(HERE, "launch_can.bat")
    with open(bat, "w", encoding="gbk", newline="") as f:
        f.write("@echo off\r\n")
        f.write('start "" "%s" %s\r\n' % (argv[0], " ".join('"%s"' % a if " " in a else a
                                                           for a in argv[1:])))
    ok, out = _run(["schtasks", "/create", "/tn", TASK_NAME, "/tr", bat,
                    "/sc", "once", "/st", "23:59", "/f"])
    if not ok:
        log("[launch] schtasks create 失败: %s" % out.strip())
        return None
    ok, out = _run(["schtasks", "/run", "/tn", TASK_NAME])
    if not ok:
        log("[launch] schtasks run 失败: %s" % out.strip())
        return None
    for _ in range(60):
        time.sleep(0.5)
        s = read_status(live)
        if s and s.get("state") == "running":
            return s
    return read_status(live)


def stop(args):
    live = live_dir_of(args)
    s = read_status(live) or {}
    pid = s.get("pid")
    killed = False
    if pid:
        killed, _ = _run(["taskkill", "/PID", str(pid), "/F"])
    _run(["schtasks", "/delete", "/tn", TASK_NAME, "/f"])
    if killed and s:
        # 进程是被 /F 干掉的，自己没机会写收尾状态；这里替它把 status.json 标成 stopped
        s["state"] = "stopped"
        try:
            with open(os.path.join(live, "status.json"), "w", encoding="utf-8") as f:
                json.dump(s, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
    return killed, pid


def format_status(s):
    if not s:
        return "没有常驻 CAN 抓取实例（status.json 不存在）"
    out = ["state=%s  elapsed=%.0fs  帧数=%s  过滤=%s  通道=%s  设备=%s" % (
        s.get("state"), s.get("elapsed_sec") or 0, s.get("totals", {}).get("frames"),
        s.get("totals", {}).get("filtered"), s.get("totals", {}).get("channels"),
        s.get("device"))]
    for c in s.get("channels", []):
        out.append("  %-6s 帧数=%-8s 过滤=%-6s %s" % (
            c.get("alias"), c.get("frames"), c.get("filtered"),
            " ".join(os.path.basename(v) for v in c.get("files", {}).values())))
    return "\n".join(out)


# ================================================================== 汇总
def summarize(out_dir, stat, writers, bus, args, elapsed):
    rows = []
    for c, w in sorted(writers.items()):
        rows.append({"chn": c, "alias": w.alias,
                     "frames": stat.get(c, {}).get("frames", 0),
                     "filtered": stat.get(c, {}).get("filtered", 0),
                     "files": {k: v for k, v in w.files.items()},
                     "bytes": sum(_size(p) for p in w.files.values()),
                     "skipped_fd_asc": w.skipped_fd})
    total = sum(r["frames"] for r in rows)
    out = ["## CAN 抓取结果", ""]
    out.append("设备: %s | ZLCAN: %s | 波特率: %s%s | 用时 %.1fs" % (
        (bus.device if bus else args.device), (bus.dir if bus else ""), args.baud,
        (" FD %s" % args.dbaud) if args.canfd else "", elapsed))
    out.append("")
    out.append("| 通道 | 别名 | 帧数 | 过滤掉 | 字节 | 文件 |")
    out.append("|---|---|---|---|---|---|")
    for r in rows:
        out.append("| CAN%d | %s | %d | %d | %d | %s |" % (
            r["chn"] + 1, r["alias"], r["frames"], r["filtered"], r["bytes"],
            " / ".join(os.path.basename(v) for v in r["files"].values())))
    out.append("")
    out.append("总计: **%d 帧** | 目录 `%s`" % (total, out_dir))
    skipped = sum(r["skipped_fd_asc"] for r in rows)
    if skipped:
        out.append("")
        out.append("> CANFD 长帧（>8 字节）共 %d 帧没写进 ASC —— ASC 经典格式装不下，"
                   "这些帧只在 csv/xlsx 里。" % skipped)
    if total == 0:
        out.append("")
        out.append("### 一帧都没收到，按这个顺序查")
        out.append("1. CAN_H / CAN_L 接线和终端电阻（120Ω）；对端设备有没有在发")
        out.append("2. **波特率和总线不一致** —— QDM551/QDM562 现场常见 500000，试 `--baud 250000` / `1000000`")
        out.append("3. 通道号选错（双通道卡另一路才是你那根线）：`--chn 1`")
        out.append("4. 被 ZCANPRO 占着（同一块卡不能两开），先关掉 ZCANPRO 再抓")
        out.append("5. 设备类型选错：先 `--list-devices` 看实际插的是什么卡")
    md = os.path.join(out_dir, "summary.md")
    with open(md, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    js = os.path.join(out_dir, "summary.json")
    with open(js, "w", encoding="utf-8") as f:
        json.dump({"device": (bus.device if bus else args.device),
                   "zlcan_dir": (bus.dir if bus else ""), "baud": args.baud,
                   "canfd": bool(args.canfd), "formats": args.formats,
                   "elapsed": round(elapsed, 1), "channels": rows,
                   "totals": {"frames": total,
                              "filtered": sum(r["filtered"] for r in rows)},
                   "summary_md": md}, f, ensure_ascii=False, indent=2)
    return "\n".join(out), md, js, rows


# ================================================================== main
def parse_formats(text):
    if not text:
        return ["asc"]
    out = []
    for seg in text.replace(";", ",").split(","):
        s = seg.strip().lower()
        if not s:
            continue
        if s == "both":
            out += ["asc", "csv"]
            continue
        if s not in FORMAT_ALIASES:
            raise ValueError("--format 只认 asc / csv(excel) / xlsx / both，收到 %r" % seg)
        f = FORMAT_ALIASES[s]
        if f not in out:
            out.append(f)
    return out or ["asc"]


def main():
    ap = argparse.ArgumentParser(
        description="抓 CAN 日志，输出 ZCANPRO 同款 .asc / Excel（依赖和 exe 同目录的 zlgcan 文件夹）")
    ap.add_argument("--device", default="USBCAN2", help="设备类型，见 --list-devices（默认 USBCAN2）")
    ap.add_argument("--dev-index", type=int, default=0, help="设备索引（插多块卡时用，默认 0）")
    ap.add_argument("--chn", default="0", help="通道号，可多路：0 或 0,1（默认 0）")
    ap.add_argument("--baud", type=int, default=500000, help="波特率（默认 500000）")
    ap.add_argument("--canfd", action="store_true", help="按 CANFD 抓")
    ap.add_argument("--dbaud", type=int, default=2000000, help="CANFD 数据域波特率（默认 2000000）")
    ap.add_argument("--format", default="asc", help="输出格式：asc / csv(=excel) / xlsx / both，可逗号组合")
    ap.add_argument("--encoding", default=DEFAULT_ENC,
                    help="csv 编码（默认 gbk，和 ZCANPRO 一致；想给别的工具读可用 utf-8-sig）")
    ap.add_argument("--alias", default="", help="文件别名，默认 CAN<通道号+1>")
    ap.add_argument("--id", default="",
                    help="只记这些 ID（十六进制，逗号分隔，如 6FE,6FF）")
    ap.add_argument("--sec", type=int, default=30, help="抓多久（秒）；常驻模式忽略")
    ap.add_argument("--out", default="", help="输出目录，默认 <workspace>/can_logs/<时间戳>")
    ap.add_argument("--zlcan-dir", default="", help="ZLCAN 文件夹路径（默认找和 exe 同级的 zlgcan）")
    ap.add_argument("--max-mb", type=float, default=200,
                    help="单个文件超过多少 MB 就切下一个（0=不切，默认 200）")
    ap.add_argument("--poll", type=float, default=0.01, help="没帧时的轮询间隔（秒）")
    ap.add_argument("--wait-ms", type=int, default=1,
                    help="ZCAN_Receive 等待毫秒（默认 1：不阻塞；0 有硬件上取不到帧的先例）")
    ap.add_argument("--work-mode", type=int, default=1, help="网络型设备工作模式：1=服务器 0=客户端")
    ap.add_argument("--local-port", default="12345", help="网络型设备本地端口")
    ap.add_argument("--check", action="store_true", help="只看 ZLCAN 文件夹在不在")
    ap.add_argument("--list-devices", action="store_true", help="列出已插入的 CAN 卡")
    ap.add_argument("--all-devices", action="store_true",
                    help="连网络型 / 虚拟卡一起探（默认只探 USB/PCI 直插卡）")
    ap.add_argument("--sync-zlcan", action="store_true",
                    help="把找到的 ZLCAN 文件夹复制到工具目录（和 exe 放一起，跟着 exe 分发）")
    ap.add_argument("--sim", action="store_true", help="无硬件自检：造模拟帧验证输出格式")
    ap.add_argument("--launch", action="store_true", help="后台常驻抓（命令结束不退出）")
    ap.add_argument("--serve", action="store_true",
                    help="内部用：常驻抓取本体（无限期 + 每秒写 status.json），由 --launch 拉起")
    ap.add_argument("--status", action="store_true", help="查看常驻实例")
    ap.add_argument("--stop", action="store_true", help="停止常驻实例")
    ap.add_argument("--live-dir", default="", help="常驻日志目录，默认 can_logs/live")
    ap.add_argument("--instance", default="live", help="常驻实例名")
    args = ap.parse_args()

    try:
        args.formats = parse_formats(args.format)
    except ValueError as e:
        log("[args] %s" % e)
        return 4

    # ---------------- 把 ZLCAN 文件夹收进工具目录（跟 exe 放一起，才能跟着 exe 分发）
    if args.sync_zlcan:
        src = zl.find_dir(args.zlcan_dir)
        if not src:
            log("[can] ERROR: 本机没找到 ZLCAN 文件夹，无可复制")
            return 2
        dst = zl.sync_to_tool_dir(src)
        log("[can] ZLCAN 文件夹已复制到 %s（源: %s）" % (dst, src))
        return 0

    # ---------------- 只看 / 只列 / 停 / 状态
    if args.check:
        st = zl.status(args.zlcan_dir)
        log("[can] ZLCAN 文件夹: %s" % (st.get("dir") or "❌ 没找到"))
        if not st.get("ok"):
            log("[can] %s" % st.get("reason"))
            log("[can] 找过这些位置:")
            for p in (st.get("searched") or []):
                log("      %s" % p)
            log("[can] 想指定就加 --zlcan-dir <文件夹> 或设环境变量 ZLCAN_DIR")
            return 2
        log("[can] 位数: %s  设备类型: %d 种（--list-devices 看实际插入的卡）"
            % (st["bit"], len(st["devices"])))
        return 0

    if args.status:
        log(format_status(read_status(live_dir_of(args))))
        return 0

    if args.stop:
        killed, pid = stop(args)
        if killed:
            log("[stop] 已停止常驻抓取 (pid=%s)" % pid)
            return 0
        log("[stop] 没有找到运行中的常驻实例")
        return 3

    try:
        if args.list_devices:
            return list_devices(args)
    except ZlcanNotAvailable as e:
        log("[can] ERROR: %s" % e)
        return 2

    out_dir = os.path.abspath(args.out or os.path.join(
        workspace(), "can_logs", time.strftime("%Y%m%d_%H%M%S")))

    # ---------------- 无硬件自检
    if args.sim:
        os.makedirs(out_dir, exist_ok=True)
        t_start = time.time()
        stat, writers = run_sim(args, out_dir)
        summary, md, js, rows = summarize(out_dir, stat, writers, None, args,
                                          time.time() - t_start)
        log("[sim] 无硬件自检（造数据，只为验证格式）")
        log("")
        log(summary)
        log("")
        log("[out] %s" % md)
        return 0 if any(r["frames"] for r in rows) else 3

    if args.launch:
        s = launch(args)
        if not s:
            log("[launch] 启动失败（先跑 --check 看 ZLCAN 文件夹、--list-devices 看卡）")
            return 2
        log("[launch] 已在后台常驻抓取，目录 %s" % live_dir_of(args))
        log(format_status(s))
        return 0

    # ---------------- 正常抓取
    try:
        bus, info, chns = build_bus(args)
    except ZlcanNotAvailable as e:
        log("[can] ERROR: %s" % e)
        log("[can] 没有 ZLCAN 文件夹只影响 CAN 抓取；串口 / RTT / RTK 用 capture_serial_log.py 照常抓")
        return 2
    except RuntimeError as e:
        log("[can] ERROR: %s" % e)
        return 2

    log("[can] %s | %s | 通道 %s | %s bps%s" % (
        bus.device, bus.dir, chns, args.baud, (" FD %s" % args.dbaud) if args.canfd else ""))
    os.makedirs(out_dir, exist_ok=True)
    t0_wall = datetime.datetime.now()
    writers = {}
    for c in chns:
        writers[c] = ChannelWriter(out_dir, args.alias or ("CAN%d" % (c + 1)), c,
                                   args.formats, encoding=args.encoding,
                                   max_mb=args.max_mb, t0_wall=t0_wall)

    deadline = None if args.serve else (
        time.time() + args.sec if args.sec and args.sec > 0 else None)
    st_path = os.path.join(out_dir, "status.json") if args.serve else None
    t_start = time.time()
    stat = {c: {"frames": 0, "filtered": 0} for c in chns}
    try:
        stat = capture(args, bus, chns, writers, deadline, status_path=st_path, started=t_start)
    except KeyboardInterrupt:
        log("\n[can] 收到 Ctrl+C，收尾")
        stat = {c: {"frames": w.frames, "filtered": 0} for c, w in writers.items()}
        for w in writers.values():
            w.close()
    finally:
        try:
            bus.close()
        except Exception:
            pass
    elapsed = time.time() - t_start
    if st_path:
        write_status(st_path, bus, writers, stat, t_start, None, state="stopped")

    summary, md, js, rows = summarize(out_dir, stat, writers, bus, args, elapsed)
    log("")
    log(summary)
    log("")
    log("[out] %s" % md)
    log("[out] %s" % js)
    return 0 if any(r["frames"] for r in rows) else 3


if __name__ == "__main__":
    sys.exit(main())
