---
name: qdm559-project
description: QDM559（九号整车中控板，STM32G0B0 + RT-Thread + EC25-AUX 4G 模组）项目测试知识中枢。用在：QDM559 怎么抓 RTT 日志（日志抓取 v3.10 / 芯片 STM32G0B0CE / 4000kHz / J-Link 8.36）、RTT 抓不到 / 0 字节怎么办、从 RTT 启动日志查版本（ECU version 0x0244、APP 名 002_V01、SN 48DGZ2602J0022、MODEM EC25AUX）、用 JFlash 或 JLink.exe 烧 SteelDustApp.hex（QDM559.jflash、SWD 4000、0x08000000，不擦整片）、版本包里 hex/bin/_ota.bin 怎么选、**九号平台固件上架（V0.2.4.4/V0.2.4.5.bin 命名 + 挂 K21101）+ ECU 0244↔0245 互升级挂测（QDM551平台IOT升级压力_V21 + device.yaml + 可见 CMD 窗口 + status.py 秒查状态）**、日志上报压测脚本 QDM559日志上报压力_V09.py、连九号内网（10.99.80.246 跳板 + paramiko SOCKS5 1080，OpenSSH 7.7 askpass 失效）。触发词：QDM559、RTT、J-Link、JLink、STM32G0B0CE、SteelDustApp、ECU version、fw version、0244、0245、OTA 上架、平台升级、ECU 互升级、挂测、压测、device.yaml、status.py、K21104、868244083368683、挂包、判活、CMD乱码、SOCKS、zlgcan、日志上报、48DGZ、EC25-AUX、EU/AUX 换模组。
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
| `ECU version: 0x0244` / `fw version: 243` | **两个独立字段，不是同一个数的两种写法**（2026-12-02 实测 `002_V01`：ECU 0x0244 而 fw 243；V22 上恰好 0x0242↔242 是巧合）。**认版本只认 `ECU version`** = 平台客户版本号；`fw version` 别拿来对齐文档口径 |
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

2026-12-02 新增（可生产指令这版）：

| 目录（网盘 `.../QDM559/STM32G0B0/app` 与 `app/TEMP`） | 包内 APP 串 | 客户版本号 | `SteelDustApp_ota.bin` |
|---|---|---|---|
| `QDM559_STM32G0B0_APP_01.001.01.002_V01` | `..._01.001.01.002_V01` | **0x0244** | 265,504 B |
| `QDM559_STM32G0B0_APP_01.001.01.002_BETA261124` | `..._01.001.01.002_BETA261124`（**不是** `001_BETA261124`，别照口头说法填） | **0x0245** | 265,536 B |

**平台 OTA 只传 `SteelDustApp_ota.bin`，且上传文件名必须写成 `V0.2.4.4.bin` / `V0.2.4.5.bin`**（平台按文件名解析版本号）；用 `SteelDustApp_ota.bin` / `QDM559_ECU_0244.bin` 这类名字一律 `4025 固件版本与文件版本(null)不一致`。上架细节见 §5.5。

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

**2026-12-02 实测口径（以这条为准）**：

| 项 | 值 | 备注 |
|---|---|---|
| 跳板机 | **`10.99.80.246:22`** | 和 QDM562 是同一台，实测可达；`10.99.80.207` **TCP 不通**（11-26、12-02 两次都是 False），别再试 |
| 账号 | `ninebot\jhdk` / `ninebot-9` | 与 QDM562 相同 |
| 本地代理 | SOCKS5 `127.0.0.1:1080` | `Test-NetConnection 127.0.0.1 -Port 1080` 验；Python 走 `socks5h://127.0.0.1:1080`（`socks5h` 才会在跳板侧解 DNS） |
| 群里的 `连接九号内网_V01.bat` | `ssh -N -D 127.0.0.1:1080 ninebot\jhdk@10.99.80.246` | 密码 `ninebot-9` |
| 本机 OpenSSH | **7.7p1** | **不支持 `SSH_ASKPASS_REQUIRE`** → bat 的免密自动喂密码失效（这就是"照文档起 bat 起不来"的根因） |

**可靠做法：用 paramiko 自写 SOCKS5 隧道**（`559_upgrade\socks_tunnel.py`，本地 1080 + CONNECT + 断线重连 + 15s keepalive）：

