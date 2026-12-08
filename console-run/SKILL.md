---
name: console-run
description: '把命令跑在「独立 CMD 窗口」里，像人手双击一样——窗口不随 AI 对话结束被杀，脚本崩了窗口不关、报错留在屏幕上，输出同时落日志；并支持「半自动」：自动做不了的步骤（按 AUTO 键、插拔线缆、目视确认）卡住等人，说明要做什么、有时限才写时限，并给出「继续 / 跳过这条用例 / 转人工接手」三个出口。用在：AI 跑脚本说执行完了但进程跟着对话没了、脚本报错窗口一闪就没/看不到异常、长任务（抓日志、压测、烧录、升级）跑一半被杀、要边跑边看输出、要留运行日志、脚本要给别人双击运行、有步骤必须人工。触发词：独立窗口、新开CMD窗口、窗口不关、闪退、窗口一闪而过、看不到报错、进程被杀、对话结束进程没了、后台跑、detached、pause、start cmd k、日志落盘、脚本给别人用、半自动、人工介入、需要人工、按AUTO、按AUTO键、卡住等人、等人操作、提示人工、跳过这条用例、skip case、转人工、人工接手、handoff、人工卡点、human_gate、时间限制、超时、查运行状态、看跑到哪了、进度、是不是卡住了、一直不动、秒查状态、长稳挂测、挂一夜、挂很久、10小时后停了、看门狗、watchdog。'
---

# 独立控制台窗口运行（run like a human，窗口不随对话死）

## 这个 skill 解决什么

| 症状 | 根因 |
|---|---|
| AI 说"执行完了"，进程跟着对话一起没了 | 宿主在**工具调用结束时会把本次调用期间新建的进程一起回收**（Job Object / 进程树清理）。`start`、`os.startfile`、`CREATE_NEW_CONSOLE` 全都躲不过——实测连 `start notepad` 的 notepad 都会被带走 |
| 脚本异常，窗口一闪就没，看不到报错 | 用 `cmd /c` 跑（跑完就关窗）、或 Python 异常后进程退出，窗口没有 `pause` 顶着 |
| 长任务（抓日志/压测/烧录）跑到一半被杀 | 同上：前台命令有超时，超时即树杀 |

**唯一实测能活过工具调用的通道是「任务计划」**：任务实例由 Task Scheduler 拉起，不在工具调用的进程树里；
而 schtasks 默认是隐藏窗口，所以在任务里再 `start "" cmd /k <bat>` 弹一个真正的控制台。

```
工具调用 → schtasks /run → launcher.cmd（隐藏）→ start → cmd /k worker.cmd（可见窗口）
                                                          └→ console_tee.py → 目标程序
```

## 补充通道：`explorer.exe` 拉起 bat（2026-12-08 实测，可见窗口 + Ctrl+C 正常）

比 schtasks 更省事的第二条通路：**把启动逻辑写成 `启动_xxx.bat`，在 PowerShell 里用 `& explorer.exe "<路径>\启动_xxx.bat"` 拉起**。

```powershell
& explorer.exe "D:\work\QDM559\脚本\升级脚本\挂测_868244083368683_组合7部件\启动_组合7部件.bat"
```

实测结论（本机 Windows + 飞书宿主）：

- 新 `cmd` 的父进程是 **`explorer.exe`（桌面 shell）**，不在宿主进程树/Job 里 → 宿主回收不带走它（对照：`Start-Process cmd.exe -ArgumentList "/k ..."` 起来的进程父链是 `Feishu.exe ← Feishu.exe ← msedge.exe`，2026-12-08 05:54 被整棵 TerminateProcess，日志断在半句、无 traceback、无 KeyboardInterrupt、系统日志零事件、uptime 连续）
- 窗口可见，和人工双击 CMD 一致；`Ctrl+C` 是真正的 `CTRL_C_EVENT`，`time.sleep` 会抛 `KeyboardInterrupt`，打断后窗口留在提示符 —— 这是它相对 schtasks（隐藏窗口 + `start` 再弹窗，Ctrl+C 行为与人工不同）的最大优势
- bat 必须 GBK + CRLF，每行 `set "VAR=value"` **加引号**：`set VAR=value & set NEXT=...` 会把 `&` 前的空格写进值 → `PYTHONUTF8=0␠` 直接 `Fatal Python error: preconfig_init_utf8_mode`，`HTTP(S)_PROXY=...1080␠` 让脚本"登录"后立刻退出
- 边界：explorer 父进程仍属于交互式会话 —— **关窗口 / 注销 / 切用户 / 重启会停**（锁屏没事）；要扛注销只有计划任务（"仅在用户登录时运行"才有可见窗口）
- 判别是否已脱开：`Get-CimInstance Win32_Process -Filter "Name='python.exe'"` 顺 `ParentProcessId` 往上爬，终点是 `explorer.exe` / `wininit.exe` 才算安全，看到宿主进程名就迟早被杀

