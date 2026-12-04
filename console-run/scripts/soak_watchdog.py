#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""soak_watchdog.py —— 长稳挂测看门狗（配合 console_run.py / schtasks 使用）

作用：每 N 分钟检查一次「被挂测的脚本还在不在、还在不在干活」，掉了就重启、卡死就杀掉重来。
它本身由计划任务（每 10 分钟）拉起，不受 AI 会话回收影响。

判活两条：
  1) 进程：按命令行关键字匹配（默认 python.exe），命不中 = 掉了 → schtasks /run <任务>
  2) 干活：业务产物（如 statistic_log_*.xlsx / 日志）的 mtime，超过 --stale-min 没更新 = 卡死
           → 杀掉进程（含 --kill-exe 指定的界面进程）→ schtasks /run <任务>

用法（先手动跑一次确认输出正常，再登记计划任务）：
  python soak_watchdog.py --task QDM559_Pressure --match "QDM559上位机升级_V2.5.py" \
      --artifact "D:\\QDM559\\上位机升级压测\\statistic_log_*.xlsx" --stale-min 20 \
      --kill-exe SerialTool.exe --log "D:\\QDM559\\上位机升级压测\\runlog\\watchdog.log"

登记计划任务（每 10 分钟、交互式、不限时）：
  schtasks /create /tn "QDM559_Watchdog" /tr "python D:\\...\\soak_watchdog.py --task QDM559_Pressure ..." \
      /sc minute /mo 10 /it /f

退出码：0 心跳正常 / 10 已重启 / 11 重启失败 / 12 参数错误
"""

import argparse
import glob
import os
import subprocess
import sys
import time

try:
    import psutil
except ImportError:  # 允许没装 psutil 时退化为 wmic/CIM 之外的简单实现
    psutil = None


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


class Logger(object):
    def __init__(self, path):
        self.path = path
        if path:
            d = os.path.dirname(path)
            if d and not os.path.isdir(d):
                os.makedirs(d)
    def __call__(self, msg):
        line = "[%s] %s" % (now(), msg)
        print(line)
        if self.path:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(line + "\n")


def find_procs(match, proc_name="python.exe"):
    """按命令行关键字找进程，返回 [(pid, cmdline)]。自动排除看门狗自身与父进程。"""
    out = []
    self_pids = {os.getpid(), os.getppid()}
    if psutil is not None:
        for p in psutil.process_iter(["pid", "name", "cmdline"]):
            try:
                name = (p.info.get("name") or "").lower()
                if proc_name and name != proc_name.lower():
                    continue
                cmd = " ".join(p.info.get("cmdline") or [])
                if match in cmd and p.info["pid"] not in self_pids:
                    out.append((p.info["pid"], cmd))
            except Exception:
                continue
        return out
    # 无 psutil：用 PowerShell 兜底
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='%s'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { \"$($_.ProcessId)`t$($_.CommandLine)\" }" % (proc_name, match))
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                           capture_output=True, text=True, timeout=60)
        for ln in (r.stdout or "").splitlines():
            if "\t" in ln:
                pid, cmd = ln.split("\t", 1)
                if int(pid) not in self_pids:
                    out.append((int(pid), cmd))
    except Exception:
        pass
    return out


def artifact_age_min(patterns):
    newest = None
    for pat in patterns:
        for f in glob.glob(pat):
            try:
                m = os.path.getmtime(f)
            except OSError:
                continue
            if newest is None or m > newest:
                newest = m
    if newest is None:
        return None
    return (time.time() - newest) / 60.0


def kill(pid):
    try:
        if psutil is not None:
            psutil.Process(pid).kill()
        else:
            subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True, timeout=30)
        return True
    except Exception:
        return False


def kill_exe(names):
    done = []
    for n in names:
        r = subprocess.run(["taskkill", "/F", "/IM", n, "/T"], capture_output=True, text=True, timeout=60)
        done.append("%s:%s" % (n, (r.stdout or r.stderr or "").strip().splitlines()[:1]))
    return done


def run_task(task):
    r = subprocess.run(["schtasks", "/run", "/tn", task], capture_output=True, text=True, timeout=60)
    return (r.returncode == 0), (r.stdout or r.stderr or "").strip()


def main():
    ap = argparse.ArgumentParser(description="长稳挂测看门狗")
    ap.add_argument("--task", required=True, help="要拉起的计划任务名（如 QDM559_Pressure）")
    ap.add_argument("--match", required=True, help="脚本命令行关键字（含脚本文件名即可）")
    ap.add_argument("--proc", default="python.exe", help="进程映像名，默认 python.exe")
    ap.add_argument("--artifact", action="append", default=[], help="业务产物 glob，可重复传；用来判卡死")
    ap.add_argument("--stale-min", type=float, default=20, help="产物多久没更新判卡死，默认 20 分钟")
    ap.add_argument("--kill-exe", action="append", default=[], help="卡死时一并杀掉的界面进程名，可重复传")
    ap.add_argument("--wait", type=int, default=20, help="拉起后等待秒数再复检，默认 20")
    ap.add_argument("--log", default="", help="看门狗自己的日志文件")
    a = ap.parse_args()

    log = Logger(a.log)
    procs = find_procs(a.match, a.proc)

    # 1) 不在跑 → 拉起
    if not procs:
        log("主脚本不在运行，尝试拉起 task=%s" % a.task)
        ok, msg = run_task(a.task)
        if not ok:
            log("schtasks 拉起失败: %s" % msg)
            return 11
        time.sleep(a.wait)
        procs = find_procs(a.match, a.proc)
        if procs:
            log("已拉起, PID=%s" % ",".join(str(p[0]) for p in procs))
            return 10
        log("拉起后仍未找到进程，需人工检查（可能界面弹不出来/任务被策略拦）")
        return 11

    # 2) 在跑 → 看是否在干活
    if a.artifact:
        age = artifact_age_min(a.artifact)
        if age is None:
            log("心跳正常, PID=%s, 暂无产物文件（首轮尚未落盘）" % ",".join(str(p[0]) for p in procs))
            return 0
        if age > a.stale_min:
            log("产物已 %.0f 分钟未更新（阈值 %.0f），判卡死，杀掉重来" % (age, a.stale_min))
            for pid, _ in procs:
                log("kill pid=%s -> %s" % (pid, "ok" if kill(pid) else "失败"))
            if a.kill_exe:
                for line in kill_exe(a.kill_exe):
                    log("kill-exe %s" % line)
            time.sleep(5)
            ok, msg = run_task(a.task)
            log("重启 task=%s -> %s %s" % (a.task, "ok" if ok else "失败", msg))
            return 10 if ok else 11
        log("心跳正常, PID=%s, 产物静默 %.1f 分钟" % (",".join(str(p[0]) for p in procs), age))
        return 0

    log("心跳正常, PID=%s（未配置 --artifact，未做卡死判定）" % ",".join(str(p[0]) for p in procs))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(0)