```powershell
Start-Process python.exe -ArgumentList "socks_tunnel.py","--listen","127.0.0.1:1080" `
  -WorkingDirectory <脚本目录> -WindowStyle Hidden
# 验通：curl 走代理能出 200
curl.exe --socks5-hostname 127.0.0.1:1080 -sS -o NUL -w "%{http_code}" https://iot-test.ninebot.com/
```

**隧道易失**：关窗口 / 进程被杀就没了，平台请求报 `ConnectionError`/超时先 `Test-NetConnection 127.0.0.1 -Port 1080`，不通就重起隧道再跑，别急着怀疑平台或账号。

## 5.5 平台 ECU 互升级挂测（2026-12-02 全链路实测）

九号 OTA 平台（`iot-test.ninebot.com`）上把两个包都上架，然后用 `QDM551平台IOT升级压力_V21.py` 跑 `0244 ↔ 0245` 自动交替压力。**实测闭环**：0244→0245、0245→0244 各多轮成功，平台 `get-upgrade-history` 显示 `upgrade_status=1`，RTT 侧 `ECU version` 每次跳变、`g_OTA_MD5` 与对应包 md5 一致。

> **2026-12-04 追加实绩（新车型 `K21104` / IMEI `868244083368683`）**
>
> - 车型：`K21104`（赛格威越野电摩 Xaber 300 **欧洲版-1**，carModel `SGW8000DGY-E`）；设备 SN `48DJZ2646J0011`、VIN `LTUY36WL7T1000112`、productKey `kBwCVBq4`、ECU PN `Z17GAVN26LBD0019`。
> - 0244 / 0245 的固件记录（id `40639` / `40640`，file_id `137351` / `137352`，`V0.2.4.4.bin` / `V0.2.4.5.bin`）原来**只挂了 `K21101`**，属漏挂；用 `replace --add-model "kBwCVBq4,K21104"` **追加**（保留 `K21101`，别删了重建），各返回 `edit-firmware-new 1000 成功`。兄弟包 0242/0243 早已挂 `K21101|K21104|K21105`，可作对照。
> - 验收：`query --vehicle-model-code K21104 --type ECU` 能列出 0242/0243/0244/0245；`firmware-relate-versions "kBwCVBq4,K21104" --version 0244` 返回里含 0244。
> - 实机 ✅：`upgrade 868244083368683 0245`（任务 `45412266`，19:43）、`rollback 868244083368683 0244`（任务 `45412268`，19:47）均 `upgrade_status=1`；设备最终停在 ECU **0245**。
> - **CLI 会一直打"任务尚未生成"，别当失败**：那是 helper 轮询历史接口拿不到结果，判据只有 ① `get-upgrade-history` 的 `upgrade_status` ② `query-device` 里的 ECU 版本。
> - **QDM559 不做包**：平台要的"整包"就是版本 zip 里现成的 `SteelDustApp_ota.bin`（按 §5.5.1 改成 `V0.2.4.X.bin` 再传）。

一句话流程：

1. **上架固件**（两个包都要上，型号挂 `K21101` = Xaber 300 美洲版）
2. **写 `device.yaml`**（`ota_type: Plateform`、`fota_combination: 1`、ECU `version_a=0244 / version_b=0245`）
3. **起隧道 + 可见 CMD 窗口跑脚本**（`console-run` 的 `console_run.py`，别在前台跑）
4. **看状态只用秒查脚本**（§5.5.4），别用轮询/整读大日志，会显得"卡住不动"

### 5.5.1 上架固件（关键就一条：文件名）

平台**按上传文件名解析版本号**，所以 `SteelDustApp_ota.bin` 必须改名成 `V0.2.4.X.bin`：

| 包 | 上传名 | 结果（实测） |
|---|---|---|
| 002_V01（0x0244） | `V0.2.4.4.bin` | `file_id=137351`，md5 `ED55166A3AA59EDF0276DD26A51F285C`，265,504 B |
| BETA261124（0x0245） | `V0.2.4.5.bin` | `file_id=137352`，md5 `A19EC9F66A4A3E978D225BC0231D306A`，265,536 B |

**别自己写上传脚本，用 `ninebot-project` 的 `add`**（它就是干这个的，参数/校验/查重都做完了）：

```powershell
$SK = <ninebot-project目录>\scripts\ninebot_ota.py
python $SK add --file V0.2.4.4.bin --model kBwCVBq4,K21101 --part-code Z0DK --version 0244 `
  --desc "移远内部固件，请勿升级！！！" --desc-en "QDM559 ECU 0244"
```
上架后用 `firmware-version-select?product_key=kBwCVBq4&firmware_type=ECU` 回查，能选到 `0244/0245` 才算真的上去了。
（自建上传脚本踩过的坑——`relate_version: []` 报 JSON parse error、缺 `productVehicleModelStringList` 报 1001、`s3-upload` 必须带 `firmware_version/vehicle_model_codes` 表单字段——都在 `references/平台固件上架与ECU互升级挂测.md`，用 `add` 就不用管这些。）