**怎么选**：人要在屏幕上看进度、需要 Ctrl+C 像人工一样中断 → `explorer.exe` + bat；要求扛注销/重启后自动恢复 → 计划任务（配置里勾"仅在用户登录时运行"才有可见窗口）。
## 用法（一条命令）

```powershell
python <skill目录>\scripts\console_run.py --title "抓日志" --log-dir D:\logs -- python D:\work\capture.py COM29
```

常用参数：

| 参数 | 说明 |
|---|---|
| `--title/-t` | 窗口标题（默认 `<脚本名>_<时间>`）。中英文都行，`taskkill /fi "WINDOWTITLE eq xxx*"` 靠它定位 |
| `--log-dir/-d` | 日志目录，默认 `D:\logs`；文件名 `<脚本名>_<时间戳>.log` |
| `--log` | 直接指定日志文件 |
| `--workdir/-w` | 工作目录（默认当前目录）|
| `--bat <路径>` | **只生成 bat，不启动**：给别人双击用，最稳（双击 = 人工操作） |
| `--detach sched\|start` | `sched`（默认，能活过工具调用）/ `start`（直接 start，可能被回收，仅应急） |
| `--no-tee` | 不落日志，只保证窗口不关 |
| `--wait` | 启动后等几秒自检日志是否已开始写（默认 4s） |

启动成功后它会告诉你三件事：窗口标题、日志路径、自检结果（`日志已开始写入 ✔`）。之后随时可查：

```powershell
type  D:\logs\capture_20261127_143720.log      # 跑了什么（窗口关了也还在）
dir   D:\logs                                  # 有哪些次运行
taskkill /fi "WINDOWTITLE eq 抓日志*"          # 关掉它
```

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

## 四条硬规矩

1. **长任务不要直接前台跑**：超过 ~30 秒的（抓日志、压测、烧录、升级、批量循环）一律走 `console_run.py`。
   否则超时一到就是树杀，前面全白干。
2. **一定要有日志**：窗口能被人关、能被误点、能被系统回收，日志文件在才是证据。默认 `D:\logs`，想换就 `--log-dir`。
3. **给人用的脚本出成 `.bat`**：`--bat D:\run_me.bat`，对方双击即可，窗口跑完停在 `pause` 上等人看完。
4. **自动做不了就卡住等人，不许假装做完**：需要按 AUTO、插拔线缆、目视确认、扫码、断电重上电这类步骤，
   一律 `human_gate.wait_human()` 停下等人，并给「跳过 / 转人工」出口；**不能吞掉、不能直接判 PASS**。

## 长时间挂测（压力 / 升级，10H+）：要窗口，更要看门狗

适用：**上位机升级压力、ECU/平台升级压力、开关机找网**这类「需要人工看压力数据」的压测，一挂就是 10~24 小时。

**三条硬口径**

1. **必须弹可见 CMD 窗口**：这类压测人要实时看压力数据、进度、报错，静默跑等于没法判断，出问题也没有现场。
2. **必须用 schtasks 拉起**（`console_run.py` 或自建计划任务）。`Start-Process` / `start` / `CREATE_NEW_CONSOLE`
   都挂在调用它的会话进程树上，会话一回收就是整棵树被杀——实测在 **10.005H** 处被收，日志停在「等待30s」、
   无 traceback、机器也没重启，看着像"自己停了"。schtasks 拉起的实例父进程是 svchost，跟会话无关。
3. **必须配看门狗**。schtasks 只解决"不被 AI 会话杀"，解决不了脚本崩、界面卡死、串口被占。
   每 10 分钟判活：进程在不在 + 业务产物有没有在长；掉了就重启，卡死就杀掉重来。

**看门狗要点**

- 判活别只看 pid（会复用）：按命令行关键字找进程，
  `Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -like '*<脚本名>*' }`。
- 卡死判据用"业务产物在写"：`statistic_log_*.xlsx` 每轮写一次，mtime 超过 20 分钟没变 → 判卡死（比看日志更可靠）。
- 计划任务设置：`ExecutionTimeLimit=0`（不限时）、`MultipleInstances=IgnoreNew`、每 10 分钟触发、`LogonType=Interactive`
  （GUI 自动化必须在用户交互会话里，SYSTEM/无会话跑不了上位机界面）。
