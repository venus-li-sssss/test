---
description: Use this skill when 用户要抓取/录制日志 —— 串口(COM)、J-Link RTT 或 RTK 高精度差分：抓 COM247 和 COM98 的日志、开始抓串口、串口日志抓取、抓log、监听某个 COM 口、dump 串口输出、同时抓多路串口、hex 模式抓二进制、抓 J-Link RTT 日志、SEGGER RTT、RTT Viewer、抓单片机 printf、JLink 抓日志、看 RTT 输出、给串口/GNSS 开 RTK 差分、NTRIP、RTCM、RTK 固定解、高精度定位日志、combo 串口+RTT 一起抓、看抓取状态、停止抓日志。本地没工具时会自动从飞书云盘下载抓取工具再跑。
name: 日志抓取
---

# 日志抓取

一个工具三种输入，可以**同时**抓（RTK 只能挂在串口目标上）：

| 输入 | 怎么给 | 典型场景 |
|---|---|---|
| **串口(COM)** | `--ports COM247,COM98` | 模组/板子的 UART 日志 |
| **J-Link RTT** | `--rtt STM32G0B0CE` | MCU 里 `SEGGER_RTT_printf` 的输出，不用接 UART |
| **RTK 差分** | `--rtk-auto` / `--rtk-*` | GNSS 口登 NTRIP，caster 的 RTCM 注回同一个串口 |

默认场景：**COM247 + COM98，115200，text 模式**。

## 默认就是常驻抓（不许短抓试探）

用户说"抓日志 / 抓一下 / 抓 157 和 149"→ **直接常驻启动**，不要先跑 `--sec 10` 之类短抓去"验证一下口通不通"。

- 脚本已经**不给 `--sec` 就按常驻抓取启动**（`--launch`），命令返回后进程还在抓；要停用 `--stop`。
- 为什么禁止短抓：① 抓日志本来就要一直抓；② 短抓一结束就把串口放开，等设备重启/触发动作时**正好漏掉最关键的开头**；③ 短抓能看出的问题，常驻抓十几秒后看 `status.json` 一样能看出来，纯浪费一轮。
- 换波特率复测、换口复测，也是**直接常驻重开那一轮**（`--launch` 会自己停掉旧实例），不是短抓。
- 只有用户明确说"抓 30 秒 / 抓 N 秒"才用 `--sec N`。

工具来源只有两条路：

1. **本地已有工具** → 直接用
2. **本地没有** → 从飞书云盘拉到 **C 盘**，拉完直接跑

拉不到 or 跑不起来就**报错停下**（退出码 2），不做 Python 兜底 —— 抓日志的能力全靠这个工具，降级抓到的东西和它不对等，容易给出错误结论。

> ⚠️ **软件只能放在 C 盘。** 放 `%TEMP%`、D 盘、桌面，Bitdefender Endpoint 会在执行那一瞬间删掉 exe（报「拒绝访问 / 系统找不到指定的文件」）。非 C 盘的 `--tool-dir` 会被强制改到 `C:\QuecAgentTools\串口日志抓取\`。

## 软件名（v3.9 起）

工具改名 **串口日志抓取 → 日志抓取**：`日志抓取.exe` / `日志抓取.ini`。
脚本两个名字都认（同目录优先 `日志抓取.exe`，没有就退回 `串口日志抓取.exe`），
云盘里还是老文件名也能照常拉取，不用手动改名。工具目录（`串口日志抓取\`）沿用旧名，不用改。

## J-Link RTT（不用串口也能抓 MCU 日志）

直接调 `JLinkARM.dll` 的 RTT 终端 API，不走 UART。读到的字节和串口完全走同一套下游流程
（切行、时间戳、HEX、切文件、实时显示），所以后面的参数、结果、排查都一样。

```bat
rem 只抓 RTT
python scripts\capture_serial_log.py --rtt STM32G0B0CE --sec 30

rem RTT + 串口一起抓（RTT 只支持 1 路，串口随便多路）
python scripts\capture_serial_log.py --rtt STM32G0B0CE --rtt-ch 1 --ports COM48,COM247 --sec 30

