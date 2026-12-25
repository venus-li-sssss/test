---
name: qdm562-cdc-status
description: 解析 QDM562EA(562) ECU 的 USB CDC 文本打印/串口抓包日志（含 Monitor 1Hz 块、MQTT/GNSS/BT/BLE/BMS/胎压/OTA/文件传输/IMU/三方外设/语音等模块状态与 *_DEBUG 调试通道），输出各模块状态判定、证据和期望核对，供软件测试快速判断。
---

# QDM562EA CDC 打印状态判定

## 用途

软件测试拿到 ECU 的 USB CDC 文本打印后，用本 skill 快速回答“各模块当前是什么状态、哪些明确失败、哪些只是进行中/空闲/日志不足”。仓库当前 `FW_VERSION=0x0767`（`ql-sdk/ql-application/threadx/src/common/global.h`）。

- 解析器：[scripts/cdc_status.py](./scripts/cdc_status.py)（仅 Python 3 标准库，无第三方依赖）。
- 打印格式/枚举/误判参考：[references/cdc_print_catalog.md](./references/cdc_print_catalog.md)。
- 回归测试：[tests/test_cdc_status.py](./tests/test_cdc_status.py)。

本 skill 是**经验规则辅助判断**，不是强制验收脚本；结论必须结合打印证据、测试步骤和固件版本确认。

## 适用范围与限制

- 适用：CDC 文本日志（`[YYYY-MM-DD_HH:MM:SS:mmm]` 主机时间戳 + 打印正文；支持 UTF-8 / GB18030 / UTF-16 BOM）。主机时间戳由抓包工具添加，固件自身通常不打印时间戳。
- 不适用：二进制 ECU 日志、只有裸字节流无文本前缀的日志、非 QDM562EA 平台的打印。
- 日志尽量抓完整：最好覆盖启动/目标动作/结束；至少覆盖目标模块的一个完整 1Hz Monitor 块。片段日志可能判 `unknown`、`transient` 或误读为旧状态。
- 存在长时间断层（例如 Monitor 块中间数分钟无输出）时先怀疑抓包/终端暂停、ECU 进入省电/休眠无 CDC 输出，**不要直接判 ECU 故障**。
- 新固件或新打印需按源码补充解析规则（见“扩展维护”）。

## 快速用法

```powershell
# 1) 默认文本报告到控制台（建议设 UTF-8 避免 PowerShell 代码页乱码）
$env:PYTHONIOENCODING = 'utf-8'
python "D:\sdk\QDM562EA\.github\skills\qdm562-cdc-status\scripts\cdc_status.py" "C:\logs\xxx.txt"

# 2) 文本报告写入文件（UTF-8；比 PowerShell 的 > 重定向可靠，后者会生成 UTF-16）
python "D:\sdk\QDM562EA\.github\skills\qdm562-cdc-status\scripts\cdc_status.py" "C:\logs\xxx.txt" -o "C:\logs\xxx_report.txt"

# 3) JSON（供后续筛选/自动化）
python "D:\sdk\QDM562EA\.github\skills\qdm562-cdc-status\scripts\cdc_status.py" "C:\logs\xxx.txt" --json -o "C:\logs\xxx_report.json"

# 4) 只看部分模块（仍解析全部以保证关联字段）
python "...\cdc_status.py" "C:\logs\xxx.txt" --focus mqtt --focus gnss --focus bt --focus file

# 5) 期望对照（软测断言，可重复）
python "...\cdc_status.py" "C:\logs\xxx.txt" --expect mqtt=connected --expect gnss=fix --expect bt=not_connected --expect file=idle

# 6) CI/批量门禁：存在 fail 模块或 --expect 未满足时返回 1（默认总是 0）
python "...\cdc_status.py" "C:\logs\xxx.txt" --strict
```

- 运行异常（文件读不了等）返回 `2`；`--strict` 返回 `1`；正常返回 `0`。
- `--strict` 只看 `fail` 和未满足的 `--expect`；`warn/unknown/idle/transient` 不会让 `--strict` 失败（需要时用 `--expect module=level:...` 或 `--expect module=facts字段=值` 自定义断言）。
- `--focus` 别名 `file` / `file_transfer`；`--expect file=...` 自动映射到 `file_transfer`。
- 多个文件：`paths...` 可给多个，文本报告依次输出；`--json` 输出列表。
- `--no-timeline` 去掉文本报告末尾的关键事件时间线；`--version` 查看版本。