- 提权差异：目标程序若自动提权（如 Ninebot 上位机 `SerialTool.exe`），普通权限的看门狗杀不掉它
  （`taskkill /F` → 拒绝访问 / "There is no running instance"），要把"杀进程"那步也做成提权任务。

**补：CMD 里跑 Python 的三件套（2026-12-04 QDM559 ECU 平台升级挂测踩出来的）**

- **中文不乱码**：bat 存 **GBK+CRLF**、`chcp 936`，并且显式 `set PYTHONIOENCODING=gbk:replace` + `set PYTHONUNBUFFERED=1`。
  只 `chcp` 不设环境变量时，python 的 `print` 中文照样是方块/乱码；bat 存成 UTF-8 再 `chcp 65001` 会花屏。
- **内网要走 socks**：CMD 里第一次跑先 `pip install "requests[socks]"`，否则 requests 报
  `Missing dependencies for SOCKS support`；代理串用 `socks5h://127.0.0.1:1080`（带 `h` 才会在跳板侧解 DNS）。
- **依赖别在窗口里现装**：脚本若自带 `import_or_install(...)`，缺模块时会现场 pip 装，网慢就是**静默几分钟**——
  看着和卡死一模一样（这就是"脚本一直卡住不动"最常见的真凶）。依赖事先装好；缺的用 `try/except` + 兜底常量绕，
  例：没 CAN 时 `zlgcan.zlgcan_init` 导入失败，用 `try/except` 定义 `ZCAN_USBCAN2 / ZCAN_TYPE_CAN / ZCAN_TYPE_CANFD`
  等常量就行，**不能整体注释掉导入**——类默认参数 `can_type=ZCAN_USBCAN2` 在模块加载时就要解析这个名字，会 `NameError`。
  自检方式：`python -c "import runpy;runpy.run_path('<脚本>', run_name='import_only');print('IMPORT_OK')"`，
  必须 10 秒内出 `IMPORT_OK`；如果它开始 pip 下载，说明还在走自动安装。

**必须一起满足的条件**

- 桌面保持**登录 + 不锁屏**（防锁屏 F15 `/interval:30`），睡眠/休眠设 0；注销或切用户 = 任务停。
- 计划任务本身也要设：`ExecutionTimeLimit=PT0S`（不限时）、`StopIfGoingOnBatteries=false`、`DisallowStartIfOnBatteries=false`
  （这两个默认是 **true**，台式机无所谓，笔记本一拔电源任务就被停）。
- 数据落盘：每轮写统计 xlsx、失败落 `fail_log` + 截图；重启只新开文件，不覆盖历史。
- 失败不要停整夜：`fail_stop_flag=False`，单轮失败记录后继续，次日复盘。

**踩过的坑（2026-12-03 QDM559 上位机升级压测实测）**

- **10.005H 被收**：418 轮全 PASS（0244↔0245 每轮约 88 秒）后进程消失，日志最后一行「等待30s」。
  不是脚本逻辑问题，是会话 Job 回收；同一台机器上走 `--launch` 的 RTT 抓取活了 13 小时+，对比即可确认。
- **上位机崩了会粘住串口**：脚本报 `AttributeError: 'NoneType' object has no attribute 'Value'`
  （`GetValuePattern()` 取不到"传输记录"控件，说明界面已失效），随后 `SerialTool.exe` 变成无窗口僵死进程
  继续占着 COM 口 → 新实例全开不了串口，表现是「返回数据无RX」→ 流程ERR。
  处理：**拔插上位机那根 USB 串口线**（或管理员 `taskkill /F /PID xxx`），端口立刻释放，比重启机器快。
- **抓取会假活**：`state=running connected=1/1` 但日志 0 增长、最后一行时间戳停在几小时前
  → 多半是设备复位后 RTT 控制块地址变了，捕获侧丢块。判活看「最后一行时间戳」，不看状态字段；
  重启 `--launch` 即恢复（会 reset+go，注意别和正在跑的升级流程撞车）。
- **复跑前先探一帧**：单独发 `5A A5 01 3E 09 01 02 02 B2 FF` 应回 `44 02`（0244），通道不干净先解决通道，
  别急着归因脚本。

## AI 侧怎么「盯」运行状态（别把查看盯成卡死）

窗口起好之后，AI 最容易犯的错是**用一条命令等结果**：`Start-Sleep 60` + 每轮整读日志 /
`Select-String` 扫全文件。日志越大越慢，前台超时后被挪到后台，用户看到的就是「AI 一直卡着不动」。

**口径**：查状态 = **一次性读完就退出**；要持续看，就隔一会儿再调一次，而不是在一条命令里等。

