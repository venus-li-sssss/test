#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
com_owner.py — 查 Windows COM 口被哪个进程占用 / 释放 COM 口

用法：
  python com_owner.py                       快速列出本机 COM 口（注册表 SERIALCOMM + PnP 名称），不扫句柄
  python com_owner.py COM21                 查该口被哪个进程占用（会扫描系统句柄，本机实测 ~40 秒）
  python com_owner.py COM21 --json          机器可读 JSON
  python com_owner.py COM21 --probe         额外用 CreateFile 探测能不能打开（默认不探，避免扰动设备）
  python com_owner.py COM21 --kill --yes    结束占用进程（破坏性操作，必须先征得用户同意）
  python com_owner.py --all-owners          每个口都查占用（每个设备名各扫一遍，很慢）
  python com_owner.py --download-handle     重新下载 handle64.exe

原理：
  1. HKLM\\HARDWARE\\DEVICEMAP\\SERIALCOMM 给出 「COM号 -> \\Device\\xxx」 映射；
  2. Sysinternals handle64.exe -a <设备名>  列出持有该设备句柄的进程（handle64 首次用时自动下载）；
  3. 用 PID 反查进程名 / 路径 / 命令行 / 启动时间。

注意：
  * Windows 没有 API 能直接告诉你「谁占了 COM 口」，只能枚举句柄；
  * handle64 单次扫描较慢（本机实测约 40 秒，系统忙时更久），超时默认 600 秒；
  * 非管理员只能看到自己权限范围内的进程（系统/其他用户进程会漏）；
  * 蓝牙串口 CREATE 时报 ERROR_SEM_TIMEOUT(121) 不代表被占用。
