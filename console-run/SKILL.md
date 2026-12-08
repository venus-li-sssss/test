---
name: console-run
description: '唯一通道：`& explorer.exe "<启动_xxx.bat>"`（父进程 = explorer，不被宿主回收、窗口可见、Ctrl+C 像人工）。把命令跑在「独立 CMD 窗口」里，像人手双击一样——窗口不随 AI 对话结束被杀，脚本崩了窗口不关、报错留在屏幕上，输出同时落日志。用在：AI 跑脚本说执行完了但进程跟着对话没了、脚本报错窗口一闪就没/看不到异常、长任务（抓日志、压测、烧录、升级）跑一半被杀、要边跑边看输出、要留运行日志、脚本要给别人双击运行。触发词：独立窗口、新开CMD窗口、窗口不关、闪退、窗口一闪而过、看不到报错、进程被杀、对话结束进程没了、后台跑、detached、pause、start cmd k、日志落盘、脚本给别人用、explorer 拉起、查运行状态、看跑到哪了、进度、是不是卡住了、一直不动、秒查状态、长稳挂测、挂一夜、挂很久、10小时后停了、看门狗、watchdog。（半自动人工卡点 human_gate 已拆到 human-gate skill）'
---

# 独立控制台窗口运行（run like a human，窗口不随对话死）

## 这个 skill 解决什么

| 症状 | 根因 |
|---|---|
| AI 说"执行完了"，进程跟着对话一起没了 | 宿主在**工具调用结束时会把本次调用期间新建的进程一起回收**（Job Object / 进程树清理）。`start`、`os.startfile`、`CREATE_NEW_CONSOLE` 全都躲不过——实测连 `start notepad` 的 notepad 都会被带走 |
| 脚本异常，窗口一闪就没，看不到报错 | 用 `cmd /c` 跑（跑完就关窗）、或 Python 异常后进程退出，窗口没有 `pause` 顶着 |
| 长任务（抓日志/压测/烧录）跑到一半被杀 | 同上：前台命令有超时，超时即树杀 |

**唯一通道：`& explorer.exe "<bat>"`** —— cmd 的父进程是桌面 shell `explorer.exe`，不在宿主进程树里；窗口可见、Ctrl+C 与人工双击一致。`start` / `Start-Process` / `os.startfile` / `CREATE_NEW_CONSOLE` 都逃不出宿主 Job，别用。

## 通道（唯一）：`explorer.exe` + `启动_xxx.bat`

**就这一条，没有备选。** 脚本写成 `启动_xxx.bat`（GBK + CRLF），PowerShell 里一条命令拉起，窗口即插即用、Ctrl+C 像人工：

```powershell
& explorer.exe "D:\work\QDM559\脚本\升级脚本\挂测_868244083368683_组合7部件\启动_组合7部件.bat"
```

bat 骨架（照抄结构，`set` 一律 `set "VAR=value"` 带引号）：

```bat
@echo off
chcp 936
title 挂测_XXX
cd /d D:\work\...\挂测目录
set "PYTHONIOENCODING=gbk:replace"
set "PYTHONUNBUFFERED=1"
C:\Users\venus.li\AppData\Local\Programs\Python\Python310\python.exe -u xxx.py
pause
```

代理**不是必备项**：只有这个脚本要访问九号内网（`iot-test.ninebot.com` 这类，且本机无直连）时才加下面三行；普通抓日志、烧录、本地升级一律**不设**，设了反而把本机流量全绕进隧道。

```bat
set "HTTP_PROXY=socks5h://127.0.0.1:1080"
set "HTTPS_PROXY=socks5h://127.0.0.1:1080"
set "NO_PROXY=127.0.0.1,localhost"
```

为什么行（2026-12-08 实测）：