### 5.5.2 `device.yaml`（0244↔0245 最小可用）

```yaml
device_imei: "862708046065376"      # 862708046065376 对应 sn 48DGZ2602J0022
is_vpn: False
ota_type: Plateform                 # 注意平台这个词在脚本里拼写就是 Plateform
fota_combination: 1
fota_group_list: [[ECU]]
fota_version_dict:
  ECU:
    version_a: "0244"
    version_b: "0245"
verify_initial_version: True
first_upgrade_version: A            # 首轮从 A(0244) 升到 B(0245)
wait_time: 60
fota_part_timeout:
  ECU: 600
check_version_flag: True
is_updata_task_id: False
fail_stop_flag: False
```

- 脚本用**相对路径**读 `device.yaml`（`yaml_import()` 把键灌进 `globals()`）→ **必须在脚本所在目录启动**。
- `ex_version_list` 会自动生成 `0244→0245` / `0245→0244` 交替，`run()` 每轮自己滚动，不用手工改 yaml。
- 脚本是 `while True: E.one_operation()`，**没有轮数参数**，要停就关窗口/杀进程（但见 5.5.3 的红线）。

### 5.5.3 三条红线（都踩过）

1. **升级进行中绝不重复下发、绝不杀脚本进程**。杀进程 → 平台判"数据流上报，任务被终止"；紧接着再下发 → `处理中，请勿重发`、`OTA远程失败`（实测任务 45407968/45407978）。
2. **下发前先确认没有进行中的任务**：`get-upgrade-history` 带 `upgrade_status=0`，返回列表为空才发；残留任务用 `POST /api/iot/fore-close-device-ota-task`，body `{"sn":"48DGZ2602J0022","ota_task_result_id":<id>}` 收掉。
3. **依赖用占位模块绕，不要 pip install**：本机 pip 26.3 + urllib3 1.26.20 组合直接崩（`PoolKey.__new__() got an unexpected keyword argument 'key_proxy_ssl_context'`）。脚本只需 `pytest`（全文件没调用）和 `zlgcan`（CAN 才用），在 `_stubs\` 放两个空模块 + `PYTHONPATH` 指过去即可；占位模块**必须显式给 `__all__`**（`from x import *` 会读它，只给 `__getattr__` 会报 `'NoneType' object is not iterable`）。

### 5.5.4 看状态：用 `status.py` 秒查，别轮询

`559_upgrade\status.py`（随项目脚本一起维护）：一次读完就退出，**不做 `Start-Sleep` 循环**，日志只从尾部 seek 读固定字节（Tee 出来的 `run_*.log` 是 **UTF-16LE**，脚本自动识别）。

```powershell
python status.py              # 进程 + 脚本日志尾 + RTT 关键行，约 1~4s
python status.py --platform   # 再加平台任务状态（要有隧道，约 +4s）
```

**反例（别再做）**：`Start-Sleep 60` + 每轮整读 RTT 日志 / `Select-String` 全文件扫描 —— 大日志越跑越慢，还会被前台超时挪到后台，表现就是"AI 一直卡着不动"。

### 5.5.5 长跑与判活：不要把"正常执行"当异常（2026-12-04 踩过）

**这个脚本的正常样子**：`while True: one_operation()`，每轮 = 下发升级 → 轮询版本/状态（间隔 60s、单部件 `fota_part_timeout` 600s）→ 统计 → `time.sleep(wait_time=60)`。所以**窗口连续几分钟没有任何新行是正常的**。

判活只看三件（缺一不可，顺序照抄）：

1. 进程在：`Get-CimInstance Win32_Process -Filter "Name='python.exe'"` 里命令行含 `OTA_Stress`；
2. 业务产物在长：`statistic_log_*.xlsx` 的 mtime 在 10 分钟内更新过（每轮都会写一次，比看日志可靠）；
3. 平台侧有结果：`get-upgrade-history` 出现新的 `upgrade_status=1` 任务（或设备 ECU 版本跳变）。

| 现象 | 判定 |
|---|---|
| 窗口静默 1~3 分钟 | 正常（60s 轮询 + 每轮等 60s） |
| CLI 打"任务尚未生成" | 正常，以 history 为准 |
| 平台多出一条成功任务 | 正常且有效 |
| `statistic_log` 十几分钟不涨 + 栈停在 `time.sleep` 以外 | 真卡死，用 `py-spy dump --pid <pid>` 复核再处理 |
| 起来就退 / 窗口停在报错 | 依赖或环境问题，见下 |

**跑起来最常见的三个"假卡死"（都是环境，不是脚本逻辑）**：

1. **CMD 中文乱码**：bat 必须存 **GBK+CRLF** + `chcp 936` + `set PYTHONIOENCODING=gbk:replace` + `set PYTHONUNBUFFERED=1`。bat 存 UTF-8 再 `chcp 65001` 必花屏；外部读日志时脚本日志是 GBK，用 UTF-8 读会看到 `�����`（读法问题，别当日志坏了）。
2. **没装 socks**：CMD 里第一次跑要先 `pip install "requests[socks]"`，否则 `Missing dependencies for SOCKS support`，整个平台流程连不上。代理串用 `socks5h://127.0.0.1:1080`。
3. **`import_or_install` 现场装依赖 / zlgcan 缺子模块**：`from zlgcan.zlgcan_init import *` 在 pip 版 `zlgcan 0.3.0` 里不存在，脚本的 `import_or_install("zlgcan")` 会把它当缺依赖**现场 pip 装**，网慢就静默几分钟。没 CAN 时改成纯 `import zlgcan` + `try/except` 兜底常量：

