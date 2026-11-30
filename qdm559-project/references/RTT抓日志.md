# QDM559 抓 RTT 日志（实操 + 逐字段说明）

## 0. 本机现状（2026-11-26）

| 项 | 值 |
|---|---|
| 板子 | QDM559 中控，MCU `ST STM32G0B0CE`，RT-Thread 5.2.0 |
| 调试接口 | SWD + J-Link（板子没有枚举 UART，唯一串口是 J-Link 自带的 CDC `COM140`） |
| J-Link | 仿真器 1 台，SN `59768875`；DLL `F:\QDM559\JLink_V836\JLinkARM.dll`（8.36），由 PATH 命中 |
| 抓取工具 | `C:\QuecAgentTools\串口日志抓取\日志抓取.exe`（v3.10，190 976 B） |
| 抓取脚本 | `C:\QuecAgentTools\日志抓取\scripts\capture_serial_log.py` |
| Python | `C:\Users\q\AppData\Local\Programs\Python\Python312\python.exe`（有 requests） |

## 1. 工具从哪来（本地没有时）

- 导航「测试环境搭建 → 日志抓取」的卡片指向 `https://github.com/venus-li-sssss/test/tree/main/日志抓取`（串口 / J-Link RTT / RTK / CAN）。
- 新版 exe 在飞书云盘目录 `Dh9WfeMqqlw99adyXMJclf9Mngg`（「资源·日志抓取 v3.10」），文件名 `日志抓取.exe`（file_token `O002bMcEoopjSJxhxfncAyIontc`）。
- 老目录里可能是 **v2.0**（exe 64 000 B、没有 RTT），别用。判据：跑 `/dllinfo`，新版会回 `version: 3.10`。

```powershell
# lark-cli 只能写 cwd / ~/.doubao 等目录，先下到 cwd 再拷
lark-cli drive +download --file-token O002bMcEoopjSJxhxfncAyIontc --output ".\日志抓取.exe" --overwrite
Copy-Item ".\日志抓取.exe" "C:\QuecAgentTools\串口日志抓取\日志抓取.exe" -Force
```

## 2. 环境自检（抓之前先跑这一条）

```powershell
& "C:\QuecAgentTools\串口日志抓取\日志抓取.exe" /dllinfo /jlink:"C:\Program Files\SEGGER\JLink_V922" /quiet
```

正常输出（本机实测）：

```json
{"ok": true, "version": "3.10", "process_bit": 32,
 "dll": "F:\\QDM559\\JLink_V836\\JLinkARM.dll", "found_by": "PATH",
 "dll_version": "8.36", "emulators": 1, "sn": 59768875,
 "chips_hint": ["STM32G0B0CE", "STM32L412CB", "STM32F103C8", "nrf52840_xxAA", ...]}
```

`emulators=0` → 仿真器没插/驱动没装；`ok:false` 且提示打不开 → 多半被别的软件占用。

## 3. 常驻抓取

```powershell
$py="C:\Users\q\AppData\Local\Programs\Python\Python312\python.exe"
$s="C:\QuecAgentTools\日志抓取\scripts\capture_serial_log.py"

& $py $s --tool-dir "C:\QuecAgentTools\串口日志抓取" `
  --rtt STM32G0B0CE --rtt-speed 4000 --rtt-ch 0 `
  --instance qdm559 --live-dir "F:\QDM559\RTT日志" --launch

& $py $s --status --instance qdm559 --live-dir "F:\QDM559\RTT日志"
& $py $s --stop   --instance qdm559
```

为什么不用 `--sec`：`--sec` 是定长抓（≤45 s），跑完就断开，复位后的开头几分钟正好被漏掉；只有用户明确说「抓 N 秒」才用。

状态怎么读（`--status` 实测输出）：

```text
state=running  elapsed=283s  lines=4739  bytes=221028  connected=1/1  reconnects=0
  RTT     4000   text   lines=4739    bytes=221028    size=340296    F:\QDM559\RTT日志\rtt_20261126_175019.log
```