- **不要拿"某一刻没输出"下结论**：压力脚本普遍带 `sleep(60)` 轮询、"等待 60s 执行下一次"、上游接口打"任务尚未生成"，
  这些都是正常节拍，不是卡死、更不是失败。判活看两样：业务产物（`statistic_log_*.xlsx` 之类）mtime 在长
  + 平台/设备侧有结果（例：九号 `get-upgrade-history` 的 `upgrade_status=1`）。
- **要定位真卡死**：`py-spy dump --pid <pid>`（`pip install py-spy`）看栈，正常态会停在 `time.sleep`；
  确认卡死再处理，**别反复重启脚本**——升级类脚本重发会多出无主任务（实测多出一条 0244→0245）。

```powershell
# 好：单次、只看尾部，几秒内返回
Get-Content <log> -Encoding Unicode -Tail 20     # Tee/Transcript 的日志常是 UTF-16LE，不带编码会乱
# 差：等待 + 循环 + 全文件扫描（会被超时挪后台，越跑越慢）
Start-Sleep 60; Select-String <2GB 的 log> -Pattern ...
```

- 项目里最好配一个 `status.py`：进程（psutil 按命令行关键字找）+ 日志尾（**从文件尾部 seek 读固定字节**）+ 关键行过滤，
  联网/重查询放 `--xxx` 开关。参考实现：QDM559 的 `559_upgrade\status.py`。
- 编码先判 BOM：`FF FE` = UTF-16LE，`EF BB BF` = UTF-8，其余按 UTF-8 → GBK 兜底。
- 给用户的结论是「在跑 / 停了 / 第几轮 / 成功还是失败」，不要贴整段日志。

## 踩过的坑（复现过，别再来一遍）

1. **`start` 救不了你**：`start "" cmd /k ...`、`os.startfile(...)`、`subprocess.Popen(..., CREATE_NEW_CONSOLE)`
   在工具调用结束时都会被回收（实测 `start notepad` 的 notepad 也活不过那次调用）。必须走 schtasks。
2. **schtasks 拉的进程默认无可见窗口**：任务里必须再 `start "" cmd /k <bat>` 才有窗口；
   只 `cmd /c survive.cmd` 是能活（marker 一直在写）但你什么也看不见。
3. **bat 必须按 GBK(ANSI) 写**：cmd 解析 bat 用系统 ANSI 代码页，写 UTF-8 会让里面的中文变成乱码指令。
   中文标题放 `title` 行（在 `chcp 65001` 之前），`chcp` 之后的内容一律 ASCII，中文输出交给 python。
4. **`cmd /c` 会关窗**：要留窗口用 `cmd /k` 或末尾 `pause >nul`。
5. **`start ""` 开头那对空引号不能省**：第一个带引号的参数被当成窗口标题。
6. **`del *.log` 之类会卡住**：通配符删除在非交互下会问 `Y/N`，把整条命令挂死（我这轮就踩了）。
7. **`tasklist /v` 在这台机器上会挂死**：想看窗口标题别用它，用 `EnumWindows`（见 `scripts/enumwin.ps1`）或直接看屏幕。
7b. **本机默认终端是 Windows Terminal**：窗口标题挂在 `WindowsTerminal.exe` 上（不是你的 cmd/python），
   所以 `taskkill /fi "WINDOWTITLE eq xxx*"` 匹配不到。关窗口就点 × 关那个标签页，
   或 `taskkill /f /pid <cmd或python的pid>`（pid 用 `Get-Process cmd,python | Select Id,StartTime` 找）。
8. **Python 的 `input()` 兜底在重定向时会抛 `EOFError`**：所以统一用 bat 末尾 `pause >nul`，比 `input()` 稳。
9. **IDE 里跑 bat 看不到窗口**：IDE 接管了输出，要窗口就用 `console_run.py` 或直接双击 bat。
10. **pytest 里用 `human_gate` 必须加 `-s`**：pytest 默认把 stdin 换成一个假对象，`msvcrt` 读不到键
    → 卡点会立刻判 `no_tty` 退出码 6（等于全跳过）。命令写成 `python -m pytest -s ...`。
11. **不在窗口里跑 = 等不了人**：`human_gate` 检测到 stdin 不是终端会直接返回 `no_tty`（exit 6 并提示），
    不会傻等。所以带人工卡点的脚本**必须**经 `console_run.py` 起窗口，或双击生成的 bat。