## 判定级别

| 级别 | 含义 | 软测含义 |
|---|---|---|
| `ok` | 正常 | 当前日志明确支持正常 |
| `info` | 说明/正常 | 有打印但只是辅助信息，不构成正常/失败断言 |
| `transient` | 进行中/瞬态 | 连接中、搜星中、扫描中、校准中、升级中等过程态；需结合时序/再次抓取 |
| `warn` | 关注/警告 | 存在异常线索或需关注的状态（如 BT 任务关闭、已绑定胎压有告警位、文件读写失败线索），不一定是硬件故障 |
| `fail` | 失败/明确异常 | 日志出现明确失败事件（如 MQTT 连接失败重试未连上、文件传输错误码、IMU 存储失败被覆盖为 warn 等） |
| `idle` | 空闲/未配置 | 模块正常待机/未配置（如 OTA 待机、胎压未绑定、三方槽位全空闲） |
| `unknown` | 未知/日志不足 | 无法仅凭日志确认，需补充日志/字段（如 BMS 无告警打印、Voice 无打印） |

## 模块判定要点（模型速查）

13 个模块 key：`ecu`、`power`、`mqtt`、`gnss`、`bt`、`uart`、`bms`、`tire`、`ota`、`file_transfer`、`imu`、`third_party`、`voice`。

