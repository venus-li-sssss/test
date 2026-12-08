#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""human_gate.py — 半自动卡点：自动做不了的那一步，停下来让人做。

**信息分两级显示（2026-12-02 用户口径）**：
  ① 先给**大纲**：这条用例一共几步、每步一句话、只显示一次；
  ② 再**一步一屏**：当前这一步「做什么 / 看什么」，人按回车过到下一步。
  原则：**一屏只说一件事**，不要把所有步骤和预期糊一大片（人看不完）。

三种模式（`kind`）：
  action   自动校验在后面，人只负责"做完"        回车=完成  N=不符合  S=跳过  M=接手  Q=中止
  verdict  纯人工判定（没有自动校验）             回车=符合 → PASS  N=不符合 → FAIL
  precheck 前置条件确认（不满足后面全白测）       回车=已满足  F=不满足  Q=中止

CLI 例子：
    python human_gate.py --case "12 一屁启动" --steps-file steps.json --kind verdict
    python human_gate.py --todo "按 AUTO" --expect "仪表点亮" --answer ok --force

Python 调用：
    from human_gate import wait_human, OK, FAIL, SKIP, HANDOFF, ABORT, TIMEOUT, PREFAIL
    r = wait_human("一屁启动", case="12",
                   plan=[{"do": "关坐垫感应，范围内坐上坐垫", "expect": "无法开机"}],
                   kind="verdict")