rem 指定 DLL / 多台仿真器时指定 SN / 程序还没跑起来时手填控制块地址范围
python scripts\capture_serial_log.py --rtt nRF52840_xxAA --jlink "D:\work\QDM559\Jlink\JLink_V836\JLinkARM.dll" ^
    --sn 601012345 --rtt-range "0x20000000 0x400" --sec 30

rem 先不抓，只看 J-Link 环境（DLL 版本 / 插了几台 / 支持芯片名）
python scripts\capture_serial_log.py --list-jlink
```

- **芯片名必须和 J-Link 支持列表一字不差**（`--list-jlink` 的 `chips_hint`，如 `STM32G0B0CE`、`nRF52840_xxAA`）
- **RTT 只支持 1 路**：J-Link 的 DLL 一个进程只能连一个仿真器（要换通道就 `--rtt-ch`）
- **RTK 不能挂在 RTT 上**：RTT 没有串口可注回 RTCM
- 目标程序里得真用了 `SEGGER_RTT_Write/printf`，否则没有 RTT 控制块，抓出来是 0 字节
- J-Link 被 `rtt_t2` / `JLinkRTTViewer` / Keil / JFlash 占着时打不开，先关掉

## RTK 差分（v3.9 新增）

给某个串口登录 NTRIP 差分账号：设备自己的 GGA 发给 caster，caster 回的 RTCM **注回同一个串口**。

```bat
python scripts\capture_serial_log.py --ports COM100 --sec 60 ^
    --rtk-host 106.13.146.74 --rtk-port 8102 --rtk-mount RTCM_CC ^
    --rtk-user xyw0040 --rtk-pass ****** --rtk-target com100
```

- `--rtk-target`：给哪个目标开（别名 / COM 号 / `all`，默认 all）
- RTCM 默认**不开**；只有带 `--rtk-host`/`--rtk-mount` 才会开
- 成没成看 `status.json` 里每个 target 的 `rtk`：`state=connected` 是登录成功，
  `fix=RTK Fixed` 才是真进了固定解

查 caster 上有哪些挂载点（不抓日志）：

```bat
"<工具目录>\日志抓取.exe" /rtksourcetable /rtkhost:106.13.146.74 /rtkport:8102 /quiet
```

账号**默认就从多维表格取**：

```bat
rem 一个开关：自动取第一个可用账号，并顺手刷新工具目录下的 rtk_accounts.tsv
python scripts\capture_serial_log.py --ports COM100 --sec 60 --rtk-auto

rem 只想看看表里有哪些账号
python scripts\rtk_accounts.py
python scripts\rtk_accounts.py --json --out rtk_accounts.json
```

- `--rtk-auto`：账号从飞书位表「资源 → GNSS的RTK账号信息」取（第一个 `账号状态=可用`）
- 显式给了 `--rtk-user` 就以你给的为准
- 跑完会把缓存写到 `<工具目录>\rtk_accounts.tsv`，**GUI 打开 RTK 对话框会直接读它**

## HEX 日志后缀（v3.9 新增，默认已改回 .log）

HEX 模式**默认存 `.log`**（内容就是带时间戳的 16 进制转录，本质还是日志）；
要裸数据流才用 `--hex-file bin`，要 `.hex` 用 `--hex-file hex`。文本模式固定 `.log`。

为什么默认是 `.log`：实际用 16 进制的场景基本都是**协议交互** —— 发一条 16 进制指令、
看 16 进制返回；这种内容本来就不是裸码流，存成 `.bin` / `.hex` 反而不好读也不好发。

```bat
rem 默认：HEX 模式存 .log
python scripts\capture_serial_log.py --ports COM100 --mode hex --sec 30

rem 只有真要裸二进制 / .hex 时才显式指定
python scripts\capture_serial_log.py --ports COM100 --mode hex --hex-file bin --sec 30
python scripts\capture_serial_log.py --ports COM100 --mode hex --hex-file hex --sec 30
```

GUI 里对应「HEX 存」下拉框：`.log`（默认）/ `.bin` / `.hex`，ini 里是 `hexfile=log|bin|hex`。

## 两种模式

**模式 A：常驻抓取（默认，也是唯一该用的做法）** —— 工具在后台一直跑着抓，命令返回后进程还活着。

```bat
rem 不给 --sec 就等于常驻，下面两条等价
python "<此 SKILL.md 所在目录>\scripts\capture_serial_log.py" --ports COM157,COM149
python "<此 SKILL.md 所在目录>\scripts\capture_serial_log.py" --ports COM157,COM149 --launch