- `bytes` 是工具收到的原始字节数；`size` 是落盘文件大小（带缓冲写，启动头几十秒两者可能差一截，**别看 size 判活**）。
- `connected=1/1` + `reconnects=0` = 仿真器链路稳。
- 文件改名规则：`<别名>_<YYYYmmdd_HHMMSS>.log`，RTT 默认别名 `rtt`。

## 4. 启动日志逐字段（实测样本）

```text
 \ | /   - RT -     Thread Operating System
 5.2.0 build Sep 11 2026 16:19:07
Application startup
reset source: 0x14000000            # 这次复位的来源；抓取工具 reset+go 触发
ECU version: 0x0242                 # ECU 固件版本（十六进制）
QDM559_STM32G0B0_APP_01.001.01.001_V22   # APP 版本（等于升级包目录名）
FLASH ACR: 0x00040602, OPTR: 0xDEFFE1AA  # Flash 等待周期 / option bytes
w25qxx id: 0xC816                   # 外部 SPI Flash 识别正常
load variables
read sn ret: 14
venicle >>>>>>>> IS_25X16           # 车型配置
config param read len: 0
<-- MC20_INF_URL: 1 -->             # GNSS/模组配置项
sn[0-9]: 34 38 44 47 5A 32 36 30 32 4A   # 原始字节
sn[10-13]: 30 30 32 32
fw version: 242, lat: 0.000000, lon: 0.000000, ret: 50
ecu config bt flag: 1, dump mode: 1, at print: 0, uart print: 0, gps print: 0
sn: 48DGZ2602J0022                  # 上面字节转 ASCII 的结果
pk: kBwCVBq4   ds: i8wrd7klw025m719
load PARAMS_VOICE_RULES 128, magic: 0x5A5A5A5A
MODEM VERSION: EC25AUXGAR08A15M1G   # 4G 模组固件
```

业务行（后续稳定输出，约 17 行/秒）：

```text
task monitor: 0, mqtt: 0, gnss: 1, BLE: 0, uart: 1
mqtt upd: 0, CHG online: 0, TFT upd: 1, online: 1, send: 0
BMS2.0: 0, BOOL: 0704, URL: 1, poll: 0
5AA5 len: 158, src: 01, dst: 09, cmd: 04, index: 10, data: 34
report_battery_insert: 100 ffffd902
[UTC+8] 2000/01/01 08:00:16          # 时间未同步时是 2000 年，正常
gps status = 0
```

## 5. 常见问题

| 现象 | 真因 | 处理 |
|---|---|---|
| `J-Link 打不开` / 一直重试 | `rtt_t2`、`JLinkRTTViewer`、Keil、JFlash 占着同一台仿真器 | 关掉占用程序；`JLinkGUIServer` 托盘服务不算占用 |
| `设置芯片型号 'xxx' 失败` | 芯片名错（大小写也敏感） | 用 `STM32G0B0CE`（和 `QDM559.jflash` 一致） |
| `连接目标失败` | 目标没上电 / SWD 线序 / 芯片选错 | 查 VTref、SWDIO/SWCLK/GND |
| `RTT 启动失败` | 固件没调 `SEGGER_RTT_*`，或控制块搜不到 | 手填 `--rtt-range "0x20000000 0x400"` |
| 连通但 `bytes=0` | 目标这段时间没往 RTT 写 | 复位一次看 banner 有没有出来（正常固件一定有启动打印） |
| 抓出来是空文件 / 工具没进程 | exe 放非 C 盘被安全软件删 | 重新从云盘拉，放 `C:\QuecAgentTools\串口日志抓取\` |

## 6. 和 5A A5 帧的关系

RTT 里能直接看到 MCU 收到的帧：`5AA5 len: .., src: 07, dst: 09, cmd: e9, index: .., data: ..`。
主动发 `5A A5 01 3E 09 01 02 02 B2 FF` 求版本这一路，**本机没有接到 MCU 的物理串口，未实测**；口径见 `qdm562-project` §1.1（该帧归 QDM559，但具体承载口和应答格式待补）。
