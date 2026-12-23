---
description: Use this skill when 用户要抓取/录制日志 —— 三种接口：串口(COM)、J-Link RTT、CAN。抓 COM247 和 COM98 的日志、开始抓串口、串口日志抓取、抓log、监听某个 COM 口、dump 串口输出、同时抓多路串口、hex 模式抓二进制、抓 J-Link RTT 日志、SEGGER RTT、RTT Viewer、抓单片机 printf、JLink 抓日志、看 RTT 输出、**抓CAN日志、CAN总线日志、CAN抓包、ZLG/致远 CAN 卡、USBCAN、USBCANFD、asc 日志、CAN 导出 Excel、和 ZCANPRO 一样格式**、给串口/GNSS 开 RTK 差分、NTRIP、RTCM、RTK 固定解、高精度定位日志、combo 串口+RTT 一起抓、看抓取状态、停止抓日志。本地没工具时会自动从飞书云盘下载抓取工具再跑。
name: 日志抓取
---

# 日志抓取

**三种接口**，串口和 RTT 可以同时抓、可以多路：

| 接口 | 怎么给 | 典型场景 |
|---|---|---|
| **串口(COM)** | `--ports COM247,COM98` | 模组/板子的 UART 日志 |
| **J-Link RTT** | `--rtt STM32G0B0CE` | MCU 里 `SEGGER_RTT_printf` 的输出，不用接 UART |
| **CAN** | `capture_can_log.py --device USBCAN2` | ZLG CAN 卡抓总线，**输出 ZCANPRO 同款 asc / Excel** |

RTK 差分**不算第四种接口** —— 它是挂在**某个串口目标**上的附加能力（GNSS 口登 NTRIP，
caster 的 RTCM 注回同一个串口），参数是 `--rtk-auto` / `--rtk-*`。

串口 / RTT / RTK 走官方 exe（`capture_serial_log.py`）；**CAN 是独立脚本 + 外置 ZLCAN 文件夹**
（`capture_can_log.py`，见下面「CAN 日志」）。两条线互不依赖 ——
**ZLCAN 文件夹没有只是抓不了 CAN，别的照常**。

默认场景：**COM247 + COM98，115200，text 模式**。

## 三种接口的配置项（互不相同，别混着填）

| 配置项 | 串口(COM) | J-Link RTT | CAN |
|---|---|---|---|
| 目标怎么给 | `--ports COM247,COM98`<br>或 `--targets 别名\|COM号\|波特率\|模式` | `--rtt <芯片>`<br>或 `--targets 别名\|RTT@芯片\|速率kHz\|模式\|地址范围\|通道` | `--device <卡型号> --chn <通道>` |
| 速率 | `--baud`（默认 `115200`） | `--rtt-speed` J-Link kHz（默认 `4000`） | `--baud`（默认 `500000`）+ `--canfd --dbaud` |
| 数据形态 | `--mode text/hex` + `--hex-file log/bin/hex` | `--mode text/hex` | `--format asc/csv/xlsx` + `--encoding` |
| 硬件定位 | COM 号 | 芯片名（必填）+ `--sn` 选仿真器 + `--jlink` 指 DLL | `--dev-index` 第几块卡 + `--chn` 第几路 + `--zlcan-dir` SDK 文件夹 |
| 特有 | — | `--rtt-range` 控制块地址范围、`--rtt-ch` 通道 | `--id` 只记某些帧、`--max-mb` 切文件、`--wait-ms` |
| 环境自检 | `--list-ports` | `--list-jlink` | `--list-devices` / `--check` |
| 跑哪个脚本 | `capture_serial_log.py` | `capture_serial_log.py` | `capture_can_log.py` |

三种接口各一条完整命令，看配置怎么落：

```bat
rem 串口：哪个口 + 波特率 + text/hex
python scripts\capture_serial_log.py --ports COM247,COM98 --baud 115200 --mode text --launch

rem RTT：芯片 + J-Link 速率 + RTT 通道（多台仿真器再给 --sn，找不到 DLL 给 --jlink）
python scripts\capture_serial_log.py --rtt STM32G0B0CE --rtt-speed 4000 --rtt-ch 0 --launch

rem CAN：卡型号 + 通道 + 波特率 + 输出格式
python scripts\capture_can_log.py --device USBCAN2 --chn 0 --baud 500000 --format asc,csv --sec 30
```