- **ecu**：`Monitor [LCC]:ecu_mode:N` 解码 `ecu_mode_e`（0 NULL/特殊 FCT、1 SLEEP、2 WAKING、3 SLOW、4 FAST、5 FALLING、6 PWRSAVING、7 PWRWELLING、8 PWRSAVE、9 STOP、10 STOP_ENTER、11 STOP_EXIT）。`4 FAST`=ok；`8 PWRSAVE`=transient（省电期间可能停 CDC 输出，补抓完整周期）；长时间无 ECU 打印/断电需结合其它模块。
- **power**：`Monitor Signal PWR:... ACC:... CHGing:... CHGDone:... OCB:...4VOUT:..., Bat:..., Volt:...`。`Volt` 原始单位 **0.01V**（`MC20_INF_18650_VOLT=volt/10`，原始 409≈4.09V）；`Bat` 是 SOC%（由 `calc_batSoc_byVol()` 按 V_FULL=4100mV/V_EMPTY=2750mV 换算，不是 mV）。PWR=1 主电存在 ok；PWR=0 warn（核对主电/供电测试条件）。
- **mqtt**：`Monitor Task monitor ... mqtt:N` 解码 `mqtt_state_e`：0 CLOSED、1 REGISTER（已注网/尝试连接）、2 CONNECT、3 CONNECTED。`mqtt=3` ok；`1/2` 需看事件：`MQTT Return code from MQTT connect is N`（CONNACK RC，4 为认证/鉴权/配置类失败，不直接判硬件）、`connect failed`、`server register failed` 等与 `mqtt=1` 共存则判 fail；`server connect successfully` 只是 TCP 成功，不等价 CONNECTED；`MQTT_STATE_CLOSED register successfully` 只到注网成功。`MQTT mqtt publish ... successfully`、`connect_manage`、`ret` 全 0 表示发布正常。NTP 回调成功仅辅助。长时间连接失败可能出现 `[zhaoyong debug reset]`/`RRRR`/`CCCC` 复位线索，单独关注。
- **gnss**：`Monitor Task monitor ... gnss:N` 解码 `loc_state_e`：0 CLOSED、1 GNSS_SCAN（搜星/扫描中，未定位）、2 GNSS_FIX（已定位）。**必须 `gnss=2` 且观察到 `LOC LOC_GNSS_FIX` 明细（`Mask/Fix/sig/lat/lon/H/D/Sate use/Sata view/HDOP`）才判 ok**；`gnss=2` 无明细判 warn；`gnss=1`/`Ignore GNSS`/`GNSS_FLAG`、`Monitor CSQ/SIG/View`、`Monitor ST/TIME` 均不等于定位。`nmea output timeout!!!`、`gnss open failed!`、`gnss nmea parser init failed.` 为明确失败/超时事件，按与最近 FIX 明细的时序取最新结果；`gnss_uart_init ret:-2` 语义未确认且常与 ret 0 并存，不单独判失败。`Ignore GNSS` 只是忽略/转发 NMEA 的调试。
- **bt**：`Monitor Task monitor ... BLE:N` 是 `get_bttask_status()` 蓝牙任务状态（0 CLOSED、1 OPENNING、2 OPENED、3 SLEEP、4 RESET、5 CLOSING），**不是连接状态**。连接看 `BT auth[allow],conn st[0x..],crypt st[..],unlock en[..],...`：`conn st` 位 `0x01 LE_CONNECTED`、`0x04 BR_ACL_CONNECTING`、`0x08 BR_ACL_CONNECTED`、`0x10 LE_AVD_GOING`（广播/发现流程中，不是已连接）、`0x20 BR_HID_CONNECTING`、`0x40 BR_HID_CONNECTED`、`0x80 BR_HID_DISCONNECTED`；连接位 `0x01|0x08|0x40`。`auth[n]` 是 `bts_unlock_allow()` 布尔（非认证阶段），`auth[0]/unlock_en=0/RSSI=0/conn st=0x10` 是空闲广播正常组合；`crypt st` 0 NULL、1 PRE_INF、2 SET_PASSWORD、3 AUTH、4 DATA。`BLE:2` 未连接判 ok（当前未连接）；`BLE:0` 判 warn（需关注配置/期望）；`BLE:1/4/5` transient；`BLE:3` info。`bt_reboot reason:xx` 判 warn（原因待固件确认，不等同 ECU 整机重启）。BT auth `ver:0766` 与仓库 `0x0767` 版本差异不是故障。
- **uart**：`Monitor Task monitor ... uartComm:N` 解码 `uartComm_state_e`：0 CLOSED、1 OPEN。`uartComm=1` 只是通信任务开启，**不代表外设应答**；`_5AA5 Receive 5AA5 cmd:len:...,cmd:...` 只证明收到帧；COMM DEBUG 默认关，需 `COMM_DEBUG_ENABLE`；`COMM ... failed!` 等错误线索会判 warn/fail。
- **bms**：`Monitor BMS2.0: N, BOOL: xxxx, Heap: ..., CPU: %..., FS: ..., URL: N GNSS_FLAG: N, poll: N`。`BMS2.0=0` 非故障（非 BMS2.0 模式/默认）；`ECU_BOOL` 位 0x1 BLECON、0x2 NETCON、0x4 POWER、0x8 ACC、0x10 TIME、0x20 GPS、0x40 LOGIN、0x80 AUTH、0x100 PRO、0x200 CHG、0x400 P、0x800 IAP；`URL` 11 TEST、12 BEIJ、13 FRA；`NB_INF_BOOL`（来自另一 Monitor 行 `mqtt upd ... NB_INF_BOOL 0x..`）0x1 ACCON、0x2 LOCK、0x4 SEAT_OPEN、0x8 BLUETOOTH、0x10 LOST、0x20 CHARGFULL、0x40 PASSWORD、0x80 CHARGING、0x100/0x200/0x400 LI_BAT1/2/3_IN、0x800 ACT、0x1000 SIM_ACT、0x2000 BRAKE_ON、0x4000 SEAT、0x8000 SIDE。`SOCREAD step: ONE..TWO..TREE..Four..Five..Six` 是轮询顺序，不代表 BMS 通信/电池正常。无明确 BMS 告警打印时判 **unknown**（无法仅凭 CDC 确认通信正常）；`bms_moni_way`、`bms_report`、`powerUp_commit_flag`、`package_bms_info`、`ala_bms_report_limit`、`bms_err_ala_nums` 为辅助。
- **tire**：`Monitor TIREPRESS bt:N mac:N scan:N`、`RT press:xxxx, temp:xxxx`、`status:xxxx, high:xxxx, low:xxxx`、`COUNT:xxxx`。`bt` 1=ECU_WITH_BT、2=TFT_WITH_BT；`mac` 0=BT_MAC_INVALID（未绑定）、1=有效；`scan` 0=OFF、1=ON；`status` 高字节前轮/低字节后轮，位 0x01 BONDED、0x02 胎压低、0x04 胎压高、0x08 高温、0x10 漏气、0x20 超时、0x40 电压低；告警位=`((status >> 8) & 0xFE) | (status & 0xFE)`（前/后轮各去掉 BONDED 0x01 位）。未绑定 `mac=0/scan=0/status=0/temp=0x2828` 判 idle（非故障）；`mac=0,scan=1` 判 transient（扫描中）；已绑定无告警 ok；已绑定有告警位 warn。
- **ota**：`Monitor OTA flag: N, IAP flag: N, IAP convert: N, OTA status: hex`。前三个是 g_bool 布尔；`OTA status` 是 `ota_flag` 目标位掩码（如 `0x10`，也兼容 `OTA status: 0` 的十进制 0 写法）（0x1 DIS、0x2/0x4/0x8 BMS1-3、0x10 ECU、0x20 BFG、0x40 MCU、0x80 CHG、0x100 VCU、0x200 ABS、0x400 TFT、0x800 HEP、0x1000 RWABS、0x2000-0x8000 BMS_FINDMY1-3、0x10000 SWITCH_LEFT、0x20000 SWITCH_RIGHT、0x40000 HEP_BEHIND、0x80000-0x200000 SHU1-3、0x400000 FL_APL、0x800000 HEAT_TE、0x1000000 BLE_SPEAKER、0x2000000 SPL、0x4000000 SFAL），**不是 OTA 进度枚举**。四项全 0=待机 ok；有标志位=transient（流程中），若同时存在 `OTA_DEBUG`/`IAP_DEBUG` 错误（fail/error/timeout/ssl init fail）则 fail。`OTA <-- //OTA DIS OVER` 等 `OVER` 是某目标升级结束提示，**不是错误**；`send fail` 是版本号下发失败而非必然整包失败；`MONI_DEBUG("ota ecu err")`、`MONI_DEBUG("OTA-finish")`、`ota_ack,power reset` 等辅助。OTA/IAP DEBUG 默认关，看不到前缀打印不代表没流程。
- **file_transfer**：`Monitor Task step: N, code: N`（step 0 NONE 空闲、1 BEGIN、2 TRANS、3 CRC、4 FN 结束；code 0 OK、1 SIZE、2 FLASH_ERASE、3 FLASH_WR、4 UPDATE(无需)、5 INDEX、6 BUSY、7 FORMAT、8 CHECK、0x10 REACK、0x11 SYS、0x12 TIMEOUT）。step=0/code=0 ok；step=4/code=0 完成 ok（带 `file_done`）；step 1-3 进行中 transient；code 0x10 REACK 重复应答/重发 transient；code 其它非 0 错误码 fail。`Trans task:`/`Step:`/`trans crc32`/`error:` 等调试行只作过程线索；`File fwrite file: ... failed, code:` / `File fread file: ... failed code:` 判 warn；`FILE_DEBUG_LOG `（BLE_FILE_DEBUG 默认关，`BLE_FILE_DEBUG_ENABLE` 打开）中 CRC FAILED/full/error/drop 为过程错误线索，无 Task step 时判 fail，有正常 Task step 时降为 warn；`File fopen file: ... failed` 常见于启动配置读取并回退默认，不单独判故障（记录在 prelude）。
- **imu**：`Dynamic Calib: Accel=... mg, Gyro=... dps, Accel_SD=..., Gyro_SD=..., Static_Delay=...` 是高频采样打印，单独出现 transient；`Dynamic calibration done: offset=a,b,c rps` 表示完成一次校准；有 done 且伴随 Dynamic Calib/acc_quiet/LSM6DS init 判 ok；只有 Dynamic Calib/acc_quiet 无 done 判 transient；仅 LSM6DS 初始化判 info；`ql_securedata_store(bd) fail` / `ql_securedata_read fail`、IMU 任务创建失败等判 warn/fail；`[LSM6DS]` init start/initialized 可多次出现，不直接判 ECU 重启；`LSM6DS_CHIP_NONE=0` 是常量不是故障。
- **third_party**：每 10 行槽位 `state: N, PartID: hex, valid: N, Localkey: ..., ttr: N` 为一个快照（10 槽）。全 `state=0 PartID=0 valid=0 Localkey=<空> ttr=0` 判 idle（空闲/未配置，不代表成功或故障）；不足 10 行无法组成完整快照时判 unknown（需补抓完整 `part_bind_display` 输出）；任意槽 `state=1` BUSY/`valid=1` 判 transient（进行中）；有绑定记录（`PartID` 非 0 且 valid=1/ttr>0）判 ok。`Monitor Read dvr/...` 等轮询请求只证明发起，不证明外设应答。`tire bind len: N`、`tire_alarm_len` 等辅助。
- **voice**：`Monitor Voices match: on,off,onCount,offCount` 仅规则匹配计数（旧固件全 0）；`VOICESEND_STEP_START/SEND` 表示发送流程；`VOICESEND_CODE_TIMEOUT`、`Voice trans send start failed`、`acc on, abort voice file transfer` 等错误判 fail；有正常打印判 info；无打印判 unknown（可能未配置音效）。