```python
try:
    import zlgcan
    from zlgcan.zlgcan_init import *
except Exception:
    print("zlgcan 不可用，按无 CAN 模式运行")
    class _DummyCanType: pass
    ZCAN_USBCAN2 = 4
    ZCAN = None
    ZCAN_Transmit_Data = None
    ZCAN_TYPE_CAN = 0
    ZCAN_TYPE_CANFD = 1
```

兜底常量必须给（类默认参数 `can_type=ZCAN_USBCAN2`、`can_args={"can_type":ZCAN_USBCAN2}` 在模块加载时就要解析名字，整体注释导入会 `NameError`）。自检：`python -c "import runpy;runpy.run_path('OTA_Stress_V21_NoCAN.py', run_name='import_only');print('IMPORT_OK')"`，**10 秒内出 IMPORT_OK** 才算好。

**长跑（10H+）配置**（本机 2026-12-04 已落成）：

- 用 schtasks 拉起（`/sc ONCE /st 23:59 /IT`，Interactive only 才有可见窗口）；任务设置 `ExecutionTimeLimit=PT0S`、`StopIfGoingOnBatteries=false`、`DisallowStartIfOnBatteries=false`。
- 配一个每 10 分钟的看门狗（pythonw 跑，无窗口）：进程没了就 `schtasks /run` 拉起；进程在但 `statistic_log` 30 分钟不涨只**告警不杀**（可能正在升级中，杀进程会被平台判"数据流上报，任务被终止"）。
- 桌面**保持登录**（锁屏可以，注销/切用户/关机 = 任务停）；本机电源方案睡眠/休眠都是 0。
- 要停：`schtasks /end /tn "<任务名>"`，并确认 python 进程真没了，否则会继续下发 OTA。

### 5.5.6 证据速查

```powershell
# 脚本日志（UTF-16）
Get-Content <559_upgrade>\run_*.log -Encoding Unicode -Tail 30
# RTT 侧版本跳变 + OTA 包 md5
Select-String "F:\QDM559\RTT日志\rtt_*.log" -Pattern "g_OTA_MD5\[0-9\]|OTA30 ECU OVER|ECU version: 0x024"
```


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
- [`references/平台固件上架与ECU互升级挂测.md`](references/平台固件上架与ECU互升级挂测.md) —— 固件上架接口踩坑全记录、device.yaml 逐项、脚本逆向结论（几处死代码）、挂测实绩时间线、`status.py`