RTK 是**串口接口上的附加配置组**（`--rtk-host/--rtk-port/--rtk-mount/--rtk-user/--rtk-pass/--rtk-target`
或 `--rtk-auto`），给了 `--rtk-target` 才指定挂在哪个串口目标上。

工具来源只有两条路：

1. **本地已有工具** → 直接用
2. **本地没有** → 从飞书云盘拉到 **C 盘**，拉完直接跑

拉不到 or 跑不起来就**报错停下**（退出码 2），不做 Python 兜底 —— 抓日志的能力全靠这个工具，降级抓到的东西和它不对等，容易给出错误结论。

> ⚠️ **软件只能放在 C 盘。** 放 `%TEMP%`、D 盘、桌面，Bitdefender Endpoint 会在执行那一瞬间删掉 exe（报「拒绝访问 / 系统找不到指定的文件」）。非 C 盘的 `--tool-dir` 会被强制改到 `C:\QuecAgentTools\串口日志抓取\`。

## 软件名（v3.9 起）

工具改名 **串口日志抓取 → 日志抓取**：`日志抓取.exe` / `日志抓取.ini`。
脚本两个名字都认（同目录优先 `日志抓取.exe`，没有就退回 `串口日志抓取.exe`），
云盘里还是老文件名也能照常拉取，不用手动改名。工具目录（`串口日志抓取\`）沿用旧名，不用改。

## v3.11 改了什么（2026-12-23，拔线不再占串口 + 边抓边改别的口）## v3.12（2026-12-23）插拔恢复提速 —— 现场最重要的一版

v3.11 的自愈有两个真问题，用户实测「插拔后大概率还是恢复不了、只能重启软件」：

1. **`GetPortNames()` 被当成闸门**：枚举有缓存/延迟，误判一次就压根不去 `Open()`，永远卡在 WAIT。
   v3.12 起枚举**只作参考**，重连永远真试一次 `Open`。
2. **卡在 `Read()` 时只 `Dispose` 踢不动**：.NET 关串口还要等它自己那个 `WaitCommEvent` 的 IRP，
   设备拔了那个 IRP 永远不完成 → `Dispose` 一起挂死 → 句柄一直被本进程占着。
   v3.12 的做法：反射挖出 `SerialPort` 内部的 `SafeFileHandle` → `CancelIoEx(handle, NULL)`
   取消该句柄上**所有**挂起 I/O（Read 立刻带 `ERROR_OPERATION_ABORTED` 返回）→ 再把 `Close`
   丢到独立后台线程等（`ClosePort(t, waitMs)`）。工作线程、看门狗都不会被拖死。

另外三条：

- **重连节奏**：掉线后 0.3s（前 10 秒）→ 0.8s（10~60 秒）→ 封顶 1.5s；**收到数据就把断开计时清零**
  （v3.11 只在 Open 成功时重置，退避会一路涨到 5 秒，这就是「恢复太慢」）。
- **端口自动跟随**：插拔后 COM 号变了（换个 USB 口尤其常见），按设备友好名（WMI `Win32_PnPEntity`）
  找回新号继续抓，日志写 `=== 端口跟随：COM129 → COM131（设备 …）===`；同名多口不跟，别人正在用的口不抢。
- **Open 半途失败也释放句柄**：`SerialPort.Open()` 抛异常时对象里可能已经 `CreateFile` 成功了，
  v3.11 那个 `sp` 从没 Dispose —— 这是「软件自己占着串口」的第二个来源。

实测（COM129，`ReadTimeout=60s` 模拟卡死）：句柄挖到 → `CancelIoEx=True` → 读线程 1.5s 内以
「已中止 I/O 操作」返回 → `Close` 25ms → 30ms 后重开同口成功。



| 症状（v3.10 及以前） | v3.11 |
|---|---|
| 设备反复断开重连后有概率**句柄不释放**：数据收不到、插回来也打不开、重连一直失败，**只能关掉软件重开** | ① 空闲时每 1 秒体检「设备还在不在系统里」，没了就主动释放句柄；② 每路串口多一个**看门狗线程**（400ms）：设备消失而句柄还占着 → 跨线程强制 `Dispose` 把卡死的 `Read` 踢醒；设备回来了但旧句柄 3 秒没收到一个字节 → 同样强制释放后自动重开 |
| 停止抓取时线程卡在 `Read` 上没退 → 僵尸线程占着串口，再点启动就「拒绝访问」 | 停止时 Join 超时后强制释放句柄再等 3 秒；上一轮线程没退干净时点启动会先释放句柄并提示，不再硬开第二路 |
| 只要**任何一路**在跑，端口/波特率/模式/接口/增删改**全部禁用**，想改另一个口必须「全部停止」 | **按路锁定**：只看列表里选中的那一路在不在跑；没在跑的路随时改、能加、能删。日志目录/切割大小/HEX 每行字节属全局项，随时可改（对下一次启动的目标生效）。单击列表行即载入编辑栏 |
| 两路指向同一个 COM 时第二路会去抢句柄（表现为占用/拒绝访问） | 启动前拦截：提示「COMx 已经被『某路』抓着，先停掉那一路」 |

诊断日志（`<日志目录>\script_logs\script_<别名>_<时间>.log`）里能看到新痕迹：
`[watchdog] COMx 已从系统消失但句柄还占着，强制释放串口`、`=== WAIT COMx：设备还没出现 ===`。

> ⚠️ **版本号有两个地方**，发版都要改（2026-12-23 就漏过一次，属性里还显示 3.10.0）：
> `AssemblyInfo.cs` 的 `AssemblyVersion / AssemblyFileVersion / AssemblyInformationalVersion`
> = 右键「属性 → 详细信息」的版本；`日志抓取.cs` 里的 `internal const string Version`
> = 窗口标题和 `status.json` 的 `version`。改完跑 `build.bat`，再用
> `powershell "Get-Item .\日志抓取.exe | Select -Expand VersionInfo"` 核对。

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

## CAN 日志（输出 ZCANPRO 同款 asc / Excel）

> **抓**走 `capture_can_log.py`（下面这一节）。**发帧**（往总线上发 CAN 数据）只有 GUI 版
> `日志抓取.exe` 能干：接口选 CAN → 页签底部发送栏输入 `ID#数据`（如 `0x41#0000003400000034`、
> `0x41#R8` 远程帧、`18FF50E5#1122`），回车即发；发的帧同时写进同一个 asc/csv（方向 `Tx`）。
> 脚本 `capture_can_log.py` 只收不发。