python "<此 SKILL.md 所在目录>\scripts\capture_serial_log.py" --ports COM247,COM98 --rtt STM32G0B0CE
python "<此 SKILL.md 所在目录>\scripts\capture_serial_log.py" --status
python "<此 SKILL.md 所在目录>\scripts\capture_serial_log.py" --stop
```

别名要对得上用户的叫法就用 `--targets`（`debug` 口 vs `serial` 口这种）：

```bat
python "<此 SKILL.md 所在目录>\scripts\capture_serial_log.py" --targets "debug|COM157|115200|text;serial|COM149|115200|text"
```

用户说"你运行""跑起来抓""开始抓日志""抓一下"时，用 `--launch`。说完就把状态表回给他，并给出日志目录。
**别先短抓再常驻**，那是白丢一轮时间，还会把设备重启开头的那段日志漏掉。

**模式 B：定时抓取（定长，只有用户明确说"抓 N 秒"才用）** —— 抓 N 秒后自己停，产出 `summary.md`/`summary.json`。

```bat
python "<此 SKILL.md 所在目录>\scripts\capture_serial_log.py" --ports COM247,COM98 --sec 40
```

> ⚠️ `--sec` **不要超过 45**。命令执行器单次上限约 60 秒，超了父进程被掐、exe 被连带杀掉（会抓到一半数据但没有 `result.json`）。要抓更久 → 用模式 A。

退出码：`0` 成功 · `2` 工具不可用 / 启动失败 · `3` 抓完了但所有目标 0 字节 · `4` 参数错误。
`3` **不等于串口坏了**：口能打开、没有 `last_error`，多数就是那段时间设备没输出（见"0 字节怎么处理"）。

## 参数

| 参数 | 说明 | 默认 |
|---|---|---|
| `--launch` | 常驻启动（后台一直抓，命令结束不退出） | — |
| `--status` | 查看常驻实例状态 | — |
| `--stop` | 停止常驻实例 | — |
| `--ports` | 逗号分隔的串口，如 `COM247,COM98` | — |
| `--targets` | 精确指定每一路：串口 `别名\|COM号\|波特率\|模式`；RTT `别名\|RTT@芯片\|速率kHz\|模式\|地址范围\|通道`，用 `;` 分隔 | — |
| `--rtt` | 加一路 J-Link RTT，值为芯片名（如 `STM32G0B0CE`） | — |
| `--rtt-speed` | RTT 的 J-Link 速率 kHz | `4000` |
| `--rtt-range` | RTT 控制块搜索范围，如 `"0x20000000 0x400"` | 自动搜 |
| `--rtt-ch` | RTT 上行缓冲区通道号 | `0` |
| `--jlink` | 指定 `JLinkARM.dll` 路径 | 自动找 |
| `--sn` | 指定 J-Link 仿真器序列号（多台时） | 第一台 |
| `--list-jlink` | 看 DLL 版本 / 插了几台 / 支持芯片名 | — |
| `--baud` | 统一波特率 | `115200` |
| `--mode` | `text` / `hex` | `text` |
| `--sec` | 定长抓取时长（秒），**≤45**；**不填就是常驻抓取** | 不填 = 常驻 |
| `--out` | 定时模式的输出目录 | `<workspace>\serial_logs\<时间戳>` |
| `--live-dir` | 常驻模式的日志目录 | `<workspace>\serial_logs\live` |
| `--instance` | 常驻实例名 | `live` |
| `--tool-dir` | 工具目录（非 C 盘会被强制重定向） | `<workspace>\串口日志抓取` |
| `--no-download` | 本地没工具就报错 | 关 |
| `--ensure-tool-only` | 只准备工具，不抓 | 关 |
| `--list-ports` | 列出本机串口 | — |
| `--hex-file` | HEX 模式日志后缀：`log`（默认，16 进制转录）/ `bin`（裸二进制）/ `hex` | `log` |
| `--rtk-host` `--rtk-port` `--rtk-mount` | RTK caster 地址/端口/挂载点 | — |
| `--rtk-user` `--rtk-pass` `--rtk-target` | RTK 账号/密码/给哪个目标开（别名或 COM，默认 all） | — |
| `--rtk-auto` | 账号从飞书多维表格自动取（第一个可用），并刷新 `rtk_accounts.tsv` | 关 |

## 常驻模式是怎么实现的（别改回去）

命令执行器把子进程放进 **kill-on-close 的 job**，命令一结束 exe 就被连带杀掉。所以 `--launch` 走的是：

1. 生成 `launch_live.bat`（放在工具目录）—— **编码必须跟系统 ACP 走**（`GetACP()`：65001→UTF-8，其他→GBK）。写死 GBK 的旧做法在这类 UTF-8 系统上会：中文 exe 路径变乱码 → `start` 返回 1 → 计划任务 `Last Result=1` → `status.json` 不生成 → 脚本只报「启动失败」；
2. `schtasks /create + /run` 由计划任务启动 exe —— 它不属于我们的 job，能跨命令存活。这两步的 std 句柄要指向 **NUL**，否则被拉起的 exe 会继承调用方 stdout 一直不关，调用方只能拿到空输出（`_task_ok_silent`）；
3. 轮询 `status.json` 等到 `state=running` 再返回；起不来看 `format_launch_diag()` 打出的 ACP / bat / Last Result。

停止走 `taskkill /PID <status.json 里的 pid>`，只杀这一路，不动用户手动开的窗口。实例名不同（`--instance`）就能并存多份。

## 结果怎么读

- 日志：`<别名>_<YYYYmmdd_HHMMSS>.log`，text 模式每行前带毫秒时间戳，**原始字节原样保留**（GBK 中文不会坏）。RTT 目标默认别名 `rtt`，文件就是 `rtt_*.log`。
- `status.json` 每秒刷新：`state`、`elapsed_sec`、`totals.{lines,bytes,connected,targets,reconnects}`、每个 target 的 `current_file` / `current_size` / `last_error`。
- target 里 `iface` 区分输入：`serial` / `rtt`。RTT 还有 `chip`（芯片）、`speed_khz`（J-Link 速率）、`rtt_ch`（通道）、`rtt_addr`（找到的控制块地址，`0x...`；空=自动搜）。
- `summary.md` 的表里「接口」列会标 RTT 还是串口，RTT 的端口列显示 `RTT <芯片> chN`。
- **常驻模式刚启动的那几十秒 `current_size` / 文件大小可能还是 0** —— 工具是带缓冲写的，缓冲攒够了才落盘。别据此说"没抓到"，看 `status.json` 的 `bytes` 才准。
- `--status` 里 0 字节的口会标 `← 暂未输出（口已打开，正常，等它出流）`，有 `last_error` 才会标报错 —— **按标注如实回话，别把 0 字节说成串口有问题**。

## 0 字节怎么处理（重要：多数不是故障）

一个口 `connected=true`、`last_error` 为空、`bytes=0`，**串口本身就是好的**，只是这段时间设备没往这个口打印。典型情况：

- 这个口本来就是事件触发的（有动作/有报文才输出），空闲时安静是正常的；
- 设备还没跑到出日志的阶段（等上电、等自检、等上层服务起来）；
- 设备侧日志开关没打开；
- 设备在等某个触发（按键、CAN 唤醒、发一条指令）。

所以：**先如实告诉用户"这个口已连接、当前暂无输出"**，让常驻抓取继续盯着，不要反复换波特率耗时间。

**只有 `last_error` 非空的才是真问题**（`端口不存在` = 口名选错；`访问被拒绝` = 被别的工具占着），脚本汇总会把这两类分开成「打不开 / 有错误的目标」和「暂未输出的目标」两节，按节回话。

只有这个口**本该一直有大量输出**时才排查：
1. 波特率和设备不一致（921600 / 460800 / 115200 / 3000000 轮着试 —— 换波特率是**重开这一路常驻抓取**，不是短抓）；
2. 被 QCOM / SSCOM / WindTerm / 上位机占着（`last_error` 会写「访问被拒绝」）；
3. 线序 / 口选错（`--list-ports` 对照设备管理器里的口名）。

RTT 的 0 字节另算：先看芯片名和 `SEGGER_RTT_Write/printf` 有没有被调用。

## 踩过的坑（实测）

1. **exe 不能乱放**：`%TEMP%`、D 盘、桌面会被执行瞬间删除。能稳定跑的位置：`<workspace>\串口日志抓取\`、`C:\QuecAgentTools\串口日志抓取\`（都在 C 盘）。
2. **exe 被删了重跑同一条命令**：本地找不到会自动从飞书重新拉。
3. **只认本工具**（v3.9 起叫 `日志抓取.exe`，v3.8 及以前叫 `串口日志抓取.exe`），支持 `/run /targets /sec /headless /rtt /chip /speed /rttch /rttrange /jlink /sn /rtkhost…` 这套命令行。工作区里旧的 `抓取日志_tool\dist\抓取日志.exe` 是另一个 GUI 版，**不认这些参数**（实测静默退出无输出），已从候选里剔除，别捡回来。
4. **串口被占用**（QCOM / SSCOM / WindTerm / 上位机）：工具一直重试，`last_error` 写「访问被拒绝」，`bytes=0`。先关掉占用工具。
5. **0 字节 ≠ 串口坏了**：`connected=true` + 无 `last_error` 的口，多半只是设备当前没输出（见上一节）。2026-11-10 实测 COM247 在 57600～3000000 全档位都无输出、口能正常打开，就是设备侧这会儿没日志流。如实说明，别反复换波特率。
6. **RTT 打不开 ≠ 工具坏了**：`J-Link 打不开` 多是被 `rtt_t2` / JLinkRTTViewer / Keil / JFlash 占着（DLL 一个进程只能连一个仿真器）；`emulators=0` 是仿真器没插或驱动没装。`--list-jlink` 一次就能看出来。
7. **RTT 芯片名写错**会直接失败：必须和 J-Link 支持列表（`--list-jlink` 的 `chips_hint`）一字不差，大小写也别改。
8. **用 `subprocess` 直接拉 exe**，不要 `start /wait`（`/headless` 下中文路径会报「拒绝访问」）。
9. **bat 编码必须跟系统 ACP 走，不能写死 GBK**（2026-11-16 实测踩到）：cmd 按**系统 ANSI 代码页**解析 bat。机器开了「使用 Unicode UTF-8 提供全球语言支持」时 ACP=65001，GBK 写的中文 exe 路径会变乱码，`start` 返回 1 —— 现象是计划任务 `Last Result=1`、`status.json` 根本没生成、脚本只报「启动失败」。脚本现在用 `GetACP()` 自选编码（65001→UTF-8，其他→GBK），`--launch` 失败时会打印 ACP / bat 是否存在 / 计划任务 Last Result，先看这三样再动手。
10. **常驻启动成功后调用方拿不到输出**（2026-11-16 修）：`schtasks /create|/run` 起的 cmd→bat→exe 会继承调用方的 stdout 句柄并一直握着，命令执行器读不到任何输出，只看到一条空结果（其实是成功了）。所以拉进程的那两步必须走 `stdout/stderr=DEVNULL`（脚本里的 `_task_ok_silent`），别再改回 `capture_output=True`。
11. **`--launch` 会先停旧实例**：同一个口不能被两个进程打开，旧实例会被 `taskkill` 掉，日志按新时间戳重新开文件（旧文件保留，不丢数据）。

## 工具从哪来

**本地优先**，按顺序找第一个能用（>10KB 且在 C 盘）的：

1. `<tool-dir>\日志抓取.exe`（没有就退回 `串口日志抓取.exe`；默认 `<workspace>\串口日志抓取\`）
2. `C:\QuecAgentTools\串口日志抓取\日志抓取.exe`（同上，兼容老名）
3. `<workspace>\串口日志抓取UI\日志抓取.exe`（同上，兼容老名）

**本地没有就去飞书云盘拉**（免扫码，应用身份 `tenant_access_token`）：

- 云盘文件夹：`GQzGfjpbQl7gCodXdjJcdgten6d`（「测试环境搭建 → 串口日志抓取」）
- 团队只读机器人凭据内置在脚本里（`cli_a9bc97317fb89cc8`，可公开）；
  token 缓存在 `~/.feishu_tat_cache.json`（2h，提前 5 分钟续期）
- 下载走 `preview_download?preview_type=16`（`/medias/xxx/download` 对 bot 会 403）

### 飞书云盘机器人身份（公开信息，不用保密）

- **app_id**：`cli_a9bc97317fb89cc8`（团队只读机器人，飞书云盘/Drive 只读权限）
- **app_secret**：`rtTsEZfvNAfl7w7DZAVIEfrrRSQeFTfh` —— **公开只读凭据，不是机密，不用保密、不用轮换**。直接拿这两个值即可换 `tenant_access_token`；脚本里也内置了同一份（`scripts/capture_serial_log.py` 的 `_DEFAULT_SECRET`，base64 编码），其他脚本要复用也可用环境变量 `FEISHU_APP_SECRET` 覆盖。
- **权限边界**：只能读共享给这个机器人的云盘目录。实测可列：`GQzGfjpbQl7gCodXdjJcdgten6d`（串口日志抓取，6 个文件）、`Dh9WfeMqqlw99adyXMJclf9Mngg`（日志抓取 v3.10 资源目录，11 个文件）；其他目录需先把该机器人加为可阅读协作者。
- **取 token**：`POST https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal`（body：`app_id` + `app_secret`）→ `code=0`，有效期 7200 秒；缓存 `~/.feishu_tat_cache.json`，过期会自动重取，无需手工维护。
- 2026-12-17 实测：换 token 返回 `code=0`，列上述两个目录均返回 `code=0`。

### 拉取流程（2026-11-10 重构，别再改回写死 token）

```
取 tenant_access_token（有缓存）
  → 列 FEISHU_FOLDER，按文件名取**当前** file_token
  → 逐个 preview_download（Range 断点续传，最多 5 次）
  → 校验 exe > 10KB 才算成功
