---
name: qdm559-project
description: QDM559（九号整车中控板，STM32G0B0 + RT-Thread + EC25-AUX 4G 模组）项目测试知识中枢。用在：QDM559 怎么抓 RTT 日志（日志抓取 v3.10 / 芯片 STM32G0B0CE / 4000kHz / J-Link 8.36）、RTT 抓不到 / 0 字节怎么办、从 RTT 启动日志查版本（ECU version 0x0242、fw version 242、APP 名 V22、SN 48DGZ2602J0022、MODEM VERSION EC25AUX）、用 JFlash 烧 SteelDustApp.hex（QDM559.jflash、SWD 4000、0x08000000/0x08040000）、版本包里 hex/bin/_ota.bin 怎么选、日志上报压测脚本 QDM559日志上报压力_V09.py（平台 logType 7、30min 轮询、JLink reset、QDM551 模板残留坑）、连九号内网（10.99.80.207 跳板 + SOCKS5 1080）。触发词：QDM559、RTT、J-Link、JLink、STM32G0B0CE、SteelDustApp、QDM559.jflash、ECU version、fw version 242、日志上报、48DGZ、EC25-AUX、EU/AUX 换模组。
---

# QDM559 项目测试知识

九号整车中控板：MCU `ST STM32G0B0CE`（Cortex-M0+，RT-Thread 5.2.0），4G 模组 `EC25AUXGAR08A15M1G`（EC25-AUX），业务跑 MQTT / GNSS / BLE / BMS / VCU / TFT / CHG / DIS。**调试面只有 SWD + J-Link RTT**，本机实测没有 MCU UART 枚举（唯一串口是 J-Link 自带的 CDC `COM140`）。

本文都是在 2026-11-26 本机（`F:\QDM559`）实测出来的，每条尽量标了证据；没实测的放 §8「待验证」，别当结论用。

## 1. 抓 RTT 日志（本项目最常用的动作）

工具：**日志抓取 v3.10** `C:\QuecAgentTools\串口日志抓取\日志抓取.exe`
脚本：`C:\QuecAgentTools\日志抓取\scripts\capture_serial_log.py`
Python：`C:\Users\q\AppData\Local\Programs\Python\Python312\python.exe`（装了 requests；PATH 里第一个 python 是 LarkShell 沙箱运行时，别用）

```powershell
# 常驻抓（不给 --sec 就是一直抓；禁止 --sec 10 那种短抓试探）
& "C:\Users\q\AppData\Local\Programs\Python\Python312\python.exe" `
  "C:\QuecAgentTools\日志抓取\scripts\capture_serial_log.py" `
  --tool-dir "C:\QuecAgentTools\串口日志抓取" `
  --rtt STM32G0B0CE --rtt-speed 4000 --rtt-ch 0 `
  --instance qdm559 --live-dir "F:\QDM559\RTT日志" --launch

# 查状态 / 停
... capture_serial_log.py --status --instance qdm559 --live-dir "F:\QDM559\RTT日志"
... capture_serial_log.py --stop   --instance qdm559
```

参数为什么是这几个（都有出处）：

| 参数 | 值 | 依据 |
|---|---|---|
| `--rtt` 芯片名 | `STM32G0B0CE` | `QDM559.jflash` 里 `ChipName = "ST STM32G0B0CE"`；工具 `chips_hint` 也是这个名字，一字不差 |
| `--rtt-speed` | 4000 kHz | jflash `Speed0/Speed1 = 4000` |
| `--rtt-ch` | 0 | 固件用 `SEGGER_RTT_printf(0, ...)`，通道 0 就够 |
| 日志目录 | `F:\QDM559\RTT日志` | 跟项目资料放一起；文件名 `rtt_<YYYYmmdd_HHMMSS>.log`，每行带 ms 时间戳 |

**实测基线（2026-11-26 17:50 起）**：连上即 `connected=1/1`、`reconnects=0`；首个 14 秒 373 行 / 17 KB；283 秒时 4739 行 / 221 KB（约 17 行/秒，启动那几秒会飙到 300+ 行/秒）。日志里同时有 AT 收发（`[D/AT] sendline: AT+QMTCFG=...`）、`5AA5` 帧、MQTT / GPS / BMS 业务行。

