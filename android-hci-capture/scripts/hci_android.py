#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""Android 蓝牙 HCI（btsnoop）抓取助手 —— 无 root 也能用。

背景：iOS 侧用 pymobiledevice3 btlogger 实时流 pcapng；Android（user 版、非 root）没有
对等的实时 HCI 通道，只能用系统内置的 HCI snoop 日志（btsnoop 格式）。本脚本负责：
查状态 / 触发导出 / 拉取 / 转 pcapng / 看包数与时间范围 / bugreport 兜底。

子命令：
    status                只读体检：设备、系统属性、snoop 开关状态、可读路径、导出候选
    pull                  触发一次导出（dumpsys bluetooth_manager）并拉取 btsnoop，可选转 pcapng
    watch                 定时重复 pull（压测并行用），大小没变就跳过，Ctrl+C 停止
    bugreport             adb bugreport 兜底：从 zip 里找 btsnoop 并解出
    info FILE             解析 btsnoop：包数、起止时间、方向/类型分布（纯 stdlib，不依赖 Wireshark）

示例：
    python hci_android.py status
    python hci_android.py pull --outdir D:\\QDM562\\hci_android
    python hci_android.py watch --outdir D:\\QDM562\\hci_android --interval 60
    python hci_android.py bugreport --outdir D:\\QDM562\\hci_android
    python hci_android.py info D:\\QDM562\\hci_android\\btsnoop_hci_20261228_1400.log

说明与边界（2026-12-28 在 Xiaomi 23127PN0CC / Android 16 / user 版实测）：
- adb shell 不能 setprop persist.bluetooth.btsnooplogmode（SELinux 拒绝）→ 开关必须在
  手机「设置 → 开发者选项 → 启用蓝牙 HCI 信息收集日志」里点一次（持久，重启不丢）。
- adb shell 读不到 /data/misc/bluetooth/logs（Permission denied）。
- 小米 HyperOS 的 com.android.bluetooth AdapterService.dump() 里带
  /sdcard/btsnoop_hci.log、/sdcard/MIUI/debug_log/common/com.android.bluetooth/btsnoop_hci.log
  两个导出目标（免 root 的关键），但「什么条件下才会真的写出来」尚未实机验证 —— 所以
  pull 找不到文件时会给出 bugreport 兜底提示。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

BTSNOOP_MAGIC = b"btsnoop\x00"
# btsnoop 时间戳：自 0000-01-01 的微秒；减去该常量得到 unix 微秒
BTSNOOP_EPOCH_DELTA = 0x00E03AB44A623800
CANDIDATES = [
    "/sdcard/btsnoop_hci.log",
    "/sdcard/MIUI/debug_log/common/com.android.bluetooth/btsnoop_hci.log",
    "/storage/emulated/0/btsnoop_hci.log",
]
WIRESHARK_DIRS = [r"C:\Program Files\Wireshark", r"C:\Program Files (x86)\Wireshark"]
SNOOP_PROPS = [
    "persist.bluetooth.btsnooplogmode",
    "persist.bluetooth.btsnoopdefaultmode",
    "persist.bluetooth.btsnoopenable",
    "bluetooth.snoop_log_mode",
]


def log(msg: str) -> None:
    print(time.strftime("%Y-%m-%d %H:%M:%S ") + msg, flush=True)