## DEBUG 通道（“debug 的也加上”）

固件在 `task_logger/logger_config.h`（`USE_LOG_CONTROL=1`）用 `odm_log.ninebot_log[]` 动态开关控制各 `*_DEBUG` 宏是否输出，默认值在 `task_logger/odm_logger.c` 的 `odm_log_control_init()`：

| 通道 | 宏/前缀 | 默认 | CDC 打开命令（关闭为 `*_DISABLE`） |
|---|---|---|---|
| Monitor | `MONI_DEBUG` → `Monitor ` | 开 | `MONITOR_DEBUG_ENABLE` |
| MQTT | `MQTT_DEBUG` → `MQTT ` | 开 | `MQTT_DEBUG_ENABLE` |
| BLE | `BLE_DEBUG` → `BLE ` | 开 | `BLE_DEBUG_ENABLE` |
| BT | `BT_DEBUG` → `BT ` | 开 | 无独立命令（默认开，见 `BT_DEBUG_ENABLE` 宏） |
| 5AA5 | `_5AA5_DEBUG` → `_5AA5 ` | 开 | `_5AA5_DEBUG_ENABLE` |
| IOV | `IOV_DEBUG` → `IOV ` | 开 | `IOV_DEBUG_ENABLE`（关闭命令原拼写 `IOV_DEBUG_DIABLE`） |
| LOC | `LOC_DEBUG` → `LOC ` | 开 | `LOC_DEBUG_ENABLE` |
| GNSS | `GNSS_DEBUG` → `GNSS ` | 关 | `GNSS_DEBUG_ENABLE` |
| OTA | `OTA_DEBUG` → `OTA ` | 关 | `OTA_DEBUG_ENABLE` |
| IAP | `IAP_DEBUG` → `IAP ` | 关 | `IAP_DEBUG_ENABLE` |
| COMM | `COMM_DEBUG` → `COMM ` | 关 | `COMM_DEBUG_ENABLE` |
| LOG | `LOG_DEBUG` → `LOG ` | 关 | `LOG_DEBUG_ENABLE` |
| LCC | `LCC_DEBUG` → `LCC ` | 关 | `LCC_DEBUG_ENABLE` |
| ODM | `ODM_DEBUG` → `ODM_DEBUG_LOG ` | 关 | `ODM_DEBUG_ENABLE` |
| IMU | `IMU_DEBUG` → `IMU_DEBUG_LOG ` | 关 | `IMU_DEBUG_ENABLE` |
| BLEFile | `BLE_FILE_DEBUG` → `FILE_DEBUG_LOG ` | 关 | `BLE_FILE_DEBUG_ENABLE` |