用 **`scripts\capture_can_log.py`** 抓，和串口那套是两件独立的事：

- 抓取引擎 = **外置的 ZLCAN 文件夹**（`zlgcan_init.py` + `zlgcan_x64/` + `zlgcan_x86/` + `kerneldlls/`），
  **和 exe 放一起**：`<工具目录>\zlgcan\`
- 脚本里只有一层薄适配（`scripts\zlcan_adapter.py`）：找文件夹 → import 它的 `zlgcan_init` → 包成 `CanBus`。
  **不抄 ctypes、不认任何 ZCAN 结构体**，ZLG 官方升级只换文件夹，不用改脚本
- **没有这个文件夹 → 只是不能抓 CAN**，`capture_serial_log.py` 一行都不依赖它，串口/RTT/RTK 照常

```bat
rem 先看插的是什么卡（USB 直插卡；网络卡加 --all-devices）
python scripts\capture_can_log.py --list-devices

rem 抓 30 秒：USBCAN2 通道 0，500k，输出 asc（默认）
python scripts\capture_can_log.py --device USBCAN2 --chn 0 --baud 500000 --sec 30

rem 还要 Excel：asc + csv 一起出（csv 就是 ZCANPRO 的 Excel，GBK，双击不乱码）
python scripts\capture_can_log.py --format asc,csv --sec 30

rem 只记两个 ID；双通道；后台常驻
python scripts\capture_can_log.py --id 6FE,6FF --chn 0,1 --format asc --launch
python scripts\capture_can_log.py --status
python scripts\capture_can_log.py --stop

rem 没插卡时先自检格式（造数据，看 asc/csv 长什么样）
python scripts\capture_can_log.py --sim --format asc,csv --sec 3

