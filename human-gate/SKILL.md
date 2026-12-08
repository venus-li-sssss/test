---
name: human-gate
description: '半自动人工卡点：自动做不了的那一步（按 AUTO 键、插拔线缆、坐上坐垫、目视氛围灯/听提示音、扫码、断电重上电）不报错也不静默跳过，而是卡在独立 CMD 窗口里等人——先给大纲（几步 + 每步一句话），再一步一屏（做 / 看），出口 回车=符合 / N=不符合 / S=跳过整条 / M=转人工接手 / Q=中止；前置检查按 F 不满足则本组跳过（组 critical 整轮中止，避免假 PASS）。每次卡点写 <日志>.human.jsonl（case/kind/choice/steps/failed_steps/waited）。pytest 的 fd 级捕获会吞 stdout → force 模式直接写 CONOUT$ + msvcrt 读键，不加 -s 也能等人。用在：测试步骤必须人工确认/按键/插拔、auto-test 的 spec.manual 与 precheck、压测中要人看着屏幕按确认。触发词：半自动、人工介入、需要人工、按AUTO、按AUTO键、卡住等人、等人操作、提示人工、跳过这条用例、skip case、转人工、人工接手、handoff、人工卡点、human_gate、一步一屏、前置检查、条件不满足跳过。'
---

# 半自动人工卡点（human_gate）

> 本 skill 只管「停下等人」这一半；**把窗口弹起来、跑命令、落日志**是 `console-run` skill 的事（`console_run.py`）。
> 带人工卡点的脚本必须经 `console_run.py` 起窗口或双击生成的 bat，否则 `human_gate` 检测到 stdin 不是终端会直接 `no_tty`（exit 6，等于全跳过）。
## 半自动：做不了的那一步，停下来等人（`human_gate.py`）

**口径（2026-12-02 定）**：能自动的全自动；**做不了的那一步不要报错、不要静默跳过**，
而是卡在窗口里等人做完，并且：

- **信息分两级**：先给**大纲**（几步 + 每步一句话），再**一步一屏**（这步做什么 / 看什么）。
  一屏只说一件事，别把全部步骤和预期一次性糊出来；
- 说清「要人做什么」；**真有时限才写时限**（`--limit` 是"每一步"的时限，不写就不显示）；
- 出口：**回车 = 做完/符合 / N = 不符合（判 FAIL） / S = 跳过这条 / M = 转人工接手 / Q = 中止**；
- 每次卡点留痕：jsonl 记录 `{case, kind, choice, steps, failed_steps, waited}`。

```
  ─────────────────────────────────────────────
   先看大纲（按回车开始，一步步来）
   用例 : 12 一屁启动  （共 4 步）
     1. 坐垫感应已开启，灵敏度范围内坐上坐垫
     2. 坐垫感应已开启，灵敏度范围外坐上坐垫
     ...
   回车=开始    S=跳过整条    M=人工接手    Q=中止
  ─────────────────────────────────────────────
  ─────────────────────────────────────────────
   第 2/4 步   12 一屁启动
   做 : 坐垫感应已开启，灵敏度范围外坐上坐垫
   看 : 无法开机
   回车=符合，下一步    N=不符合    S=跳过整条    M=人工接手    Q=中止
  ─────────────────────────────────────────────
```

```
python <skill目录>\scripts\console_run.py --title "QDM562 FCT" -- python D:\work\run_cases.py
        └─ 窗口里跑到某条 case ─→ human_gate 横幅 ─→ 人按 AUTO ─→ 回车继续
```

单独演示一个卡点（在窗口里跑，别在前台跑）：

```powershell
python <skill目录>\scripts\console_run.py --title 卡点演示 -- python -c "import sys;sys.path.insert(0,r'<skill目录>\scripts');from human_gate import wait_human;print(wait_human('按下设备上的 AUTO 键',case='TC-012',limit=30))"
```

**脚本里怎么用**（推荐 import，比调命令行稳）：

```python
from human_gate import wait_human, OK, SKIP, HANDOFF, ABORT, TIMEOUT

r = wait_human("按下设备上的 AUTO 键", case="TC-012 开机后按AUTO", limit=30)  # 没时限就别传 limit
if r == SKIP:
    return {"id": "TC-012", "result": "SKIP", "note": "需人工，已跳过"}
if r == HANDOFF:
    raise HandoffToHuman("从 TC-013 起交人工")   # 外层捕获 → 后续全部打给人看，脚本停止自动推进
if r in (TIMEOUT, NO_TTY):                       # 超时/没交互窗口：按未通过处理，别当成 PASS
    return {"id": "TC-012", "result": "TIMEOUT"}
```