另有特殊命令（`odm_logger.c` 表）：`ODM_NTC_SNYC`、`ODM_CHECK_PAIR_INFO`、`ODM_CLEAR_PAIR_INFO`（执行一次同步/校对/清除动作后自动复位标志，不是持续日志开关）；`ODM` 自身默认关，打开后可看到 `ODM_DEBUG_LOG odm_log.rx_buf...`、`ninebot_log[%d]:%d`。CDC 输入命令在日志中形如 `<len>,<CMD>`（如 `12,OTA_DEBUG_ENABLE`），解析器会记入 `prelude.debug_switch_commands` / `debug_switch_states`，并在 DEBUG 通道表统计每个通道出现次数。

- `File ` 前缀不是动态 DEBUG：`common/file.c` 固定 `FILE_DEBUG_ENABLE 1`，输出 `File fopen/fwrite/fread ... failed`。
- `FILE_DEBUG_LOG ` 前缀来自 `BLE_FILE_DEBUG`（非 `File `），解析器单独归类为 `BLEFile` 通道（不是文件模块错误统计），参与文件模块过程错误线索。
- `Dynamic Calib:`、`acc_quiet GET!`、`[LSM6DS]`、`***********read_install_angle************`、`[num][tag]:LEVEL: msg`（如 `[gnss_uart_init]`、`[ik_gnss_task]`、`[ik_read_file_size]`）等是源码 `ik_printf`/`LOG` 直接输出，不受 DEBUG 宏控制，解析器单列统计（Bracket logs）。
- DEBUG 默认关的通道在日志里没有记录是正常的，**不能据此判模块正常或故障**；需要细节时让固件/测试通过 CDC 命令打开后重抓。
- 未见 `BT auth`（`BT_DEBUG` 默认开但新日志可能不打印）不代表 BT 故障；`BLE:0` 才是需要关注的任务态。
- 输出报告的 DEBUG 表显示各通道计数及 `seen_in_log`，可快速核对抓包时哪些调试通道开着。