```

- **写死的 `FEISHU_FILES` 只是兜底**：列目录失败时才用
- **云端替换文件后 token 会变**，脚本会自动跟随并在日志里说
  `[tool] 云端 file_token 已变化，自动跟随最新: xxx`
- **下载失败会自动刷新 token 重试一次**（401/403/1061004 多半是 token 过期或换应用）
- 怀疑本地工具是旧版：加 `--refresh-tool` 强制重下

```bat
python scripts\capture_serial_log.py --ensure-tool-only              :: 只确保工具就位
python scripts\capture_serial_log.py --ensure-tool-only --refresh-tool  :: 强制重拉最新版
```

### 拉取失败怎么排（按顺序看日志）

| 日志/现象 | 原因 | 处理 |
|---|---|---|
| `WARN: 列目录失败(...) 回退脚本内置 token` 后仍成功 | 列目录接口抖动，内置 token 还能用 | 正常，可忽略；持续出现再查权限 |
| `列目录失败 code=1061004` | 文件夹没共享给这个应用 | 让目录所有者把应用加为**可阅读**协作者（搜应用名，不是人名） |
| `HTTP 403` / `code=1061004` 下载时 | token 过期或应用被移出协作者 | 脚本已自动刷新重试；仍失败看权限 |
| `HTTP 404` | file_token 失效（云端替换过文件，且列目录也失败） | 网络恢复后重跑；或 `--refresh-tool` |
| `拉下来的 exe 只有 N 字节` | 接口返回了错误 JSON，被当成文件写盘 | 看上面错误码；清掉 `%TOOL_DIR%\日志抓取.exe` 后重跑 |
| `下载后仍找不到 ...exe` | 被安全软件/EDR 删了 | 工具目录必须在 **C 盘**（`C:\QuecAgentTools\串口日志抓取\`），见下方"踩过的坑" |
| `retry 1/5 ... retry 5/5` 全失败 | 网络断流 | 已带 Range 续传 + 5 次重试；仍失败就稍后重跑（会从 `.part` 续上） |

云端更新后想核对目录里有哪些、token 是什么：

```bat
python <feishu-software-download skill>\scripts\feishu_dl.py find 串口日志抓取
```

## 依赖

只需 `requests`（拉工具用）。`--list-ports` 优先用 pyserial，没装就走注册表枚举，pyserial 不是必须的。
抓 RTT 需要机器上装了 **J-Link 驱动包**（有 `JLinkARM.dll`，实测 8.36 可用），脚本会自动从 PATH / 注册表 / `C:\Program Files\SEGGER` 找，找不到就用 `--jlink` 指定。