### 抓不到 / 0 字节怎么判

- **RTT 的 0 字节不是"线不好"**：先看芯片名对不对、目标程序有没有真的调 `SEGGER_RTT_Write/printf`、控制块能不能自动搜到（搜不到就手填 `--rtt-range "0x20000000 0x400"`）。
- **J-Link 打不开**：被 `rtt_t2` / `JLinkRTTViewer` / Keil / JFlash 占着（DLL 一个进程只能连一台仿真器）。本机常驻的 `JLinkGUIServer` 是托盘的 GUI 服务，不算占用，实测抓取正常。
- **`emulators=0`**：仿真器没插 / 驱动没装。本机正常态是 `emulators=1, sn=59768875`。

### 两个必须知道的行为

1. **抓取启动会 reset + go**：实测日志第一条就是 RT-Thread banner（`reset source: 0x14000000`），说明工具默认复位目标。要保现场状态、只想看"现在的打印"，直接用 exe 加 `/noreset`（capture 脚本没暴露这个参数）。
2. **exe 只能放 C 盘**：`C:\QuecAgentTools\串口日志抓取\`；放 D 盘 / 桌面 / `%TEMP%` 会被安全软件执行瞬间删掉。

## 2. 查版本：只看 RTT 启动头

不用发任何指令，抓 3~5 秒 RTT，读日志开头就是全套版本信息（实测 2026-11-26）：

```text
RT-Thread 5.2.0 build Sep 11 2026 16:19:07
reset source: 0x14000000
ECU version: 0x0242
QDM559_STM32G0B0_APP_01.001.01.001_V22
FLASH ACR: 0x00040602, OPTR: 0xDEFFE1AA
w25qxx id: 0xC816               # 外部 SPI Flash
fw version: 242, lat: 0.000000, lon: 0.000000, ret: 50
ecu config bt flag: 1, dump mode: 1, at print: 0, uart print: 0, gps print: 0
sn: 48DGZ2602J0022
MODEM VERSION: EC25AUXGAR08A15M1G
```

字段口径：

| 字段 | 怎么用 |
|---|---|
| `QDM559_STM32G0B0_APP_01.001.01.001_Vxx` | APP 版本号，和升级包目录名一一对应（V22 / BETA260914） |
| `ECU version: 0x0242` / `fw version: 242` | 同一个版本的两个写法：**0x0242 = 十进制 242**。平台/脚本里填 `0242` 用十六进制口径 |
| `MODEM VERSION: EC25AUXGAR08A15M1G` | 模组固件版本，换模组（EU ↔ AUX）时一眼分辨 |
| `sn: 48DGZ2602J0022` | 整机 SN；同一条还会打原始字节 `sn[0-9]` / `sn[10-13]`（hex，转 ASCII 就是这串） |
| `ecu config ... dump mode: 1` | DUMP 模式已开；`at print / uart print / gps print` 都是 0，说明当前没开这些额外打印 |
| `w25qxx id: 0xC816` | 外部 Flash 识别正常（读不到会是 0x00/0xFF） |

## 3. 烧录：JFlash + JLink_V836

- 工程：`F:\QDM559\JLink_V836\Samples\JFlash\ProjectFiles\QDM559.jflash`
- 芯片：`ST STM32G0B0CE`；接口 SWD；速率 4000 kHz
- RAM：`0x20000000`，大小 `0x20000`（128 KB）
- Flash：bank1 `0x08000000`、bank2 `0x08040000`（option bytes 区 `0x1FFF7800` 在工程里是 Disabled）
- `CurrentFile` 指向 `F:\QDM559\version\SteelDustApp.hex`（换包时改这一行或 GUI 里重新选文件）
- Production 段：`AutoPerformsErase/Program/Verify = 1`，`AutoPerformsStartApp = 0` → **烧完不会自动跑，要手动复位/重上电**

烧完必须校验（不然很容易"烧成功但跑的是旧包"）：抓 RTT 看 banner 里 `QDM559_..._Vxx` + `ECU version` + `fw version` 是否变成目标版本。

### 版本包怎么选（`F:\QDM559\version\`）

| 文件 | 用途 |
|---|---|
| `SteelDustApp.hex`（约 732 KB） | JFlash 整片烧录用（含地址信息） |
| `SteelDustApp.bin`（约 260 KB） | 裸镜像，烧录工具/脚本按地址烧 |
| `SteelDustApp_ota.bin`（与 bin 同尺寸） | **平台 OTA 用**，别拿去 JFlash 烧 |

已有包：`QDM559_STM32G0B0_APP_01.001.01.001_V22`、`..._BETA260914`（两者结构一致，V22 是当前板上的、BETA260914 待验证）；另有旧的 `BETA260713`、`V17` 等目录。

## 4. 日志上报压测（QDM559日志上报压力_V09）

- 位置：`F:\QDM559\脚本\日志上报\QDM559日志上报压力_V09.py`（766 KB，单文件）、`device.yaml`、`statistic_log_*.xlsx`、`fail_log_*.txt`、`script_log_*.txt`
- 平台流程（实测日志顺序）：初始化 → `初始化jlink_reset` → `初始化平台` → 取当前各部件版本（`{'DIS':..., 'ECU':..., 'TFT':..., 'MCU':..., 'BMS':...}`）→ `execute_dis_log_flow`：下发 DIS 日志任务（`sn=48DGZ2602J0022`、`logType=7`、1 小时窗口）→ 拿 `taskId` → `log_task_poll_status` 轮询 `taskStatus`（超时 1800 s、间隔约 10 s）
- 失败长什么样（2026-07-17 样本）：`taskStatus` 一直是 0、`remark: 车辆离线`、`zipCount: 0` → 30 分钟超时；期间 Ctrl+C 会被记成「脚本ERR」，**不计入 PASS/FAIL**

**最大的坑：这份脚本是 QDM551 模板复用的，源码里还留着 QDM551 的默认值**（grep 实测）：

| 源码里的残留 | 出现位置 | 跑 QDM559 要改成 |
|---|---|---|
| `device_name="FM33FK54x"`（jlink 复位默认设备） | `Jlink_Reset` 类 | `STM32G0B0CE` |
| `D:\work\551\JLink\JLink\JLink.exe` + `D:\work\551\JLink\JLink\reset.jlink` | QDM551 初始化块 | `F:\QDM559\JLink_V836\JLink.exe` + 自己的 `reset.jlink` |
| 上位机 `NinebotPluginPlatform.exe` + `COM37`、继电器 `COM43`、串口 `COM97` | QDM551 初始化块 | 按本机实际口填；QDM559 本机目前只有 JLink CDC `COM140` |
| `RTT` 类默认 `device_name="CC2340R53"`、`RTT_adress=0x20005000` | RTT 数据类 | `STM32G0B0CE`；地址留空交给 J-Link 自动搜 |

`device.yaml` 同样是残留：`_pressure_name: QDM551平台IOT升级压力_V03`、`fota_scope: T-BOX/BMS/VCU/TFT/MCU`、`ECU 0230/0231`、`device_imei 868105049574252`、`is_can: False` —— **不要当成 QDM559 的当前配置**，跑之前逐项核对。

## 5. 连九号内网（平台判定的前提）

| 项 | QDM559 | 备注 |
|---|---|---|
| 跳板机 | **`10.99.80.207`** | 和 QDM562 的 `10.99.80.246` **不是同一台**，抄错就白等 |
| 账号 | `ninebot\jhdk` / `ninebot-9` | 与 QDM562 相同 |
| 本地代理 | SOCKS5 `127.0.0.1:1080` | 起 bat 后用 `netstat -ano | findstr 127.0.0.1:1080` 验 LISTENING |
| 正式 bat | `F:\QDM559\连接九号内网.bat` | 1524 B，GBK+CRLF，`SSH_ASKPASS` 自动喂密码、断线 5 秒重连 |
| 旧 bat | `F:\QDM559\脚本\日志上报\连接九号内网.bat` | 145 B，写的是 `10.99.82.46`（旧 G3 地址），**别用** |

2026-11-26 本机实测 `10.99.80.207:22` **TCP 不通**（`Test-NetConnection` 返回 False）→ 先接公司内网/VPN，再起 bat；起来后浏览器侧用 SwitchyOmega 填 SOCKS5 `127.0.0.1:1080`。

## 6. 场景对照：什么时候用哪个通道

| 要看什么 | 走哪 |
|---|---|
| 业务打印、AT 收发、5AA5 帧、MQTT/GPS/BMS 状态、启动版本 | **J-Link RTT**（本机唯一可用通道） |
| 烧录 / 读 Flash / 复位 | JFlash 或 `JLink.exe -device STM32G0B0CE -if SWD -speed 4000` |
| 平台下发日志任务 / 看车辆在线 | 九号隧道 + 平台接口（见 §5） |

## 7. 踩坑（都实测过）

1. **云盘里可能拿到旧工具**：`串口日志抓取` 老目录里是 v2.0（exe 恰好 **64 000 B**、README 首行没有 RTT、`/dllinfo` 没输出）。导航卡片指向的 **v3.10** 目录才是新版（exe **190 976 B**）。判断新版：`/dllinfo` 能打出 `version: 3.10` + `dll_version: 8.36` + `emulators`。
2. 脚本自动拉取报 `下载后仍找不到 日志抓取.exe` = 拿到的还是老文件名/旧包。直接用 lark-cli 从 v3.10 目录拉 `日志抓取.exe`（file_token `O002bMcEoopjSJxhxfncAyIontc`）到 `C:\QuecAgentTools\串口日志抓取\`。
3. **lark-cli `drive +download --output` 只允许 cwd / `~/.doubao` / `~/Doubao` / Temp 等目录**，直接写 `C:\QuecAgentTools\...` 会报 `unsafe output path` → 先下到 cwd 再 `Copy-Item`。
4. `/dllinfo`（别名 `/jlinkinfo`）要显式带 `/jlink:<目录>` 才稳；自动搜索时本机走的是 PATH 里的 `F:\QDM559\JLink_V836\JLinkARM.dll`（8.36），而 `C:\Program Files\SEGGER\JLink_V922` 是另一套，混用会得到不同 DLL 版本。
5. RTT 抓取会 **reset+go**，日志从 banner 开始；这不是"设备重启了"，是工具主动复位。
6. 别用 `--sec` 短抓"验证口通不通"，RTT/串口都一样：短抓结束就断开，正好漏掉复位后最关键的开头。

## 8. 待验证（接手先做这三件）

1. **5A A5 帧在 QDM559 上到底怎么用**：`5A A5 01 3E 09 01 02 02 B2 FF` 被标为「QDM559 发给 RTT debug 的用法」（见 `qdm562-project` §1.1），但本机只有 J-Link CDC、没有接到 MCU 的物理串口，**主动发帧拿应答这一路没实测**。RTT 里现在只看到 MCU 侧接收的 `5AA5 len: .., src: 07/01, dst: 09, cmd: ..`，回什么、走哪个口待补。
2. **EU/AUX 换模组**（EC25-EU ↔ EC25-AUX）：RTT 里 `MODEM VERSION` 能直接看型号，但 ATI / CSQ / 驻网 / 平台上线这一套判定项还没写成 checklist。
3. **V09 压测脚本的 QDM551 残留参数**（§4 表格）还没替换成 QDM559 实测值，直接跑会失败在 J-Link 复位或串口打开。

## 9. 资料路径

- `F:\QDM559\RTT日志\` —— RTT 实测日志（`rtt_20261126_175019.log` 为基线）
- `F:\QDM559\version\` —— V22 / BETA260914 升级包 + `SteelDustApp.hex`
- `F:\QDM559\JLink_V836\` —— J-Link 8.36，含 `JFlash.exe`、`Samples\JFlash\ProjectFiles\QDM559.jflash`
- `F:\QDM559\脚本\日志上报\` —— 日志上报压测 V09
- `F:\QDM559\001_Vxx\` —— 各版本测试用例模板（QDM522/QDM562 模板复用）

详细操作见：

- [`references/RTT抓日志.md`](references/RTT抓日志.md) —— 工具安装/参数/状态字段/启动日志逐字段含义/0 字节排查
- [`references/烧录与升级包.md`](references/烧录与升级包.md) —— jflash 工程细节、三种包的区别、烧录与校验步骤
- [`references/日志上报压测与九号平台.md`](references/日志上报压测与九号平台.md) —— V09 脚本流程、平台字段、QDM551 残留清单、隧道验证