## 输出内容与阅读

文本报告包含：

1. 基本信息（编码、总行数、空行、有效打印、起止时间/时长）与 summary 计数/模块速览表（级别、状态、说明、证据）。
2. 各模块详情：状态、级别、说明、关键指标（`metrics`）、证据（时间戳/行号/原文）。
3. 启动/preamble 线索（`prelude`：fopen 失败路径、fwrite/fread 失败、DEBUG 开关命令、hexdump/gnss 原始片段等）。
4. DEBUG 通道统计表。
5. 关键事件时间线（ECU/GNSS/MQTT/BT/OTA/IMU 状态跃迁，`--no-timeline` 可关）。
6. 未识别/噪声样本（`unknown`、`noise`），用于发现新打印格式或日志乱码。

`--json` 输出结构化字段：`tool/version/file/summary/modules/debug_channels/prelude/unknown/noise/extra_timeline`；每个模块 `{key,label,level,level_cn,status,detail,evidence,metrics,notes,facts}`。`facts` 是稳定的机器可读事实（如 `mqtt_state`、`connect_failed`、`gnss_state`、`fix`、`bt_task_state`、`bt_connected`、`tire_bound`、`tire_alarm`、`ota_active`、`file_step`、`file_done`、`imu_ok`、`imu_calibrated`、`third_party_all_idle`、`bms_alarm`、`voice_error`），`--expect module=facts字段=值` 可直接断言。

## 期望对照 `--expect`

常用语义别名（见 `--help`）：

- `ecu=fast|powersave|sleep|mode:N`
- `power=main_present`
- `mqtt=connected|register|closed|not_failed`
- `gnss=fix|scan|closed|not_failed`
- `bt=opened|closed|connected|unlock_allowed|not_connected`
- `uart=open`
- `tire=bound|unbound|no_alarm`
- `ota=idle|active`
- `file=idle|done|active|no_error`（也支持 `file_transfer`）
- `imu=calibrated|not_failed`
- `third_party=all_idle|bound`
- `bms=no_alarm`
- `voice=no_error`

也可写 `module=level:ok` 或 `module=facts字段=值`（如 `--expect mqtt=mqtt_state=3`）。

## 四份真实样例基线（回归参考）