- 新 `cmd` 父进程是 **`explorer.exe`**，不在宿主进程树/Job 里 → 宿主回收带不走。对照：`Start-Process cmd.exe -ArgumentList "/k ..."` 的父链是 `Feishu.exe ← Feishu.exe ← msedge.exe`，05:54 被整棵 TerminateProcess，日志断在半句、无 traceback、无 KeyboardInterrupt、系统日志零事件、uptime 连续。
- 窗口可见、和人工双击 CMD 完全一致；`Ctrl+C` 是真正的 `CTRL_C_EVENT`，`time.sleep` 抛 `KeyboardInterrupt`，打断后窗口留在提示符。
- bat 必须 GBK+CRLF，`set VAR=value &` 会把 `&` 前空格写进值 → `PYTHONUTF8=0␠` 直接 `Fatal Python error: preconfig_init_utf8_mode`；代理串同理变 `...1080␠`，登录后立刻退出。`cd /d` 必须写在 `chcp` 之前。
- 编码：936 窗口下 `PYTHONIOENCODING=gbk:replace`；要 UTF-8 就用 `chcp 65001` + `PYTHONIOENCODING=utf-8`，两者别混。
- 边界：explorer 父进程仍在交互式会话 —— **关窗口 / 注销 / 切用户 / 重启会停**（锁屏没事）。
- 判别已脱开宿主：`Get-CimInstance Win32_Process -Filter "Name='python.exe'"` 顺 `ParentProcessId` 往上爬，终点是 `explorer.exe` / `wininit.exe` 才算安全。


## 半自动人工卡点 → 见 `human-gate` skill

需要「停下来等人按键 / 目视确认 / 插拔线缆」的步骤（`human_gate.py`：大纲 + 一步一屏、回车/N/S/M/Q 出口、`--answer` 非交互分支、jsonl 留痕）已拆到独立 skill **`human-gate`**（`test/human-gate`）。本 skill 只负责「把窗口弹起来、跑命令、落日志、扛长跑」。
带卡点的脚本必须用 `& explorer.exe "<bat>"` 起窗口（前台/IDE 里跑），否则 `human_gate` 会判 `no_tty`（exit 6）直接跳过。

## 四条硬规矩

1. **长任务不要直接前台跑**：超过 ~30 秒的（抓日志、压测、烧录、升级、批量循环）走 `& explorer.exe "<bat>"`。前台跑超时一到就是树杀，前面全白干。
2. **一定要有日志**：窗口能被人关、能被误点、能被系统回收，日志文件在才是证据。bat 里用 `scripts\console_tee.py` 把输出同时送到屏幕和 `logs\<脚本>_<时间>.log`，或脚本自己写日志。
3. **给人用的脚本出成 `.bat`**：启动逻辑全写在 bat 里，别人双击即可，末尾 `pause` 等人看完。

4. **自动做不了就卡住等人，不许假装做完** —— 这类步骤改用 `human-gate` skill 的 `human_gate.wait_human()`（见上节），不能吞掉、不能直接判 PASS。
## 长时间挂测（压力 / 升级，10H+）：要窗口，更要看门狗

适用：**上位机升级压力、ECU/平台升级压力、开关机找网**这类「需要人工看压力数据」的压测，一挂就是 10~24 小时。

**三条硬口径**

1. **必须弹可见 CMD 窗口**：这类压测人要实时看压力数据、进度、报错，静默跑等于没法判断，出问题也没有现场。
2. **必须脱离宿主进程树**：首选 `& explorer.exe "<bat>"`（父进程 = explorer，窗口可见、Ctrl+C 与人工一致）；代价是 explorer 父进程仍在交互式会话：**关窗口 / 注销 / 切用户 / 重启会停**（锁屏没事）。`Start-Process` / `start` / `CREATE_NEW_CONSOLE` 都挂在调用方进程树上——实测 **10.005H** 被整棵杀，日志停在「等待30s」、无 traceback、机器没重启。
3. **必须配看门狗**。explorer 只解决"不被 AI 会话杀"，解决不了脚本崩、界面卡死、串口被占。
   每 10 分钟判活：进程在不在 + 业务产物有没有在长；掉了就重启，卡死就杀掉重来。

**看门狗要点**

- 判活别只看 pid（会复用）：按命令行关键字找进程，
  `Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -like '*<脚本名>*' }`。
- 卡死判据用"业务产物在写"：`statistic_log_*.xlsx` 每轮写一次，mtime 超过 20 分钟没变 → 判卡死（比看日志更可靠）。
- 重启方式：看门狗里用 `& explorer.exe "<bat>"` 重新拉起（`Start-Process` / `start` 会挂回宿主树，重启了也白搭）；看门狗自己前台后台都行，别放进计划任务。
- 提权差异：目标程序若自动提权（如 Ninebot 上位机 `SerialTool.exe`），普通权限的看门狗杀不掉它
  （`taskkill /F` → 拒绝访问 / "There is no running instance"），杀进程那步要用管理员权限执行。

**补：CMD 里跑 Python 的三件套（2026-12-04 QDM559 ECU 平台升级挂测踩出来的）**