12. **默认日志目录别写死盘符**：`D:\logs` 在没 D: 盘的机器上会连日志都开不出来（`console_run.py` 已自动退到 `~\logs`）。
13. **在 pytest / 别的框架里跑卡点，必须 `force=True`，而且只能写 `CONOUT$`**：
    pytest 默认 `capture=fd`，会把 **fd 1 用 dup2 重定向到临时文件**——连 `sys.__stdout__` 都被吞，
    实测算过：`force=True` 只写 `sys.__stdout__` 时，横幅**一行都看不见**，人根本不知道该干嘛。
    正解是打开控制台设备 `open("CONOUT$", "w", ...)`（`human_gate` 已内置，并按
    `GetConsoleOutputCP()` 选编码：65001→utf-8 / 936→gbk）；按键走 `msvcrt` 直接读控制台，
    不依赖 stdin，所以 `python -m pytest`（**不加 `-s`**）也能等人。
    注意 `CONOUT$` 绕过了 fd 1，所以横幅**只上屏、不进 tee 日志**——日志里靠调用方自己打的那行
    `[human_gate] 需要人工：…` 留痕，jsonl 记录里也有 `choice/waited`。
14. **`cd /d <工作目录>` 必须写在 `chcp 65001` 之前**：chcp 之后 cmd 改按 UTF-8 重新读 bat，
    GBK 写的中文路径会变乱码 → `cd` 静默失败，后面的命令全跑在 `C:\Windows\System32`
    （实测表现：pytest 报 `PytestCacheWarning: could not create cache path C:\Windows\System32\...`、
    `file or directory not found`，看着像"路径写错了"，其实是 cd 没生效）。`console_run.py` 已按此顺序生成。
15. **命令行参数里别带中文路径**：从别的 shell（尤其 UTF-8 管道的 AI 工具）调 `console_run.py` 时，
    中文参数会被代码页搞坏。改用 `--workdir <目录>` + 只传脚本文件名（工作目录放在 bat 里按 GBK 写，没问题）。

## 配套文件

- `scripts/console_run.py` — 启动器：写 bat → schtasks 拉起 → `start` 弹窗 → 自检日志 → 打印标题/日志路径
- `scripts/console_tee.py` — 窗口里干活的：跑目标命令，输出同时进窗口与日志；异常/退出码/耗时全部留痕
- `scripts/soak_watchdog.py` — 长稳看门狗：按命令行关键字判活（自动排除自身）+ 按产物 mtime 判卡死 + `schtasks /run` 重启，退出码 0/10/11
- `scripts/enumwin.ps1` — 列当前所有可见窗口标题 + pid（查窗口到底弹没弹、叫什么）
- `scripts/human_gate.py` — 半自动卡点：横幅 + 倒计时（只在实际有时限时显示）+ 单键选择
  （回车/S/M/Q）+ jsonl 留痕 + 卡点时改窗口标题；可 import（`wait_human`）也可命令行
- `scripts/demo_human_gate.py` — 演示：前两步自动、第三步卡人按 AUTO，用 `console_run.py` 起窗口跑

## 自检（改完脚本后跑一遍）

```powershell
# 1) 造个会崩的脚本
python -c "print('ok'); raise RuntimeError('boom')" > %TEMP%\boom.py
# 2) 用本 skill 起窗口
python <skill目录>\scripts\console_run.py --title TEST_BOOM -- python %TEMP%\boom.py
# 3) 验证：屏幕上有窗口、日志里有 traceback、窗口停在 pause 没关
type D:\logs\boom_*.log
powershell -NoProfile -ExecutionPolicy Bypass -File <skill目录>\scripts\enumwin.ps1 | findstr TEST_BOOM
```

三条都成立才算过：**窗口可见 / 日志有 traceback / 窗口没关且进程还在**。

半自动卡点自检（改 `human_gate.py` 后跑）：

```powershell
# 1) 非交互分支：出口码对不对（0/2/3/4/5/6）
python -c "import subprocess,sys;[print(a,subprocess.run([sys.executable,'<skill目录>\scripts\human_gate.py','--todo','TEST','--answer',a,'--no-record'],capture_output=True).returncode) for a in ['ok','skip','handoff','abort']]"
# 2) 真窗口：横幅出来了、标题变「等待人工」、按回车继续
python <skill目录>\scripts\console_run.py --title 卡点演示 -- python <skill目录>\scripts\demo_human_gate.py
type D:\logs\demo_human_gate_*.log | findstr /c:"需要人工操作" /c:"时限" /c:"人工结果"
type D:\logs\demo_human_gate_*.log.human.jsonl
```

四条都成立才算过：**横幅有「要做」/ 有时限才出现「时限」/ 按键后日志出现「人工结果」/ jsonl 有记录**。