| 样例 | 编码/行数 | 关键结论（默认解析器） |
|---|---|---|
| `cdctest.txt` | gb18030，2396 行，29 块，2026-12-12_19:43:52→19:44:24 | ECU FAST ok；power ok（Bat 94–100%，Volt 4.05–4.16V）；**mqtt fail**（RC4×2、connect_failed×2、server_register_failed×2，仅 register_success 未到 CONNECTED）；gnss transient（state=1，无 FIX）；bt warn（BLE:0 全程）；uart open ok；bms unknown（BMS2.0=0、SOCREAD 完整、无告警打印）；tire idle（未绑定 57 快照）；ota ok（29 块全 0）；file_transfer ok（29 条 step0/code0）；imu ok（done=1 offset=(0.000276,-0.002357,-0.002007)，Dynamic Calib 282）；third_party idle（14 快照全空槽）；voice unknown。prelude：fopen 失败 7 路径/8 次、hexdump 30、gnss raw 45、debug 开关命令 0；DEBUG 表 Monitor 521/MQTT 25/_5AA5 4/LOC 46/File 8/Bracket 38/DynamicCalib 285；unknown=0、noise=4。 |
| `cdctest1.txt` | utf-8，6017 行，84 块，20:29:10→20:49:17（中间约 18.66min 断层） | ECU transient（尾部 ecu_mode=8 PWRSAVE）；power ok；**mqtt fail**（RC4×5、connect_failed×4、server_register_failed×5）；gnss transient；bt warn（BLE:0）；uart ok（AA55 RX 9）；bms unknown；tire idle（190 快照）；ota ok（84 块全 0）；file_transfer ok（84 条全 0/0）；imu ok（done=1 offset=(0.000649,-0.003677,-0.002420)）；third_party idle（39 快照）；voice unknown。断层优先怀疑抓包/省电，不判 ECU 故障；DEBUG：Monitor 1599/MQTT 73/_5AA5 9/LOC 180/Bracket 104/DynamicCalib 291；unknown=0。 |
| `sleepcdc9.txt` | utf-8，6688 行，78 块，2026-12-08_15:27:05→15:27:47 | ECU FAST ok；power ok；**mqtt ok CONNECTED(3)**（publish 26，MQTT ret 78 全 0）；**gnss ok FIX**（LOC_GNSS_FIX 26 条，lat 23.0253545 lon 113.2412248 HDOP 0.423）；**bt warn**：BLE:2 任务开启，BT auth conn st=0x10（LE_AVD_GOING 广播/发现中，非已连接）、auth[0]/unlock_en=0/RSSI=0/crypt=0，ver:0766（旧固件 vs 仓库 0x0767），bt_reboot reason:06×2（同一时刻 15:27:12:758）；uart ok（uartComm=1，AA55 RX 0）；bms unknown（BMS2.0=0，NB_INF_BOOL=0x0，URL 11，SOCREAD 完整）；tire idle（156 快照）；ota ok（78 块全 0）；file_transfer ok（78 条全 0/0）；imu ok（done=2，offset=(0.001081,0.003905,-0.006171)，Dynamic Calib 510）；third_party idle（34 快照）；voice info（Voices match 78 次全 0，无 VOICESEND）。DEBUG：Monitor 1548/MQTT 112/BT 84/IOV 2/LOC 238/Bracket 90/DynamicCalib 518；unknown=0、noise=4。 |
| `BT1208.txt` | utf-8，3344 行，39 块，同 15:27 时间段子集 | 与 sleepcdc9 结论一致：mqtt ok CONNECTED，gnss ok FIX（LOC_GNSS_FIX 13），bt warn（BLE:2，conn 0x10，bt_reboot×1），power/ecu/uart/ota/file/imu/third_party 同上（imu done=1、Dynamic Calib 255）；voice info。DEBUG：Monitor 774/MQTT 56/BT 42/IOV 1/LOC 119/Bracket 45/DynamicCalib 259。 |

以上基线是当前固件/样例下的解析结果，并不代表 ECU 全部测试项通过：例如 `bms` 无告警打印只能判 unknown、`voice` 未触发、`third_party` 未绑定不影响判定但也不证明外设正常。

## 常见误判点（务必遵守）