退出码：0 完成 / 2 跳过 / 3 转人工接手 / 4 中止 / 5 超时 / 6 无可交互窗口 / 7 不符合预期 / 8 前置不满足
"""
import argparse
import datetime
import json
import os
import sys
import time

OK = "ok"
FAIL = "fail"
SKIP = "skip"
HANDOFF = "handoff"
ABORT = "abort"
TIMEOUT = "timeout"
NO_TTY = "no_tty"
PREFAIL = "prefail"

EXIT_CODE = {OK: 0, FAIL: 7, SKIP: 2, HANDOFF: 3, ABORT: 4,
             TIMEOUT: 5, NO_TTY: 6, PREFAIL: 8}

LABEL = {OK: "完成/符合预期", FAIL: "不符合预期（FAIL）", SKIP: "跳过这条用例",
         HANDOFF: "转人工接手", ABORT: "中止", TIMEOUT: "超时未处理",
         NO_TTY: "无交互窗口", PREFAIL: "前置条件不满足"}

# 每种等待的可选键（ch -> 结果, 提示文字）
K = {
    "outline": [(("\r", "\n", " ", "y", "Y"), OK, "回车=开始"),
                (("s",), SKIP, "S=跳过整条"),
                (("m",), HANDOFF, "M=人工接手"),
                (("q", "\x1b"), ABORT, "Q=中止")],
    "step_verdict": [(("\r", "\n", " ", "y", "Y"), OK, "回车=符合，下一步"),
                     (("n",), None, "N=不符合"),
                     (("s",), SKIP, "S=跳过整条"),
                     (("m",), HANDOFF, "M=人工接手"),
                     (("q", "\x1b"), ABORT, "Q=中止")],
    "step_action": [(("\r", "\n", " ", "y", "Y"), OK, "回车=做完，下一步"),
                    (("s",), SKIP, "S=跳过整条"),
                    (("m",), HANDOFF, "M=人工接手"),
                    (("q", "\x1b"), ABORT, "Q=中止")],
    "precheck": [(("\r", "\n", " ", "y", "Y"), OK, "回车=已满足"),
                 (("f",), PREFAIL, "F=不满足"),
                 (("q", "\x1b"), ABORT, "Q=中止")],
}

RULE = "─" * 58
_ORIG_TITLE = None
_CONOUT = None


# ---------------------------------------------------------------- 输出
def _fix_stdout():
    """真控制台保持系统代码页（中文才显示得出来），管道转 utf-8（tee 按 utf-8 解码）。"""
    for stream in (sys.stdout, sys.stderr, sys.__stdout__, sys.__stderr__):
        try:
            if stream is None or stream.isatty():
                continue
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _console_stream(force):
    """force：绕开 pytest 的 fd 级捕获（capture=fd 会连 sys.__stdout__ 一起吞掉），直接写 CONOUT$。"""
    global _CONOUT
    if not force:
        return sys.stdout
    if _CONOUT is None:
        try:
            import ctypes
            cp = ctypes.windll.kernel32.GetConsoleOutputCP()
            enc = "utf-8" if cp == 65001 else ("gbk" if cp in (936, 54936) else "mbcs")
            _CONOUT = open("CONOUT$", "w", encoding=enc, errors="replace", buffering=1)
        except Exception:
            _CONOUT = sys.__stdout__ or sys.stdout
    return _CONOUT


def _emit(stream, text):
    try:
        stream.write(text)
        stream.flush()
        return
    except Exception:
        pass
    try:
        sys.__stdout__.write(text)
        sys.__stdout__.flush()
    except Exception:
        pass


def _is_interactive():
    try:
        return bool(sys.stdin) and sys.stdin.isatty() and sys.stdout is not None
    except Exception:
        return False


def _title_push(suffix="  ◀ 等待人工"):
    global _ORIG_TITLE
    try:
        import ctypes
        k = ctypes.windll.kernel32
        buf = ctypes.create_unicode_buffer(512)
        k.GetConsoleTitleW(buf, 512)
        if _ORIG_TITLE is None:
            _ORIG_TITLE = buf.value or ""
        k.SetConsoleTitleW((_ORIG_TITLE + suffix)[:250])
    except Exception:
        pass


def _title_pop():
    try:
        import ctypes
        if _ORIG_TITLE is not None:
            ctypes.windll.kernel32.SetConsoleTitleW(_ORIG_TITLE[:250])
    except Exception:
        pass


# ---------------------------------------------------------------- 记录
def _now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _record_path():
    p = os.environ.get("HUMAN_GATE_RECORD")
    if p:
        return p
    log = os.environ.get("CONSOLE_RUN_LOG")
    if log:
        return log + ".human.jsonl"
    base = r"D:\logs" if os.path.isdir("D:\\") else os.path.join(os.path.expanduser("~"), "logs")
    return os.path.join(base, "human_gate_%s.jsonl" % datetime.date.today().strftime("%Y%m%d"))


def save_record(rec, path=None):
    path = path or _record_path()
    try:
        d = os.path.dirname(os.path.abspath(path))
        if d:
            os.makedirs(d, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:
        pass
    return path


# ---------------------------------------------------------------- 文本
def _clip(text, n=46):
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[:n - 1] + "…"


def _as_list(v):
    if not v:
        return []
    if isinstance(v, (list, tuple)):
        return [str(x) for x in v if str(x).strip()]
    return [s.strip() for s in str(v).replace("\r", "").split("\n") if s.strip()]


def build_plan(steps, expect):
    """把「测试步骤 + 预期结果」配成逐步计划：条数相同就一一对应，否则每条都带上全部预期。"""
    ss = _as_list(steps)
    ee = _as_list(expect)
    if not ss:
        return []
    if not ee:
        return [{"do": s, "expect": ""} for s in ss]
    if len(ss) == len(ee):
        return [{"do": s, "expect": e} for s, e in zip(ss, ee)]
    if len(ee) == 1:
        return [{"do": s, "expect": ee[0]} for s in ss]
    return [{"do": s, "expect": " / ".join(ee)} for s in ss]


# ---------------------------------------------------------------- 一屏一件
def _show_outline(stream, case, plan, kind, note=None, extra=None, limit=None):
    title = {"action": "先看大纲（按回车开始，别急着动手）",
             "verdict": "先看大纲（按回车开始，一步步来）",
             "precheck": "前置检查"}[kind]
    lines = ["", RULE, "  %s" % title]
    if case:
        lines.append("  用例 : %s  （共 %d 步）" % (case, len(plan)))
    for i, p in enumerate(plan[:6], 1):
        lines.append("    %d. %s" % (i, _clip(p.get("do"), 40)))
    if len(plan) > 6:
        lines.append("    …  还有 %d 步" % (len(plan) - 6))
    if note:
        lines.append("  备注 : %s" % _clip(note, 52))
    if extra:
        lines.append("  车型 : %s" % _clip(extra, 52))
    if limit:
        lines.append("  时限 : 每一步 %ss 内不处理则判超时" % limit)
    lines.append("  " + "    ".join(d for _k, _r, d in K["outline"]))
    lines.append(RULE)
    _emit(stream, "\n".join(lines) + "\n")


def _show_step(stream, case, i, total, step, kind):
    lines = [RULE, "  第 %d/%d 步   %s" % (i, total, _clip(case, 34)),
             "  做 : %s" % _clip(step.get("do"), 56)]
    if step.get("expect"):
        lines.append("  看 : %s" % _clip(step.get("expect"), 56))
    lines.append("  " + "    ".join(d for _k, _r, d in K["step_verdict" if kind == "verdict"
                                                    else "step_action"]))
    lines.append(RULE)
    _emit(stream, "\n".join(lines) + "\n")


def _show_precheck(stream, case, todo, steps):
    lines = ["", RULE, "  【前置检查】%s" % _clip(case or todo, 44)]
    if case and todo:
        lines.append("  %s" % _clip(todo, 56))
    for s in _as_list(steps)[:2]:
        lines.append("  · %s" % _clip(s, 54))
    lines.append("  " + "    ".join(d for _k, _r, d in K["precheck"]))
    lines.append(RULE)
    _emit(stream, "\n".join(lines) + "\n")


# ---------------------------------------------------------------- 按键
def _read_key(stream, limit, table, hint):
    import msvcrt
    t0 = time.time()
    last = None
    while True:
        if msvcrt.kbhit():
            ch = msvcrt.getwch()
            for keys, res, _d in table:
                if ch in keys or ch.lower() in keys:
                    return res, time.time() - t0, ch.lower()
            continue
        waited = time.time() - t0
        if limit and waited >= float(limit):
            return TIMEOUT, waited, ""
        tick = int(waited)
        if tick != last:                               # 每秒一行，别把日志刷爆
            last = tick
            if limit:
                _emit(stream, "\r  等待中… 剩 %4.1fs   %s" % (max(0.0, float(limit) - waited), hint))
            else:
                _emit(stream, "\r  等待中… %3ds      %s" % (tick, hint))
        time.sleep(0.05)


def _wait(stream, kind, limit):
    table = K[kind]
    hint = "   ".join(d for _k, _r, d in table)
    _title_push()
    try:
        return _read_key(stream, limit, table, hint)
    finally:
        _title_pop()


def _clean_line(stream):
    _emit(stream, "\r" + " " * 78 + "\r")


# ---------------------------------------------------------------- 主入口
def wait_human(todo=None, case=None, steps=None, expect=None, plan=None, limit=None,
               note=None, kind="action", extra=None, answer=None, record=True, force=False):
    """卡在需要人工的那一步：先给大纲，再一步一屏。

    plan: [{"do": "做什么", "expect": "应该看到什么"}, ...]
          不传就用 steps / expect 自动配对（build_plan）。
    kind: action（做完继续）/ verdict（人判 PASS/FAIL）/ precheck（前置是否满足）
    force: 框架环境（pytest 捕获输出 / 被 tee 包着）必开。
    """
    _fix_stdout()
    stream = _console_stream(force)
    plan = [dict(p) for p in (plan or build_plan(steps, expect)) if p]
    if not plan and todo:
        plan = [{"do": todo, "expect": _as_list(expect)[0] if _as_list(expect) else ""}]

    t0 = time.time()
    failed_steps = []
    choice = OK

    # ---------- 前置检查：一屏说完（本来就是"确认一下"）
    if kind == "precheck":
        _show_precheck(stream, case, todo, steps or [p.get("do") for p in plan])
        if answer:
            choice, waited = answer, 0.0
        elif not force and not _is_interactive():
            _emit(stream, "  [human_gate] 当前不是可交互控制台，无法等人（用 console_run.py 起窗口）\n")
            _record(record, case, kind, todo, limit, NO_TTY, 0, plan, failed_steps)
            return NO_TTY
        else:
            try:
                choice, waited, _c = _wait(stream, "precheck", limit)
            except Exception:
                _emit(stream, "\n  [human_gate] 读控制台按键失败：\n" + _tb())
                choice, waited = NO_TTY, 0.0
        _clean_line(stream)
        _emit(stream, "  → 前置：%s\n\n"
              % ("已满足" if choice == OK else LABEL[choice]))
        _record(record, case, kind, todo, limit, choice, time.time() - t0, plan, failed_steps)
        return choice

    # ---------- ① 大纲
    _show_outline(stream, case, plan, kind, note=note, extra=extra, limit=limit)
    if not answer:
        if not force and not _is_interactive():
            _emit(stream, "  [human_gate] 当前不是可交互控制台，无法等人（用 console_run.py 起窗口）\n")
            _record(record, case, kind, todo, limit, NO_TTY, 0, plan, failed_steps)
            return NO_TTY
        try:
            r, _w, _c = _wait(stream, "outline", limit)
        except Exception:
            _emit(stream, "\n  [human_gate] 读控制台按键失败：\n" + _tb())
            r = NO_TTY
        if r != OK:
            _clean_line(stream)
            _emit(stream, "  → %s\n\n" % LABEL[r])
            _record(record, case, kind, todo, limit, r, time.time() - t0, plan, failed_steps)
            return r

    # ---------- ② 一步一屏
    step_kind = "step_verdict" if kind == "verdict" else "step_action"
    for i, step in enumerate(plan, 1):
        _show_step(stream, case, i, len(plan), step, kind)
        if answer:
            r = answer
        else:
            try:
                r, _w, ch = _wait(stream, step_kind, limit)
                if ch == "n":
                    r = FAIL
            except Exception:
                _emit(stream, "\n  [human_gate] 读控制台按键失败：\n" + _tb())
                r = NO_TTY
        _clean_line(stream)
        if r == OK:
            _emit(stream, "  ✓ 第 %d 步 通过\n" % i)
            continue
        if r == FAIL:
            failed_steps.append(i)
            _emit(stream, "  ✗ 第 %d 步 不符合预期（记 FAIL，继续下一步；不想测了就按 Q）\n" % i)
            continue
        # skip / handoff / abort / timeout / no_tty：整条用例到此为止
        _emit(stream, "  → %s（第 %d 步）\n\n" % (LABEL[r], i))
        _record(record, case, kind, todo, limit, r, time.time() - t0, plan, failed_steps)
        return r

    # ---------- ③ 汇总
    if failed_steps:
        choice = FAIL
        _emit(stream, "\n  %s  结论：FAIL（第 %s 步不符合预期）\n\n"
              % (RULE, "、".join(str(x) for x in failed_steps)))
    else:
        choice = OK
        _emit(stream, "\n  %s  结论：%s（%d 步全部通过）\n\n"
              % (RULE, "PASS" if kind == "verdict" else "完成", len(plan)))
    _record(record, case, kind, todo, limit, choice, time.time() - t0, plan, failed_steps)
    return choice


def _tb():
    import traceback
    return traceback.format_exc()


def _record(enabled, case, kind, todo, limit, choice, elapsed, plan, failed):
    if not enabled:
        return
    save_record({"ts": _now(), "case": case, "kind": kind, "todo": todo, "limit": limit,
                 "choice": choice, "steps": len(plan), "failed_steps": failed,
                 "waited": round(elapsed, 1),
                 "source": "forced" if _CONOUT is not None else "human_gate"})


def main():
    ap = argparse.ArgumentParser(description="半自动卡点：先给大纲，再一步一屏")
    ap.add_argument("--todo", "-T", default=None, help="一句话说明要做什么")
    ap.add_argument("--case", "-c", default=None, help="用例编号/标题")
    ap.add_argument("--step", "-s", action="append", default=None, help="步骤（可多次）")
    ap.add_argument("--expect", "-e", action="append", default=None, help="预期（可多次）")
    ap.add_argument("--plan-file", default=None,
                    help="JSON 文件：[{'do':..,'expect':..}, ...]（UTF-8，避开命令行中文）")
    ap.add_argument("--kind", "-k", default="action",
                    choices=["action", "verdict", "precheck"],
                    help="action=做完继续 / verdict=人工判 PASS/FAIL / precheck=前置是否满足")
    ap.add_argument("--limit", "-l", type=float, default=None,
                    help="每一步的时限（秒）。真的有时限才写")
    ap.add_argument("--note", "-n", default=None, help="备注")
    ap.add_argument("--answer", default=None, choices=[OK, FAIL, SKIP, HANDOFF, ABORT, PREFAIL],
                    help="非交互：直接给结论（自测用）")
    ap.add_argument("--force", action="store_true", help="框架环境下强制读控制台")
    ap.add_argument("--no-record", action="store_true", help="不写 jsonl")
    a = ap.parse_args()

    plan = None
    if a.plan_file:
        with open(a.plan_file, "r", encoding="utf-8") as f:
            plan = json.load(f)
    if not (a.todo or a.step or plan):
        sys.stderr.write("ERROR: 至少给 --todo / --step / --plan-file\n")
        return 1

    r = wait_human(a.todo, case=a.case, steps=a.step, expect=a.expect, plan=plan,
                   limit=a.limit, note=a.note, kind=a.kind, answer=a.answer,
                   record=not a.no_record, force=a.force)
    return EXIT_CODE.get(r, 1)


if __name__ == "__main__":
    sys.exit(main())