class Adb:
    def __init__(self, serial: str = "", exe: str = "adb"):
        self.exe = exe
        self.serial = serial

    def _base(self) -> list[str]:
        cmd = [self.exe]
        if self.serial:
            cmd += ["-s", self.serial]
        return cmd

    def devices(self) -> list[str]:
        try:
            r = subprocess.run([self.exe, "devices"], capture_output=True, text=True,
                               timeout=15, encoding="utf-8", errors="replace")
        except Exception as e:
            log(f"[adb] devices 失败: {e}")
            return []
        out = []
        for line in r.stdout.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 2 and parts[1] == "device":
                out.append(parts[0])
        return out

    def shell(self, cmd: str, timeout: float = 30) -> tuple[int, str]:
        full = self._base() + ["shell", cmd]
        try:
            r = subprocess.run(full, capture_output=True, text=True, timeout=timeout,
                               encoding="utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            return 124, "(timeout)"
        except Exception as e:
            return 125, f"(error) {e}"
        txt = (r.stdout or "") + (("\n" + r.stderr) if r.stderr else "")
        return r.returncode, txt.strip()

    def getprop(self, name: str) -> str:
        _rc, out = self.shell(f"getprop {name}")
        return out.strip()

    def pull(self, remote: str, local: Path) -> bool:
        local.parent.mkdir(parents=True, exist_ok=True)
        full = self._base() + ["pull", remote, str(local)]
        try:
            r = subprocess.run(full, capture_output=True, text=True, timeout=300,
                               encoding="utf-8", errors="replace")
        except Exception as e:
            log(f"[pull] 失败 {remote}: {e}")
            return False
        if r.returncode != 0:
            log(f"[pull] 失败 {remote}: {(r.stdout or '') + (r.stderr or '')}".strip())
            return False
        return True

    def pick_serial(self) -> str:
        if self.serial:
            return self.serial
        ds = self.devices()
        if not ds:
            return ""
        self.serial = ds[0]
        if len(ds) > 1:
            log(f"[adb] 多台在线 {ds}，用第一台 {self.serial}（要指定就加 --serial）")
        return self.serial


def find_tool(name: str) -> str:
    p = shutil.which(name)
    if p:
        return p
    for d in WIRESHARK_DIRS:
        cand = Path(d) / name
        if cand.exists():
            return str(cand)
    return ""


# ---------------------------------------------------------------- btsnoop 解析
def btsnoop_info(path: Path) -> dict:
    """纯 stdlib 解析 btsnoop：包数、起止时间、方向/类型直方图。"""
    info = {"file": str(path), "size": path.stat().st_size, "ok": False}
    with open(path, "rb") as f:
        head = f.read(8)
        if head != BTSNOOP_MAGIC:
            info["error"] = f"不是 btsnoop（头 {head!r}）"
            return info
        ver, dl = struct.unpack(">II", f.read(8))
        info["version"], info["datalink"] = ver, dl
        n = 0
        dropped = 0
        flags_hist = {}
        first_ts = last_ts = None
        sizes = {}
        while True:
            rec = f.read(24)
            if len(rec) < 24:
                if rec:
                    dropped += 1
                break
            olen, ilen, flags, _fail, ts = struct.unpack(">IIIiQ", rec)
            if ilen > 64 * 1024 * 1024 or ilen < 0:
                dropped += 1
                break
            body = f.read(ilen)
            if len(body) < ilen:
                dropped += 1
                break
            n += 1
            flags_hist[flags & 3] = flags_hist.get(flags & 3, 0) + 1
            sizes[ilen] = sizes.get(ilen, 0) + ilen
            if first_ts is None:
                first_ts = ts
            last_ts = ts
        info["packets"] = n
        info["truncated_records"] = dropped
        info["bytes_total"] = sum(sizes.values())
        # flags bit0: 0=sent(host->ctrl) 1=received ; bit1: 1=CMD/EVT, 0=ACL/SCO
        labels = {0: "sent/data", 1: "recv/data", 2: "sent/cmd-or-evt", 3: "recv/cmd-or-evt"}
        info["flags"] = {labels.get(k, hex(k)): v for k, v in sorted(flags_hist.items())}
        if first_ts is not None and last_ts is not None:
            t0 = datetime.fromtimestamp((first_ts - BTSNOOP_EPOCH_DELTA) / 1e6, timezone.utc)
            t1 = datetime.fromtimestamp((last_ts - BTSNOOP_EPOCH_DELTA) / 1e6, timezone.utc)
            info["first_ts_utc"] = t0.astimezone().isoformat(timespec="milliseconds")
            info["last_ts_utc"] = t1.astimezone().isoformat(timespec="milliseconds")
            info["duration_s"] = round((t1 - t0).total_seconds(), 3)
    info["ok"] = info.get("packets", 0) > 0
    return info


def convert_pcapng(editcap: str, src: Path, dst: Path) -> bool:
    if not editcap:
        log("[conv] 没找到 editcap（Wireshark 自带），跳过转 pcapng；btsnoop 本身可直接用 Wireshark 打开")
        return False
    try:
        r = subprocess.run([editcap, "-F", "pcapng", str(src), str(dst)],
                           capture_output=True, text=True, timeout=300,
                           encoding="utf-8", errors="replace")
    except Exception as e:
        log(f"[conv] 失败: {e}")
        return False
    if r.returncode != 0:
        log(f"[conv] 失败 rc={r.returncode}: {(r.stderr or r.stdout or '').strip()[:300]}")
        return False
    log(f"[conv] {src.name} -> {dst.name}")
    return True


# ---------------------------------------------------------------- status
def cmd_status(ad: Adb) -> int:
    print("=" * 70)
    serial = ad.pick_serial()
    if not serial:
        print("[x] 没有在线的 ADB 设备（adb devices 空 / 未授权）")
        return 1
    print(f"设备          : {serial}")
    for k, label in [("ro.product.model", "型号"), ("ro.product.brand", "品牌"),
                     ("ro.build.version.release", "Android"), ("ro.build.version.sdk", "SDK"),
                     ("ro.build.type", "build type"), ("ro.debuggable", "debuggable")]:
        print(f"{label:<13}: {ad.getprop(k)}")
    print("-" * 70)
    print("snoop 相关属性：")
    for p in SNOOP_PROPS:
        v = ad.getprop(p)
        print(f"  {p} = {v if v else '(空)'}")
    rc, out = ad.shell("dumpsys bluetooth_manager | grep -i -E 'sSnoopLog|SnoopLogger' | head -10")
    print("-" * 70)
    print("蓝牙栈里的 snoop 状态：")
    print("  " + (out.replace("\n", "\n  ") if out else "(读不到，蓝牙服务未起或 dumpsys 失败)"))
    print("-" * 70)
    rc2, out2 = ad.shell("ls -l /data/misc/bluetooth/logs 2>&1 | head -5")
    print(f"  -> {'可读' if 'Permission denied' not in out2 and rc2 == 0 else '不可读（非 root 正常）'}: "
          f"{out2.splitlines()[0] if out2 else ''}")
    print("导出候选路径：")
    found = []
    for c in CANDIDATES:
        rc3, o3 = ad.shell(f"ls -l {c} 2>&1")
        line = (o3 or "").splitlines()[0] if o3 else ""
        if "No such file" in line or "Permission denied" in line or not line:
            print(f"  [ ] {c}  ->  {line or '(空)'}")
        else:
            print(f"  [OK] {c}  ->  {line}")
            found.append(c)
    print("-" * 70)
    enabled = any(v.strip().lower() in ("full", "filtered", "1", "true")
                  for v in (ad.getprop(p) for p in SNOOP_PROPS))
    if found:
        print("结论: 已有可拉取的 btsnoop -> 直接 `pull`")
    elif enabled:
        print("结论: snoop 已开但还没导出 -> `pull` 触发一次；仍没有就走 `bugreport`")
    else:
        print("结论: snoop 未开启。请在手机上 设置 → 开发者选项 → 启用蓝牙 HCI 信息收集日志 → 选启用，")
        print("      然后关/开一次蓝牙（设置是在蓝牙 enable 时被读取的），再跑 status 复核。")
    print("=" * 70)
    return 0


# ---------------------------------------------------------------- pull / watch
def remote_size(ad: Adb, path: str) -> int:
    _rc, out = ad.shell(f"stat -c %s {path} 2>/dev/null")
    try:
        return int(out.strip().splitlines()[-1])
    except Exception:
        return -1


def do_pull(ad: Adb, outdir: Path, tag: str, convert: bool, quiet: bool = False) -> list[Path]:
    saved: list[Path] = []
    if not quiet:
        log("[pull] 触发一次蓝牙 dump（dumpsys bluetooth_manager）…")
    ad.shell("dumpsys bluetooth_manager | wc -l", timeout=60)
    for cand in CANDIDATES:
        size = remote_size(ad, cand)
        if size <= 0:
            continue
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        suffix = f"_{tag}" if tag else ""
        dst = outdir / f"btsnoop_{stamp}{suffix}.log"
        if dst.exists():
            dst = outdir / f"btsnoop_{stamp}{suffix}_{size}.log"
        if not ad.pull(cand, dst):
            continue
        info = btsnoop_info(dst)
        if not info.get("ok"):
            log(f"[pull] {cand} -> {dst.name} 但解析不到报文（{info.get('error', '0 包')}）")
            dst.unlink(missing_ok=True)
            continue
        log(f"[pull] {cand} -> {dst}  {info['packets']} 包 / {info['size']} B / "
            f"{info.get('first_ts_utc')} ~ {info.get('last_ts_utc')}")
        if convert:
            png = dst.with_suffix(".pcapng")
            if convert_pcapng(find_tool("editcap.exe") or find_tool("editcap"), dst, png):
                saved.append(png)
        saved.append(dst)
        if size != remote_size(ad, cand):
            log(f"[pull] 注意：{cand} 在拉取期间还在增长，单次快照不完整；建议 watch 模式")
    if not saved:
        log("[pull] 没有找到可拉取的 btsnoop。检查：① snoop 开关是否已开（status）"
            "② 开完开关是否重开过蓝牙 ③ 这台 ROM 是否只在 MIUI 日志抓取时才导出 -> 试 bugreport")
    return saved


def cmd_pull(ad: Adb, outdir: Path, tag: str, convert: bool) -> int:
    outdir.mkdir(parents=True, exist_ok=True)
    files = do_pull(ad, outdir, tag, convert)
    return 0 if files else 1


def cmd_watch(ad: Adb, outdir: Path, interval: float, max_mb: float, tag: str) -> int:
    outdir.mkdir(parents=True, exist_ok=True)
    log(f"[watch] 每 {interval:.0f}s 拉一次 -> {outdir}（Ctrl+C 停止）；单文件超过 {max_mb:.0f}MB 记一条告警")
    last: dict[str, int] = {}
    editcap = find_tool("editcap.exe") or find_tool("editcap")
    try:
        while True:
            if not ad.pick_serial():
                log("[watch] ADB 设备掉线，等待恢复…")
                time.sleep(min(interval, 10))
                continue
            for cand in CANDIDATES:
                size = remote_size(ad, cand)
                if size <= 0 or last.get(cand) == size:
                    continue
                last[cand] = size
                stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                dst = outdir / f"btsnoop_{stamp}{('_' + tag) if tag else ''}.log"
                if not ad.pull(cand, dst):
                    continue
                info = btsnoop_info(dst)
                log(f"[watch] {cand} -> {dst.name} | {info.get('packets', 0)} 包 | "
                    f"{info.get('size', 0) / 1048576.0:.1f}MB | {info.get('first_ts_utc')} ~ "
                    f"{info.get('last_ts_utc')}")
                if info.get("size", 0) > max_mb * 1048576:
                    log("[watch] 文件偏大，建议缩短 --interval 或及时收尾")
                if editcap:
                    convert_pcapng(editcap, dst, dst.with_suffix(".pcapng"))
            time.sleep(interval)
    except KeyboardInterrupt:
        log("[watch] 收到 Ctrl+C，停止")
    return 0


def cmd_bugreport(ad: Adb, outdir: Path, serial_needed: bool = True) -> int:
    if serial_needed and not ad.pick_serial():
        print("[x] 没有在线设备")
        return 1
    outdir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    zip_path = outdir / f"bugreport_{stamp}.zip"
    log(f"[bugreport] 生成中（手机上会弹「Android 系统报告」通知，通常 1~3 分钟）-> {zip_path}")
    cmd = ad._base() + ["bugreport", str(zip_path)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=1200,
                           encoding="utf-8", errors="replace")
    except Exception as e:
        log(f"[bugreport] 失败: {e}")
        return 1
    if r.returncode != 0:
        log(f"[bugreport] 失败 rc={r.returncode}: {(r.stdout or '') + (r.stderr or '')}".strip())
        return 1
    if not zip_path.exists():
        log("[bugreport] 命令成功但没落盘文件")
        return 1
    hits = []
    try:
        with zipfile.ZipFile(zip_path) as z:
            for n in z.namelist():
                if re.search(r"btsnoop|bluetooth/logs", n, re.I):
                    hits.append(n)
    except Exception as e:
        log(f"[bugreport] 打开 zip 失败: {e}")
        return 1
    if not hits:
        log(f"[bugreport] zip 里没有 btsnoop（说明这台 ROM 的 bugreport 不带蓝牙 HCI 日志，"
            f"或 snoop 未开）。zip 保留在 {zip_path}")
        return 1
    for n in hits:
        with zipfile.ZipFile(zip_path) as z:
            data = z.read(n)
        dst = outdir / (f"btsnoop_{stamp}_" + Path(n).name)
        dst.write_bytes(data)
        info = btsnoop_info(dst)
        log(f"[bugreport] {n} -> {dst} | {info.get('packets', 0)} 包")
    return 0


def cmd_info(paths: list[str]) -> int:
    for p in paths:
        path = Path(p)
        if not path.exists():
            print(f"[x] 不存在: {p}")
            return 1
        print(json.dumps(btsnoop_info(path), ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Android 蓝牙 HCI（btsnoop）抓取助手")
    ap.add_argument("--serial", default="", help="adb 设备序列号（默认取第一台）")
    ap.add_argument("--adb", default="adb", help="adb 可执行文件路径")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="只读体检：snoop 是否开、能不能读到日志")

    p = sub.add_parser("pull", help="触发导出并拉取 btsnoop")
    p.add_argument("--outdir", default="hci_android")
    p.add_argument("--tag", default="", help="文件名后缀，如 round12")
    p.add_argument("--no-convert", action="store_true", help="不转 pcapng")

    p = sub.add_parser("watch", help="定时重复 pull（压测并行）")
    p.add_argument("--outdir", default="hci_android")
    p.add_argument("--tag", default="")
    p.add_argument("--interval", type=float, default=60.0)
    p.add_argument("--max-mb", type=float, default=200.0)

    p = sub.add_parser("bugreport", help="adb bugreport 兜底取 btsnoop")
    p.add_argument("--outdir", default="hci_android")

    p = sub.add_parser("info", help="解析本地 btsnoop")
    p.add_argument("files", nargs="+")

    args = ap.parse_args()
    ad = Adb(args.serial, args.adb)
    if args.cmd == "status":
        return cmd_status(ad)
    if args.cmd == "pull":
        return cmd_pull(ad, Path(args.outdir), args.tag, not args.no_convert)
    if args.cmd == "watch":
        return cmd_watch(ad, Path(args.outdir), args.interval, args.max_mb, args.tag)
    if args.cmd == "bugreport":
        return cmd_bugreport(ad, Path(args.outdir))
    if args.cmd == "info":
        return cmd_info(args.files)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