1. `Volt` 是 0.01V 原始值（409→4.09V），不是 41V/4.1V 小数；`Bat` 是 SOC% 不是 mV。
2. `mqtt=1`/`server connect successfully`/`register successfully`/NTP 成功都不等于 MQTT CONNECTED；CONNACK RC4 是应用层认证/配置失败，不直接判蜂窝硬件。
3. `gnss=1`/`Ignore GNSS`/`GNSS_FLAG`/卫星数不等于定位；只有 `gnss=2` + `LOC_GNSS_FIX` 明细才是 FIX；`ret:-2` 不单独判失败。
4. `BLE:2` 是蓝牙任务开启不是连接；`conn st 0x10` 是广播/发现；`auth[0]`/`unlock_en=0`/`RSSI=0` 不是认证失败；`bt_reboot` 不是 ECU 重启；`ver:0766` 版本差异不是故障。
5. `BMS2.0=0`、`SOCREAD` 顺序打印不是故障也不是通信成功的证明；无告警打印只能 unknown。
6. 胎压未绑定全 0/`temp=0x2828` 不是故障；已绑定才有意义；`status` 高位/低位分别是前/后轮。
7. 三方槽位全空闲是 idle，不是成功；`Monitor Read ...` 轮询只是请求。
8. `OTA status` 是位掩码不是进度；`OVER` 是结束提示不是错误；OTA/IAP DEBUG 默认关不表示没有流程。
9. `File fopen failed` 多为启动配置缺失并回退默认，不直接判 FS/外设故障；`fwrite/fread failed` 与 `FILE_DEBUG_LOG` 过程错误要关注。
10. `LSM6DS_CHIP_NONE=0` 是常量不是故障；`Dynamic Calib` 高频正常；重复 LSM6DS init/initialized 不直接判 ECU 重启；只有 `Dynamic calibration done` 才是一次校准完成。
11. `uartComm=1`/`_5AA5 Receive` 只是任务开启/收到帧，不是外设应答；COMM DEBUG 默认关。
12. `Voices match` 只是匹配计数；`VOICESEND_CODE_TIMEOUT`/`Voice trans send start failed` 才是语音错误。
13. `Monitor: 0 0` 是 DVR 调试头（`g_Dvr` 状态/自动录制），不是错误；粘连行（如 `Monitor: ...` 后接其它前缀、hexdump 后粘 `Dynamic Calib:`/`Monitor `、`ble_adv_set...Monitor `、无时间戳 `state:` 继承上一行主机时间）解析器会拆分。
14. 长断层/尾部 `ecu_mode=8 PWRSAVE` 先怀疑抓包暂停/省电休眠，不直接判 ECU 故障。
15. `--strict` 只对 fail/未满足 --expect 返回 1，warn/unknown/idle/transient 不算失败。

## 扩展维护

- 新模块/新打印：在 `Analyzer._feed_*` 增加匹配并记录指标；在对应 `_mod_*` 给出级别/说明/证据；新 DEBUG 前缀加入 `SEGMENT_START_MARKERS` 和 `_classify_simple` 及 `_debug_channels` 表。
- 修改后运行回归：`python -m unittest discover -s "D:\sdk\QDM562EA\.github\skills\qdm562-cdc-status\tests" -v`（真实样例若不存在则相关用例如跳过）。
- 保持只用标准库；解析器输出编码统一 UTF-8（`-o`）。
- 规则依据来自仓库源码：`ql-sdk/ql-application/threadx/src/` 下 `task_logger/logger_config.h`、`odm_logger.c/.h`、`task_monitor/monitor.c/.h`、`function.c`、`tire_pressure.c`、`third_part.c`、`trans_file.c/.h`、`voice_upd.c`、`task_mqtt/mqtt.c/.h`、`task_location/location.c`、`ikotek_gnss/*.c`、`task_btle/bt_service.c/.h`、`ble_service.c`、`ble_crypto.c`、`bts_dfx.c`、`task_comm/uartComm.c`、`task_imu/imu_ReadData.c`、`common/file.c`、`common/ota.c`、`common/iap.c`、`common/ota_monitor_frame.c`、`common/utils.c`、`common/global.h`、`memory_map/ecu_memoryMap.h`。更多打印格式和行号见 [references/cdc_print_catalog.md](./references/cdc_print_catalog.md)。