退出码（命令行方式）：`0` 完成 / `2` 跳过用例 / `3` 转人工接手 / `4` 中止 / `5` 超时 / `6` 当前不是可交互窗口。

**界面上长这样**（实测截取，日志里同样有一份）：

```
======================================================================
  【需要人工操作】等一下，这一步自动做不了
======================================================================
  用例 : TC-012 开机后按AUTO
  要做 : 按下设备上的 AUTO 键
  时限 : 30s 内不处理则判超时          ← 没传 --limit 时这一行不出现

  [回车] 已完成，继续    [S] 跳过这条用例    [M] 转人工接手    [Q] 中止
======================================================================
  等待中… 剩余  28.0s  （回车=完成  S=跳过  M=人工接手  Q=中止）
```

要点：

- 卡点时**窗口标题会自动变成 `… ◀ 等待人工`**，任务栏一眼能找到该按的那个窗口（结束后自动改回去）。
- 倒计时**每秒只重画一行**，日志不会被刷成几百行；无时限时显示 `已等 Ns` 而不是倒计时。
- 记录文件：`<日志文件>.human.jsonl`（`console_run.py` 会自动注入 `HUMAN_GATE_RECORD` 环境变量），
  一行一条 `{ts, case, todo, limit, choice, waited}`，事后统计"这条用例是人工做的还是跳过的"全靠它。
- **被框架包着跑（pytest / allure）时传 `force=True`**：pytest 的 fd 级捕获会把普通 stdout 吞掉，
  `force` 模式直接写 `CONOUT$` + 用 msvcrt 读键 —— 所以不加 `-s` 也能等人（详见「踩过的坑 13」）。
  已对接：`auto-test` skill 生成的 pytest 项目里 `spec.manual` 就是调它（`force=True`）。
- **`--answer ok|skip|handoff|abort`** 走非交互分支，用于自测/批量预置决定，不用人按键。
- 中文 `--todo` 直接写在 cmd 命令行里可能被代码页搞乱 → 用 `--todo-file <UTF-8文件>`，或从 Python 里 import 调用。

## 四条硬规矩里的第 4 条（与本 skill 绑死）

**自动做不了就卡住等人，不许假装做完**：需要按 AUTO、插拔线缆、目视确认、扫码、断电重上电这类步骤，一律 `human_gate.wait_human()` 停下等人，并给「跳过 / 转人工」出口；**不能吞掉、不能直接判 PASS**。

## 配套文件

- `scripts/human_gate.py` — 半自动卡点：横幅 + 倒计时（只在实际有时限时显示）+ 单键选择（回车/N/S/M/Q）+ jsonl 留痕 + 卡点时改窗口标题；可 import（`wait_human`）也可命令行
- `scripts/demo_human_gate.py` — 演示：前两步自动、第三步卡人按 AUTO，用 `console-run` 的 `console_run.py` 起窗口跑

## 踩坑（human_gate 专属）

10. **pytest 里用 `human_gate` 必须加 `-s`**（旧写法）：pytest 默认把 stdin 换成假对象，`msvcrt` 读不到键 → 卡点立刻判 `no_tty` 退出码 6（等于全跳过）。命令写成 `python -m pytest -s ...`。
11. **不在窗口里跑 = 等不了人**：检测到 stdin 不是终端会直接返回 `no_tty`（exit 6 并提示），不会傻等。所以带人工卡点的脚本**必须**经 `console_run.py` 起窗口，或双击生成的 bat。
13. **在 pytest / 别的框架里跑卡点，必须 `force=True`，而且只能写 `CONOUT$`**：pytest 默认 `capture=fd`，会把 fd 1 用 dup2 重定向到临时文件——连 `sys.__stdout__` 都被吞；`force=True` 只写 `sys.__stdout__` 时横幅一行都看不见。正解是 `open("CONOUT$", "w", ...)`（已内置，按 `GetConsoleOutputCP()` 选编码：65001→utf-8 / 936→gbk），按键走 `msvcrt` 直接读控制台，不依赖 stdin，所以 `python -m pytest`（**不加 `-s`**）也能等人。注意 `CONOUT$` 绕过 fd 1，横幅**只上屏、不进 tee 日志**——日志里靠调用方打 `[human_gate] 需要人工：…` 留痕，jsonl 里也有 `choice/waited`。

## 自检

```powershell
# 真窗口：横幅出来、标题变「等待人工」、按回车继续
python scripts\demo_human_gate.py
# 非交互分支：出口码对不对（0/2/3/4/5/6）
python scripts\human_gate.py --answer ok
```