rem ZLCAN 文件夹在 D 盘/别处？一键复制到工具目录（跟 exe 放一起）
python scripts\capture_can_log.py --sync-zlcan
python scripts\capture_can_log.py --check          :: 只看文件夹在不在
```

### 输出格式和 ZCANPRO 逐字一致

ASC（ZCANPRO「保存 → ASC」）：

```
date Tue Feb 11 01:55:15 PM 2025
base hex timestamps absolute
// version 7.0.0
0.000000 1 41 Rx d 8 00 00 00 34 00 00 00 34 
0.000800 1 40 Rx d 8 00 00 00 00 00 00 00 00 
0.011000 1 90 Rx d 8 1e 14 3f 40 29 01 00 db 
0.020000 1 1cef1716x Rx d 5 01 02 03 04 05 
```

Excel / CSV（ZCANPRO「导出 → Excel」，**GBK**）：

```
序号,时间标识,源通道,帧ID,帧类型,帧格式,CAN类型,方向,长度,数据
0,2026/02/05 14:39:43.722.,CAN1,0x0041,数据帧,标准帧,CAN,Rx,8,00 00 00 34 00 00 00 34 
0,2025/11/28 14:12:14.455.,CAN1,0x00001000,数据帧,扩展帧,CAN,Rx,8,63 6F 6E 74 72 6F 6C 20 
```

这些“怪癖”都是 ZCANPRO 的原样，**别顺手美化**：时间戳毫秒后面还带个点（`.722.`）、
ASC 每行尾留一个空格、ASC 的 ID 小写去前导 0 + 扩展帧加 `x`、Excel 的扩展帧 ID 是 8 位 `0x00001000`。

- `--format asc`（默认）/ `csv`（= excel）/ `xlsx`（要 openpyxl）/ `both`=asc+csv，可逗号组合
- csv 想给别的工具读：`--encoding utf-8-sig`
- 文件按通道分：`CAN1_<YYYYmmdd_HHMMSS>.asc`，超 `--max-mb` 自动切 `_2/_3`，序号连续
- 经典 ASC 装不下 CANFD 长帧（>8 字节）：这类帧只进 csv/xlsx，`summary.md` 会写跳过了几帧

### CAN 参数

| 参数 | 说明 | 默认 |
|---|---|---|
| `--device` | 卡型号，见 `--list-devices`（也可写数字类型号） | `USBCAN2` |
| `--dev-index` | 插多块卡时的索引 | `0` |
| `--chn` | 通道号，可多路 `0,1` | `0` |
| `--baud` | 波特率 | `500000` |
| `--canfd` / `--dbaud` | CANFD 模式 / 数据域波特率 | 关 / `2000000` |
| `--format` | `asc` / `csv`(=`excel`) / `xlsx` / `both` | `asc` |
| `--encoding` | csv 编码 | `gbk` |
| `--id` | 只记这些 ID（十六进制，`6FE,6FF`） | 全记 |
| `--alias` | 文件别名 | `CAN<通道+1>` |
| `--sec` | 抓多久；常驻模式忽略 | `30` |
| `--out` | 输出目录 | `<workspace>\can_logs\<时间戳>` |
| `--zlcan-dir` | ZLCAN 文件夹路径 | 自动找（工具目录优先） |
| `--max-mb` | 单文件切分阈值，0=不切 | `200` |
| `--wait-ms` | `ZCAN_Receive` 等待毫秒 | `1` |
| `--launch` / `--status` / `--stop` | 常驻抓取（`QPAW_CANCapture` 计划任务 + GBK bat） | — |
| `--sim` | 无硬件自检格式 | — |
| `--check` / `--sync-zlcan` / `--list-devices` / `--all-devices` | 体检 / 复制文件夹 / 列卡（含网络卡） | — |

退出码：`0` 成功 · `2` ZLCAN 文件夹缺失或设备打不开 · `3` 一帧没收到 · `4` 参数错误。

### CAN 踩过的坑（实测）

1. **经典 CAN 通道上绝对不能调 `ZCAN_ReceiveFD`** —— 虚拟卡上实测直接 `0xC0000409`
   （STATUS_STACK_BUFFER_OVERRUN）崩进程。只有 `--canfd` 起的通道才去取 FD 缓冲，
   这行逻辑在 `zlcan_adapter.read()` 里，别改回去。
2. **`--wait-ms 0` 有取不到帧的先例**（recvnum 说 20、`Receive` 返回 0）。默认 1ms。
3. **一帧都没收到**按这个顺序查：① CAN_H/L 接线和 120Ω 终端电阻 ② 波特率和总线不一致
   （551/562 现场多为 500000，试 250000/1000000）③ 通道号选错（双通道卡另一路才是你那根线）
   ④ **被 ZCANPRO 占着**（同一块卡不能两开）⑤ 型号选错 → 先 `--list-devices`。
4. **ZLCAN 文件夹要放 C 盘、跟 exe 一起**：和 exe 同理，D 盘/桌面的会被安全软件删；
   `--sync-zlcan` 会把它复制到 `<工具目录>\zlgcan`。
5. **位数必须和 Python 一致**：64 位 Python 用 `zlgcan_x64\zlgcan.dll`，混用报
   `OSError [WinError 193]`。`--check` 会直接说当前用的是哪位。
6. **`kerneldlls` 必须和 dll 同级**，缺了 `OpenDevice` 一律返回 0（看着像“没插卡”）。
7. **网络型设备（CANET/CANDTU_NET/CANFDNET）不要乱探**：默认 `--list-devices` 只探
   USB/PCI 直插卡，网络卡要 `--all-devices`，且必须先配 `--work-mode` / `--local-port`，
   起来后工具会自动等 3 秒。
8. **虚拟卡（VIRTUAL）永远能“打开”但不出帧**，别拿它判断卡好不好使。

> **验证状态（2026-11-13）**：输出格式已和真实 ZCANPRO 导出件逐字比对过
> （`D:\work\551\CAN LOG\*.csv`、`路测脚本\2.11\can_log_20250211.asc`），
> `--sim` 自检、`--launch/--status/--stop` 全链路、`--id` 过滤、切文件都跑通了；
> 本机当时**没插真卡**（只是残留的设备记录），所以“真卡收帧”这一步等第一次上卡时确认：
> `--list-devices` → `--device <实际型号> --baud 500000 --sec 10` → 看 `summary.md` 帧数和 asc 内容。

## RTK 差分（v3.9 新增，挂在串口目标上，不算一种接口）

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

**模式 A：常驻抓取（默认用这个）** —— 工具在后台一直跑着抓，命令返回后进程还活着。

```bat
python "<此 SKILL.md 所在目录>\scripts\capture_serial_log.py" --ports COM247,COM98 --launch
python "<此 SKILL.md 所在目录>\scripts\capture_serial_log.py" --ports COM247,COM98 --rtt STM32G0B0CE --launch
python "<此 SKILL.md 所在目录>\scripts\capture_serial_log.py" --status
python "<此 SKILL.md 所在目录>\scripts\capture_serial_log.py" --stop
```

用户说"你运行""跑起来抓""开始抓日志""抓一下"时，用 `--launch`。说完就把状态表回给他，并给出日志目录。

**模式 B：定时抓取（定长）** —— 抓 N 秒后自己停，产出 `summary.md`/`summary.json`。

```bat
python "<此 SKILL.md 所在目录>\scripts\capture_serial_log.py" --ports COM247,COM98 --sec 40
```

> ⚠️ `--sec` **不要超过 45**。命令执行器单次上限约 60 秒，超了父进程被掐、exe 被连带杀掉（会抓到一半数据但没有 `result.json`）。要抓更久 → 用模式 A，或者拆多次 `--sec 40`。

退出码：`0` 成功 · `2` 工具不可用 / 启动失败 · `3` 全 0 字节或没有实例 · `4` 参数错误。

## 参数（exe 侧：串口 / RTT / RTK）

> CAN 的一整套参数在上一节「CAN 参数」里，不在这里。

### 共通

| 参数 | 说明 | 默认 |
|---|---|---|
| `--launch` | 常驻启动（后台一直抓，命令结束不退出） | — |
| `--status` | 查看常驻实例状态 | — |
| `--stop` | 停止常驻实例 | — |
| `--sec` | 定时抓多久（秒），**≤45** | `60` |
| `--out` | 定时模式的输出目录 | `<workspace>\serial_logs\<时间戳>` |
| `--live-dir` | 常驻模式的日志目录 | `<workspace>\serial_logs\live` |
| `--instance` | 常驻实例名 | `live` |
| `--tool-dir` | 工具目录（非 C 盘会被强制重定向） | `<workspace>\串口日志抓取` |
| `--no-download` / `--ensure-tool-only` | 本地没工具就报错 / 只准备工具 | 关 |
| `--targets` | 精确指定每一路（**段数按接口不同**，见下） | — |

### 串口(COM)

| 参数 | 说明 | 默认 |
|---|---|---|
| `--ports` | 逗号分隔的串口，如 `COM247,COM98` | — |
| `--targets` 串口段 | `别名\|COM号\|波特率\|模式`（4 段） | — |
| `--baud` | 波特率 | `115200` |
| `--mode` | `text` / `hex` | `text` |
| `--hex-file` | HEX 后缀：`log`（16 进制转录）/ `bin`（裸二进制）/ `hex` | `log` |
| `--list-ports` | 列出本机串口 | — |

### J-Link RTT

| 参数 | 说明 | 默认 |
|---|---|---|
| `--rtt` | 加一路 RTT，值为芯片名（如 `STM32G0B0CE`，必须和 J-Link 支持列表一字不差） | — |
| `--targets` RTT 段 | `别名\|RTT@芯片\|速率kHz\|模式\|地址范围\|通道`（6 段） | — |
| `--rtt-speed` | J-Link 速率 kHz | `4000` |
| `--rtt-ch` | RTT 上行缓冲区通道号 | `0` |
| `--rtt-range` | 控制块搜索范围，如 `"0x20000000 0x400"` | 自动搜 |
| `--jlink` | `JLinkARM.dll` 路径 | 自动找 |
| `--sn` | 仿真器序列号（多台时） | 第一台 |
| `--list-jlink` | 看 DLL 版本 / 插了几台 / 支持芯片名 | — |

### RTK 差分（串口附加）

| 参数 | 说明 | 默认 |
|---|---|---|
| `--rtk-host` `--rtk-port` `--rtk-mount` | caster 地址 / 端口 / 挂载点 | — |
| `--rtk-user` `--rtk-pass` | 账号 / 密码（给了就不再自动取） | — |
| `--rtk-target` | 挂到哪个目标：别名 / COM 号 / `all` | `all` |
| `--rtk-auto` | 账号从飞书多维表格自动取（第一个可用），并刷新 `rtk_accounts.tsv` | 关 |
| `--rtk-interval` | 多久发一次 GGA（秒） | `10` |

## 常驻模式是怎么实现的（别改回去）

命令执行器把子进程放进 **kill-on-close 的 job**，命令一结束 exe 就被连带杀掉。所以 `--launch` 走的是：

1. 生成 **GBK 编码**的 `launch_live.bat`（放在工具目录）—— cmd 按 GBK 解析 bat，**用 UTF-8 写的中文路径会变乱码，exe 静默启动失败**，现象是 schtasks 返回成功但进程根本不存在；
2. `schtasks /create + /run` 由计划任务启动 exe —— 它不属于我们的 job，能跨命令存活；
3. 轮询 `status.json` 等到 `state=running` 再返回。

停止走 `taskkill /PID <status.json 里的 pid>`，只杀这一路，不动用户手动开的窗口。实例名不同（`--instance`）就能并存多份。

## 结果怎么读

- 日志：`<别名>_<YYYYmmdd_HHMMSS>.log`，text 模式每行前带毫秒时间戳，**原始字节原样保留**（GBK 中文不会坏）。RTT 目标默认别名 `rtt`，文件就是 `rtt_*.log`。
- `status.json` 每秒刷新：`state`、`elapsed_sec`、`totals.{lines,bytes,connected,targets,reconnects}`、每个 target 的 `current_file` / `current_size` / `last_error`。
- target 里 `iface` 区分**接口**：`serial` / `rtt`（CAN 走 `capture_can_log.py`，不在这份 status.json 里）。RTT 还有 `chip`（芯片）、`speed_khz`（J-Link 速率）、`rtt_ch`（通道）、`rtt_addr`（找到的控制块地址，`0x...`；空=自动搜）。
- `summary.md` 的表里「接口」列会标 RTT 还是串口，RTT 的端口列显示 `RTT <芯片> chN`。
- **常驻模式刚启动的那几十秒 `current_size` / 文件大小可能还是 0** —— 工具是带缓冲写的，缓冲攒够了才落盘。别据此说"没抓到"，看 `status.json` 的 `bytes` 才准。
- 某一路 `bytes=0` 时脚本会单独列出并给排查顺序，**不要说"工具坏了"**：串口先换波特率复测；RTT 先看芯片名和 SEGGER_RTT 有没有被调用。

## 踩过的坑（实测）

1. **exe 不能乱放**：`%TEMP%`、D 盘、桌面会被执行瞬间删除。能稳定跑的位置：`<workspace>\串口日志抓取\`、`C:\QuecAgentTools\串口日志抓取\`（都在 C 盘）。
2. **exe 被删了重跑同一条命令**：本地找不到会自动从飞书重新拉。
3. **只认本工具**（v3.9 起叫 `日志抓取.exe`，v3.8 及以前叫 `串口日志抓取.exe`），支持 `/run /targets /sec /headless /rtt /chip /speed /rttch /rttrange /jlink /sn /rtkhost…` 这套命令行。工作区里旧的 `抓取日志_tool\dist\抓取日志.exe` 是另一个 GUI 版，**不认这些参数**（实测静默退出无输出），已从候选里剔除，别捡回来。
4. **串口被占用**（QCOM / SSCOM / WindTerm / 上位机）：工具一直重试，`last_error` 写「访问被拒绝」，`bytes=0`。先关掉占用工具。
5. **COM247 长期 0 字节**：2026-11-10 实测 57600 / 115200 / 230400 / 460800 / 921600 / 1500000 / 3000000 **全部无输出**、口能正常打开 → 设备侧这个口当前没有日志流，不是波特率也不是工具问题。如实告诉用户，别反复换波特率耗时间。
6. **RTT 打不开 ≠ 工具坏了**：`J-Link 打不开` 多是被 `rtt_t2` / JLinkRTTViewer / Keil / JFlash 占着（DLL 一个进程只能连一个仿真器）；`emulators=0` 是仿真器没插或驱动没装。`--list-jlink` 一次就能看出来。
7. **RTT 芯片名写错**会直接失败：必须和 J-Link 支持列表（`--list-jlink` 的 `chips_hint`）一字不差，大小写也别改。
8. **用 `subprocess` 直接拉 exe**，不要 `start /wait`（`/headless` 下中文路径会报「拒绝访问」）。

## 工具从哪来

**本地优先**，按顺序找第一个能用（>10KB 且在 C 盘）的：

1. `<tool-dir>\日志抓取.exe`（没有就退回 `串口日志抓取.exe`；默认 `<workspace>\串口日志抓取\`）
2. `C:\QuecAgentTools\串口日志抓取\日志抓取.exe`（同上，兼容老名）
3. `<workspace>\串口日志抓取UI\日志抓取.exe`（同上，兼容老名）

**本地没有就去飞书云盘拉**（免扫码，应用身份 `tenant_access_token`）：

- 云盘文件夹：`Dh9WfeMqqlw99adyXMJclf9Mngg`（「测试环境搭建 → 日志抓取」，导航卡片同一个目录：
  `日志抓取.exe` / `串口日志抓取.exe`（同名同版本，老脚本兼容）/ `README.md` / 全部源码 / `zlgcan.zip`）
  - 老目录 `GQzGfjpbQl7gCodXdjJcdgten6d` 里机器人**没有删除权**，同名旧 exe 清不掉，已不再从它拉
    （只有 `串口日志抓取.ini` 还留在那边当内置兜底 token——那是机器本地配置，不入库）
- 团队只读机器人凭据内置在脚本里（`cli_a9bc97317fb89cc8`，可公开）；
  token 缓存在 `~/.feishu_tat_cache.json`（2h，提前 5 分钟续期）
- 下载走 `preview_download?preview_type=16`（`/medias/xxx/download` 对 bot 会 403）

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