- **中文不乱码**：bat 存 **GBK+CRLF**、`chcp 936`，并且显式 `set PYTHONIOENCODING=gbk:replace` + `set PYTHONUNBUFFERED=1`。
  只 `chcp` 不设环境变量时，python 的 `print` 中文照样是方块/乱码；bat 存成 UTF-8 再 `chcp 65001` 会花屏。
- **只有连九号内网才走 socks**（普通任务别设）：这种情况下 CMD 里第一次跑先 `pip install "requests[socks]"`，否则 requests 报
  `Missing dependencies for SOCKS support`；代理串用 `socks5h://127.0.0.1:1080`（带 `h` 才会在跳板侧解 DNS）。
- **依赖别在窗口里现装**：脚本若自带 `import_or_install(...)`，缺模块时会现场 pip 装，网慢就是**静默几分钟**——
  看着和卡死一模一样（这就是"脚本一直卡住不动"最常见的真凶）。依赖事先装好；缺的用 `try/except` + 兜底常量绕，
  例：没 CAN 时 `zlgcan.zlgcan_init` 导入失败，用 `try/except` 定义 `ZCAN_USBCAN2 / ZCAN_TYPE_CAN / ZCAN_TYPE_CANFD`
  等常量就行，**不能整体注释掉导入**——类默认参数 `can_type=ZCAN_USBCAN2` 在模块加载时就要解析这个名字，会 `NameError`。
  自检方式：`python -c "import runpy;runpy.run_path('<脚本>', run_name='import_only');print('IMPORT_OK')"`，
  必须 10 秒内出 `IMPORT_OK`；如果它开始 pip 下载，说明还在走自动安装。

**必须一起满足的条件**

- 桌面保持**登录 + 不锁屏**（防锁屏 F15 `/interval:30`），睡眠/休眠设 0；注销或切用户 = 任务停。
- 电源：台式机无所谓；笔记本别跑到休眠（睡眠设 0、"接通电源不休眠"），休眠 = 窗口和进程一起停。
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
   在工具调用结束时都会被回收（实测 `start notepad` 的 notepad 也活不过那次调用）。唯一解药：`& explorer.exe "<bat>"`（父进程变成 explorer，不在宿主树里）。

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
9. **IDE 里跑 bat 看不到窗口**：IDE 接管了输出；要窗口就 `& explorer.exe "<bat>"` 或直接双击 bat。
12. **日志目录别写死盘符**：`D:\logs` 在没 D: 盘的机器上开不出日志；没 D: 就写 `%USERPROFILE%\logs`。
14. **`cd /d <工作目录>` 必须写在 `chcp 65001` 之前**：chcp 之后 cmd 改按 UTF-8 重新读 bat，
    GBK 写的中文路径会变乱码 → `cd` 静默失败，后面的命令全跑在 `C:\Windows\System32`
    （实测表现：pytest 报 `PytestCacheWarning: could not create cache path C:\Windows\System32\...`、
    `file or directory not found`，看着像"路径写错了"，其实是 cd 没生效）。
15. **bat 里别塞中文命令行参数**：从别的 shell（尤其 UTF-8 管道的 AI 工具）拼 bat 时，中文参数会被代码页搞坏；工作目录放在 bat 里按 GBK 写 `cd /d`，命令行只传脚本名。

## 配套文件

- （旧）`scripts/console_run.py` — 早期 schtasks 通道的启动器，现已停用，仅备查
- `scripts/console_tee.py` — 窗口里干活的：跑目标命令，输出同时进窗口与日志；异常/退出码/耗时全部留痕
- `scripts/soak_watchdog.py` — 长稳看门狗：按命令行关键字判活（自动排除自身）+ 按产物 mtime 判卡死；重启那步改成 `& explorer.exe "<bat>"`（原来是 schtasks /run），退出码 0/10/11
- `scripts/enumwin.ps1` — 列当前所有可见窗口标题 + pid（查窗口到底弹没弹、叫什么）

> 人工卡点的脚本（human_gate.py / demo_human_gate.py）、它的自检与踩坑都在 **human-gate** skill 里。

## 自检（30 秒版）

```powershell
# 1) 造个会崩的脚本，并给它配一个 explorer 用的 bat（python 指向 boom.py）
python -c "print('ok'); raise RuntimeError('boom')" > %TEMP%\boom.py
# 2) explorer 拉起
& explorer.exe "%TEMP%\boom.bat"
```

过 = **屏幕上有窗口且停在 pause** / **`%TEMP%\boom.log` 里有 traceback** / **Ctrl+C 能打断回到提示符**。