"""

import argparse
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
import winreg
from ctypes import wintypes

HANDLE_URL = "https://download.sysinternals.com/files/Handle.zip"
CACHE_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "com-port-owner")
HANDLE_EXE = os.path.join(CACHE_DIR, "handle64.exe")
SCAN_TIMEOUT = 600

# handle64 输出示例：
#   ???? .exe           pid: 14260  type: File           918: \Device\QCUSB_COM25_4
#   CATStudio.exe       pid: 21636  type: File           B88: \Device\QCUSB_COM21_1
LINE_RE = re.compile(
    r"^(?P<name>.*?)\s+pid:\s*(?P<pid>\d+)\s+type:\s*(?P<type>\S+)\s+(?P<h>[0-9A-Fa-f]+):\s*(?P<obj>.*)$"
)

# ---- Win32 ----
_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.OpenProcess.restype = wintypes.HANDLE
_k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_k32.CloseHandle.argtypes = [wintypes.HANDLE]
_k32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)
]
_k32.CreateFileW.restype = wintypes.HANDLE
_k32.CreateFileW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
    wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
]
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


def log(msg=""):
    print(msg, flush=True)


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def com_key(com):
    m = re.search(r"(\d+)", com)
    return (int(m.group(1)) if m else 999999, com)


# ------------------------------------------------------------------ 注册表 COM 映射

def read_serialcomm():
    """返回 [{'com': 'COM17', 'device': '\\Device\\VCP0'}]，按 COM 号排序"""
    ports = []
    try:
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\SERIALCOMM")
    except OSError:
        return ports
    with key:
        i = 0
        while True:
            try:
                dev, com, _ = winreg.EnumValue(key, i)
            except OSError:
                break
            i += 1
            if isinstance(com, str) and re.fullmatch(r"COM\d+", com.strip(), re.I):
                ports.append({"com": com.strip().upper(), "device": str(dev)})
    ports.sort(key=lambda p: com_key(p["com"]))
    return ports


def read_pnp_names():
    """用 Get-PnpDevice 取当前在线串口的友好名：{COM17: {'name':..., 'status':...}}"""
    ps = (
        "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
        "Get-PnpDevice -Class Ports -PresentOnly | "
        "Select-Object Status,FriendlyName,InstanceId | ConvertTo-Json -Compress"
    )
    try:
        p = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                           capture_output=True, timeout=30)
        txt = p.stdout.decode("utf-8", errors="replace").strip()
        if not txt:
            return {}
        data = json.loads(txt)
        if isinstance(data, dict):
            data = [data]
    except Exception:
        return {}
    out = {}
    for it in data:
        name = it.get("FriendlyName") or ""
        m = re.search(r"\((COM\d+)\)", name, re.I)
        if not m:
            iid = it.get("InstanceId") or ""
            m = re.search(r"COM(\d+)", iid, re.I)
            if not m:
                continue
            com = "COM" + m.group(1)
        else:
            com = m.group(1).upper()
        out[com.upper()] = {"name": name, "status": it.get("Status")}
    return out


# ------------------------------------------------------------------ handle64

def _find_handle64(explicit=None):
    for cand in (explicit, os.environ.get("COM_OWNER_HANDLE"), HANDLE_EXE):
        if cand and os.path.isfile(cand):
            return cand
    for n in ("handle64.exe", "handle64a.exe", "handle.exe"):
        p = shutil.which(n)
        if p:
            return p
    return None


def ensure_handle64(explicit=None, force=False):
    """找 handle64.exe；没有就自动从 Sysinternals 下载解压到 %LOCALAPPDATA%\\com-port-owner"""
    if not force:
        found = _find_handle64(explicit)
        if found:
            return found
    os.makedirs(CACHE_DIR, exist_ok=True)
    zpath = os.path.join(CACHE_DIR, "Handle.zip")
    log("[下载] %s -> %s" % (HANDLE_URL, zpath))
    req = urllib.request.Request(HANDLE_URL, headers={"User-Agent": "com-owner/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(zpath, "wb") as f:
        f.write(r.read())
    with zipfile.ZipFile(zpath) as z:
        names = z.namelist()
        pick = "handle64.exe" if "handle64.exe" in names else next(
            (n for n in names if n.lower() == "handle64.exe"), None)
        if not pick:
            raise RuntimeError("Handle.zip 里找不到 handle64.exe：%s" % names)
        with z.open(pick) as src, open(HANDLE_EXE, "wb") as dst:
            shutil.copyfileobj(src, dst)
    os.remove(zpath)
    log("[下载] 完成：%s" % HANDLE_EXE)
    return HANDLE_EXE


def handle_scan(exe, device, timeout=SCAN_TIMEOUT):
    """返回 (hits, meta)。hits = [{'pid': int, 'object': str, 'type': str}]"""
    token = device.rsplit("\\", 1)[-1]
    cmd = [exe, "-accepteula", "-nobanner", "-a", token]
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, timeout=timeout)
    dt = time.time() - t0
    out = p.stdout.decode("mbcs", errors="replace")
    err = p.stderr.decode("mbcs", errors="replace")
    hits = []
    denied = 0
    for line in out.splitlines():
        if "Error opening process" in line or "无法打开进程" in line:
            denied += 1
            continue
        m = LINE_RE.match(line.strip())
        if not m:
            continue
        obj = m.group("obj").strip()
        # 只认完全匹配的设备路径（避免 VCP0 命中 VCP00 之类）
        if obj.lower() == device.lower():
            hits.append({"pid": int(m.group("pid")), "object": obj, "type": m.group("type")})
    meta = {"elapsed": round(dt, 1), "rc": p.returncode, "denied": denied,
            "stderr": err.strip()[:500]}
    # 同 pid 多条句柄去重
    seen, uniq = set(), []
    for h in hits:
        if h["pid"] not in seen:
            seen.add(h["pid"])
            uniq.append(h)
    return uniq, meta


# ------------------------------------------------------------------ 进程信息

def proc_path(pid):
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    h = _k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(32768)
        size = wintypes.DWORD(len(buf))
        if _k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return buf.value
    finally:
        _k32.CloseHandle(h)
    return ""


def ps_process(pid):
    ps = (
        "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
        "$p=Get-CimInstance Win32_Process -Filter 'ProcessId=%d';"
        "if($p){[pscustomobject]@{pid=$p.ProcessId;name=$p.Name;path=$p.ExecutablePath;"
        "cmd=$p.CommandLine;started=$p.CreationDate.ToString('yyyy-MM-dd HH:mm:ss')}|ConvertTo-Json -Compress}"
    ) % pid
    try:
        p = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                           capture_output=True, timeout=30)
        txt = p.stdout.decode("utf-8", errors="replace").strip()
        if txt:
            d = json.loads(txt)
            if isinstance(d, dict):
                return d
    except Exception:
        pass
    return {}


def describe_pid(pid, with_ps=True):
    """with_ps=False 时只用 Win32 API 拿路径，不启动 PowerShell（快）"""
    d = ps_process(pid) if with_ps else {}
    path = d.get("path") or proc_path(pid)
    out = {
        "pid": pid,
        "name": d.get("name") or (os.path.basename(path) if path else "?"),
        "path": path or "",
        "command_line": d.get("cmd") or "",
        "started": d.get("started") or "",
    }
    return out


# ------------------------------------------------------------------ 探测 & 杀进程

def probe_port(com):
    """CreateFile 试开（独占/读写），返回 {'state': ..., 'winerr': ..., 'message': ...}"""
    GENERIC_READ = 0x80000000
    GENERIC_WRITE = 0x40000000
    OPEN_EXISTING = 3
    h = _k32.CreateFileW("\\\\.\\" + com, GENERIC_READ | GENERIC_WRITE, 0, None,
                         OPEN_EXISTING, 0, None)
    if h == _INVALID_HANDLE_VALUE:
        err = ctypes.get_last_error()
        if err in (5, 32, 170):                  # ACCESS_DENIED / SHARING_VIOLATION / BUSY
            state = "BUSY"
        elif err == 121:                         # ERROR_SEM_TIMEOUT（蓝牙串口常见）
            state = "TIMEOUT"
        elif err == 2:                           # FILE_NOT_FOUND
            state = "NOT_FOUND"
        else:
            state = "ERROR"
        return {"state": state, "winerr": err, "message": ctypes.FormatError(err).strip()}
    _k32.CloseHandle(h)
    return {"state": "FREE", "winerr": 0, "message": ""}


def kill_pid(pid, wait=1.0):
    p = subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, timeout=30)
    ok = p.returncode == 0
    if ok and wait:
        time.sleep(wait)
    return ok


# ------------------------------------------------------------------ 输出

def print_port_table(ports, names, probe=False):
    if not ports:
        log("OK: 注册表里没有 COM 口（没有串口设备，或设备未枚举）。")
        return
    log("%-7s %-28s %-34s %s" % ("COM", "设备路径", "名称", "探测"))
    log("-" * 100)
    for pt in ports:
        nm = (names.get(pt["com"]) or {}).get("name", "")
        extra = ""
        if probe:
            pr = probe_port(pt["com"])
            extra = pr["state"] + ("(%d)" % pr["winerr"] if pr["winerr"] else "")
        log("%-7s %-28s %-34s %s" % (pt["com"], pt["device"], nm[:34], extra))
    log("-" * 100)
    log("共 %d 个 COM 口。查某个口被谁占：python com_owner.py COMxx" % len(ports))


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="查 Windows COM 口被哪个进程占用（注册表映射 + Sysinternals handle64）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    ap.add_argument("com", nargs="?", help="COM 口，如 COM21；留空则只列出所有 COM 口")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--probe", action="store_true", help="用 CreateFile 探测端口能否打开（可能扰动设备）")
    ap.add_argument("--all-owners", action="store_true", help="给每个 COM 口都查占用（很慢）")
    ap.add_argument("--kill", action="store_true", help="结束占用该口的进程（破坏性，必须同时带 --yes）")
    ap.add_argument("--yes", action="store_true", help="确认执行 --kill")
    ap.add_argument("--handle-exe", default="", help="指定 handle64.exe 路径")
    ap.add_argument("--download-handle", action="store_true", help="强制重新下载 handle64.exe")
    ap.add_argument("--timeout", type=int, default=SCAN_TIMEOUT, help="handle64 单次扫描超时秒数")
    ap.add_argument("--no-names", action="store_true", help="不调 PowerShell 取 PnP 友好名/进程命令行")
    args = ap.parse_args(argv)

    ports = read_serialcomm()
    names = {} if args.no_names else read_pnp_names()

    # 仅列端口
    if not args.com:
        if not args.all_owners:
            if args.json:
                out = []
                for pt in ports:
                    row = dict(pt, name=(names.get(pt["com"]) or {}).get("name", ""))
                    if args.probe:
                        row["probe"] = probe_port(pt["com"])
                    out.append(row)
                log(json.dumps(out, ensure_ascii=False, indent=2))
            else:
                print_port_table(ports, names, probe=args.probe)
            return 0

    # 选定端口集合（COM 口可能正在枚举/重枚举，缺失时重试 ~10 秒）
    if args.com:
        want = args.com.strip().upper()
        if not want.startswith("COM"):
            want = "COM" + want
        sel = [p for p in ports if p["com"] == want]
        tries = 0
        while not sel and tries < 10:
            tries += 1
            time.sleep(1)
            ports = read_serialcomm()
            sel = [p for p in ports if p["com"] == want]
        if not sel:
            msg = "注册表里没有 %s；当前 COM 口：%s" % (
                want, ", ".join(p["com"] for p in ports) or "(无)")
            if args.json:
                log(json.dumps({"error": msg}, ensure_ascii=False))
            else:
                log("FAILED: " + msg)
            return 2
    else:
        sel = ports

    try:
        handle_exe = ensure_handle64(args.handle_exe or None, force=args.download_handle)
    except Exception as e:
        log("FAILED: 拿不到 handle64.exe：%s（可手动下载 %s，解压到 %s，或用 --handle-exe 指定）"
            % (e, HANDLE_URL, HANDLE_EXE))
        return 3

    if not args.json:
        log("扫描句柄中（handle64，本机实测约 40 秒/次，请稍候）...")

    results = []
    for pt in sel:
        if not args.json:
            log("[scan] %s  %s ..." % (pt["com"], pt["device"]), )
        try:
            hits, meta = handle_scan(handle_exe, pt["device"], timeout=args.timeout)
        except subprocess.TimeoutExpired:
            hits, meta = [], {"elapsed": args.timeout, "rc": -1, "denied": 0,
                              "stderr": "handle64 超时（%ds）" % args.timeout}
        owners = []
        for h in hits:
            owners.append(describe_pid(h["pid"], with_ps=not args.no_names))
        row = {
            "com": pt["com"],
            "device": pt["device"],
            "name": (names.get(pt["com"]) or {}).get("name", ""),
            "owners": owners,
            "scan": meta,
        }
        if args.probe:
            row["probe"] = probe_port(pt["com"])
        results.append(row)

    # ---- --kill
    if args.kill:
        if not args.yes:
            log("FAILED: --kill 会终止进程，需再加 --yes 确认（先跟用户确认要杀哪个）。")
            if not args.json:
                for r in results:
                    for o in r["owners"]:
                        log("  将杀：%s pid=%d  %s" % (r["com"], o["pid"], o["path"]))
            return 4
        killed = []
        for r in results:
            for o in r["owners"]:
                ok = kill_pid(o["pid"])
                killed.append({"com": r["com"], "pid": o["pid"], "name": o["name"], "ok": ok})
        if args.json:
            log(json.dumps({"killed": killed}, ensure_ascii=False, indent=2))
        else:
            for k in killed:
                log(("OK: 已结束 " if k["ok"] else "FAILED: 杀不掉 ")
                    + "%s pid=%d (%s)" % (k["com"], k["pid"], k["name"]))
        return 0 if all(k["ok"] for k in killed) else 5

    # ---- 输出
    if args.json:
        log(json.dumps(results, ensure_ascii=False, indent=2))
        return 0

    for r in results:
        log("")
        log("=" * 78)
        log("%s  %s" % (r["com"], r["device"]))
        if r["name"]:
            log("名称: %s" % r["name"])
        if not r["owners"]:
            log("未发现占用进程（handle64 扫描 %.1fs）" % r["scan"]["elapsed"])
            log("  - 多半是空闲；也可能占用进程属于别的用户/系统，非管理员看不到")
            if r["scan"]["denied"]:
                log("  - handle64 报 %d 个进程打不开（权限不足），建议管理员身份重跑" % r["scan"]["denied"])
            if not is_admin():
                log("  - 当前非管理员，只能看到自己权限范围内的进程")
            if not args.probe:
                log("  - 想确认能不能打开：加 --probe（会试开一次端口，可能扰动设备）")
        else:
            for o in r["owners"]:
                log("占用: %s  pid=%d" % (o["name"], o["pid"]))
                if o["path"]:
                    log("  路径  : %s" % o["path"])
                if o.get("command_line"):
                    log("  命令行: %s" % o["command_line"])
                if o["started"]:
                    log("  启动  : %s" % o["started"])
            log("(handle64 扫描 %.1fs)" % r["scan"]["elapsed"])
        if args.probe:
            pr = r["probe"]
            log("探测: %s%s" % (pr["state"],
                               ("  winerr=%d %s" % (pr["winerr"], pr["message"])) if pr["winerr"] else ""))

    if not is_admin():
        log("")
        log("WARN: 当前不是管理员；系统级/其他用户进程里的占用看不到。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
