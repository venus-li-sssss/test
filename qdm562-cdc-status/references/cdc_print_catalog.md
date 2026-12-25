# QDM562EA CDC 打印格式、枚举与判定参考

源码根目录（相对仓库）：`ql-sdk/ql-application/threadx/src/`。当前仓库 `common/global.h` 中 `FW_VERSION=0x0767`。行号来自当前工作区版本，后续代码改动可能偏移；以源码符号名为准。

## 1. CDC 输出现象与解析

- 主机抓包工具给每行加时间戳前缀 `[YYYY-MM-DD_HH:MM:SS:mmm]`（固件自身通常不加时间戳，样例中仅个别无时间戳）。
- 支持编码：UTF-8（可带 BOM）、GB18030、UTF-16（LE/BE BOM）。解析器 `read_log_text()` 依次尝试。
- 固件打印多为 `ik_printf("PREFIX " FORMAT "\r\n", ...)`，前缀由 `task_logger/logger_config.h` 定义。
- 常见“粘连”行（一次读取包含多条打印，解析器 `split_body()` / `_split_dvr_remainder()` / `_split_simple()` 拆分）：
  - `Monitor: %x %x<后续打印>`：DVR 调试头 `Monitor: 0 0`（`g_Dvr` 状态/自动录制），后接第一个段标记的前缀。解析器把 `Monitor: v1 v2` 拆为 `DVR`，后续交 `split_body`。
  - 十六进制 dump（如 `34 9F 0A ...`）后粘 `Dynamic Calib:`、`Monitor `、`MQTT `、`LOC `、`BT `、`state: `、`mqtt_bts_event_report`：拆为 `HexDump` + 后续记录。
  - `ble_adv_set...Monitor `：拆为 `BT` + `Monitor`。
  - 无时间戳的 `state: ...`（三方槽位行）：继承上一行主机时间戳（`inherit_ts`），仍归属三方模块。
  - GNSS 原始 NMEA 被 `LOC_DEBUG(">>>>>>>>>>>Ignore GNSS: %d %s<<<<<<<.\n")` 拆成多行，出现 `<<<<<<<.` 片段：归类 `GNSSRaw`，仅统计不作为故障。
- 纯噪声（控制字符、`CC1161W` 等不可解析片段）进 `noise`；未匹配任何格式的普通行进 `unknown`（最多保留样本并参与统计）。

## 2. DEBUG 通道与开关

### 2.1 前缀宏（`task_logger/logger_config.h`）

| 宏 | 默认开/关 | 输出前缀 | 说明 |
|---|---|---|---|
| `MONI_DEBUG` | 开 | `Monitor ` | Monitor 1Hz 块与状态机关键打印 |
| `MQTT_DEBUG` | 开 | `MQTT ` | MQTT 状态机 |
| `BT_DEBUG` | 开 | `BT ` | BT auth、bt_reboot、蓝牙事件 |
| `BLE_DEBUG` | 开 | `BLE ` | BLE 服务事件 |
| `_5AA5_DEBUG` | 开 | `_5AA5 ` | 5AA5 帧接收 |
| `IOV_DEBUG` | 开 | `IOV ` | IOV 调试 |
| `LOC_DEBUG` | 开 | `LOC ` | 定位状态机、`LOC_GNSS_FIX` 明細、`Ignore GNSS`、`TS`/`LTE cell changed` |
| `OTA_DEBUG` | 关 | `OTA ` | OTA 流程（`dst id`、`<-- //OTA ... OVER`、`IAP successfully finish.` 等） |
| `IAP_DEBUG` | 关 | `IAP ` | IAP 发送状态（`iap_sendState_switch`、`Fota begin!` 等） |
| `COMM_DEBUG` | 关 | `COMM ` | UART 通信（`5AA5 frame checksum OK!!!!!!!!`、`uartComm open uart[%d] failed!` 等） |
| `BT_DEBUG` | 开 | `BT ` | 无独立 CDC 开关命令 |
| `GNSS_DEBUG` | 关 | `GNSS ` | gnss 任务调试（`gnss.c`） |
| `LOG_DEBUG` | 关 | `LOG ` | LOG |
| `LCC_DEBUG` | 关 | `LCC ` | LCC |
| `ODM_DEBUG` | 关 | `ODM_DEBUG_LOG ` | ODM 命令解析自身调试 |
| `BLE_FILE_DEBUG` | 关 | `FILE_DEBUG_LOG ` | BLE 文件传输（注意与 `File ` 区分） |
| `IMU_DEBUG` | 关 | `IMU_DEBUG_LOG ` | IMU 调试（`imu_ReadData.c` 高频采样） |
| `FILE_DEBUG`（`common/file.c` 固定 `FILE_DEBUG_ENABLE 1`） | 常开 | `File ` | `fopen/fwrite/fread ... failed` 文件 I/O 失败 |
| `ik_printf` 直接输出 | 常开 | 无前缀/自定义：`Dynamic Calib:`、`acc_quiet GET!`、`[LSM6DS]`、`***********...` | 不受 DEBUG 宏控制 |
| `ik_printf` / `LOG` 带标签 | 常开 | `[<num>][<tag>]:<LEVEL>: msg` | 样例：`ik_gnss_task`、`gnss_uart_init`、`handle_get_ver_event`、`handle_fw_update_event`、`ik_read_file_size` |

### 2.2 默认开关（`task_logger/odm_logger.c` `odm_log_control_init()`）

置 1：`NINEBOT_MONITOR_LOG`、`NINEBOT_MQTT_LOG`、`NINEBOT_BLE_LOG`、`NINEBOT_BT_LOG`、`NINEBOT__5AA5_LOG`、`NINEBOT_IOV_LOG`、`NINEBOT_LOC_LOG`。`NINEBOT_GNSS_LOG` 被注释掉，默认 0；OTA/IAP/COMM/LOG/LCC/ODM/ODM_BLE_FILE/IMU 默认 0。

`odm_logger.h` 数组下标顺序：
`NINEBOT_MONITOR_LOG=0, NINEBOT_MQTT_LOG, NINEBOT_BLE_LOG, NINEBOT__5AA5_LOG, NINEBOT_IOV_LOG, NINEBOT_OTA_LOG, NINEBOT_IAP_LOG, NINEBOT_COMM_LOG, NINEBOT_LOC_LOG, NINEBOT_LOG_LOG, NINEBOT_LCC_LOG, NINEBOT_GNSS_LOG, NINEBOT_ODM_LOG, NINEBOT_ODM_NTC_SNYC, NINEBOT_ODM_CHECK_PAIR_INFO, NINEBOT_ODM_CLEAR_PAIR_INFO, NINEBOT_ODM_BLE_FILE_LOG, NINEBOT_IMU_LOG, NINEBOT_BT_LOG, MAX`（具体以当前 `odm_logger.h` 为准）。

### 2.3 CDC 开关命令（`task_logger/odm_logger.c` `odm_log_cmd_table[]`）

命令按偶数 index 置 1、奇数 index 清 0（如 `OTA_DEBUG_ENABLE`/`OTA_DEBUG_DISABLE`）。`IOV_DEBUG_DIABLE` 原拼写为 DIABLE。表中所列：
`MONITOR_DEBUG_ENABLE/DISABLE`、`MQTT_DEBUG_ENABLE/DISABLE`、`BLE_DEBUG_ENABLE/DISABLE`、`_5AA5_DEBUG_ENABLE/DISABLE`、`IOV_DEBUG_ENABLE/DIABLE`、`OTA_DEBUG_ENABLE/DISABLE`、`IAP_DEBUG_ENABLE/DISABLE`、`COMM_DEBUG_ENABLE/DISABLE`、`LOC_DEBUG_ENABLE/DISABLE`、`LOG_DEBUG_ENABLE/DISABLE`、`LCC_DEBUG_ENABLE/DISABLE`、`GNSS_DEBUG_ENABLE/DISABLE`、`ODM_DEBUG_ENABLE/DISABLE`、`ODM_NTC_SNYC/DISABLE`、`ODM_CHECK_PAIR_INFO/DISABLE`、`ODM_CLEAR_PAIR_INFO/DISABLE`、`BLE_FILE_DEBUG_ENABLE/DISABLE`、`IMU_DEBUG_ENABLE/DISABLE`。无 `BT_DEBUG` 独立命令。

- CDC 收到的命令日志形如 `<rx_len>,<cmd>\r\n`（如 `12,OTA_DEBUG_ENABLE`）。
- `ODM_NTC_SNYC`、`ODM_CHECK_PAIR_INFO`、`ODM_CLEAR_PAIR_INFO` 在 `odm_log_control_init` 后按标志执行一次动作并复位为 0，不是持续日志开关。
- 打开 ODM 调试后能看到 `ODM_DEBUG_LOG odm_log.rx_buf:%s...`、`ODM_DEBUG_LOG ninebot_log[%d]:%d`。
- 解析器在 `prelude.debug_switch_commands` 记录 `<len>,<CMD>` 原文，在 `debug_switch_states` 记录 `{channel, action: on/off}`；并汇总各通道计数表 `debug_channels`。

### 2.4 解析器中跨通道的特殊归类

- `FILE_DEBUG_LOG ` 前缀 → tag `BLEFile`（`_feed_ble_file`），统计 `ble_file_events`，含 `fail/failed/full/error/drop idx` 进 `ble_file_errors`，作为 `file_transfer` 的过程错误线索；不会归入 `File `（文件 I/O）。
- `File ` 前缀 → tag `File`（`_feed_misc_prefix`）：解析 `fopen file: %s failed.`、`fwrite file: %s failed, code: %d.`（两处源码逗号拼写不一致均已兼容）、`fread file: %s failed code: %d.`；其余 `File ` 行进 `other_counts["File_other"]`。
- `Dynamic Calib:` → tag `DynamicCalib`，`_feed_dynamic_calib` 解析 `Accel/Gyro/Accel_SD/Gyro_SD/Static_Delay` 并计入 IMU。
- `[LSM6DS]...` → tag `LSM6DS`，记录 init/initialized/failed 等；`LSM6DS_CHIP_NONE=0` 是常量不是错误。
- `state: ...` → tag `ThirdParty`，无时间戳继承上一行时间戳。
- `[num][tag]:LEVEL: msg` → tag `Bracket`（`_feed_bracket`），按 tag 统计；`gnss_uart_init` 提取 `ret`（当前解析器只做统计/辅助，不因 `ret:-2` 单独判失败）；`ik_gnss_task` 提取 `gnss_flag:0x..`；`handle_get_ver_event` 提取 `gnss_type`；`handle_fw_update_event`、`ik_read_file_size` 记录事件。
- 无前缀的 NMEA/`***********...`/`ql_securedata_*`/`Dynamic calibration done:` 等走 `_feed_other`。

## 3. Monitor 1Hz 周期块（`task_monitor/monitor.c`）

1Hz Monitor 块以 `Monitor [LCC]:ecu_mode:%d` 开始，随后各模块的 `MONI_DEBUG` 行。解析器把每个块聚合（`Analyzer.blocks`）并抽取字段。

| 打印格式 | 字段/含义 |
|---|---|
| `Monitor [LCC]:ecu_mode:%d` | `ecu_mode`（`ecu_mode_e`），块起始 |
| `Monitor Signal PWR:%d ACC:%d AUTO:%d CHGing:%d CHGDone: %d OCB: %d,4VOUT: %d, Bat: %d, Volt: %d.` | g_bool 布尔、`Bat`=SOC%（`MC20_INF_18650_SOC`）、`Volt`=`volt/10`（单位 0.01V，`MC20_INF_18650_VOLT`） |
| `Monitor Task monitor: %d, mqtt: %d, gnss: %d, BLE: %d, uartComm: %d, crypto_status: %d` | `ecu_mode`、`mqtt_state`、`loc_state`、`get_bttask_status()`、`uartComm_state`、`crypto_status` |
| `Monitor BMS2.0: %d, BOOL: %04x, Heap: %d, CPU: %%%d, FS: %d, URL: %d GNSS_FLAG: %d, poll: %d.` | `BMS2.0` 模式/默认、`MC20_INF_ECU_BOOL` 位、剩余堆、CPU 使用率 %、文件系统剩余、`MC20_INF_SET_URL`、`gnss_open_flag`、`partsInfo_poll_flag` |
| `Monitor OTA flag: %d, IAP flag: %d, IAP convert: %d, OTA status: %x` | 前三个 `g_bool` 布尔，`OTA status` 为 `ota_flag` 位掩码 |
| `Monitor mqtt upd: %d, CHG online: %d, TFT upd: %d, online: %d, send: %d NB_INF_BOOL 0x%x` | `B_*` 布尔与 `NB_INF_BOOL` 位 |
| `Monitor Monitor set %x bool %x` | `MC20_INF_SET` 位与 `MC20_INF_RTSTATE_BOOL2` 位 |
| `Monitor Task step: %d, code: %d` | `file_send_task.step/code` |
| `Monitor MODE: %d` | `monitor0_task` 模式 |
| `Monitor Failed create <task> code: %d` | 任务创建失败（`create_task_fail` 日志） |
| `Monitor Read <外设> ...` | 外设轮询请求（`function.c`：`Read dvr PN`、`Read dvr ver`、`Read dvr random`、`Read fl_apl ver/pn/random`、`Read HEAT TE VER PN`、`Read BLE SPEAKER VER PN`、`Read SPL VER PN`、`Read SFAL VER PN`、`Read SHU1/2/3 PN`、`Read Log id/step/request no` 等） |
| `Monitor TIREPRESS bt: %d mac: %d  scan: %d` / `Monitor RT press: %x, temp: %x` / `Monitor status: %x, high: %x, low: %x` / `Monitor COUNT: %04x` | 胎压（`tire_pressure.c`） |
| `Monitor LOCAL BT OPEN SCAN` / `LOCAL BT CLOSE SCAN` / `BT whitelist clear` | 胎压本地扫描事件（`tire_pressure.c`） |
| `Monitor bms_moni_way = %d` / `bms_err_ala_nums = %d` / `bms_report way = %d[,num = %d]` / `bms_report_zero` / `BMS1/2/3 plug/lost...` / `package_bms_info len: %d` / `powerUp_commit_flag` / `ala_bms_report_limit` / `acc off poll` / `acc off report%d` | BMS 辅助打印（`function.c`） |
| `Monitor SOCREAD step: ONE/TWO/TREE/Four/Five/Six` | BMS SOC 顺序读取，仅轮询顺序 |
| `Monitor Voices match: %d, %d, %d, %d` / `RULES dis: ...` / `VOICESEND_*` / `Voice ...` / `voices_info_len:` / `tire_alarm_len:` | 语音（`voice_upd.c`） |
| `Monitor ST: %d, TIME: ...` / `Monitor CSQ : %d, SIG: %d, View: %d - %d.` / `Monitor Begin Gnss...` | GNSS 辅助（非定位判定依据） |
| `Monitor HCI complete event...` / `Monitor Save bt flag: %d` / `Monitor BT open` / `Monitor BT close` | BT 辅助事件 |
| `Monitor MODE...`、`Monitor ecu enter fast mode...`、`MONITOR_PWRSAVE`、`monitor_pwrsaveinto`、`enter monitor_pwrsaving successfully!!!!!`、`PowerSaving count down:...`、`monitor_pwrwell`、`monitor pwrwelling successfully`、`monitor_wakeUp`、`monitor waking successfully`、`monitor_fallInto`、`monitor falling successfully`、`Falling count down:...`、`Save bt flag: %d`、`BT close`、`BT open`、`MODES...`、`Enter into sleep`、`ECU enter fast mode --->.`、`FAST mode wakeup, type: %d`、`Enter into stop`、`stop exit type: %d`、`monitor: %d, mqtt: %d, gnss: %d, BLE: %d, uartComm: %d.` 等 | 电源/模式状态机事件，`_feed_power_event` 收集；`power reset`/`stop_mode_reset` 记入 `reset_events`；`[zhaoyong debug reset]` 记入 `debug_reset` |
| `Monitor MONI_DEBUG("ota ecu err")`（`common/ota.c:174`）、`OTA-finish`（`:406/:681`）、`dwret = %d`（`:955`）、`Enter send,g_iap_filesize %d`（`:986`）、`iap part success`（`:1073`）、`iap tft con %d`（`:1159`）、`wait dis reset,%d`（`:1166`）、`set ota suc flag %d`（`:1197`）、`OTA_STEP_FINISH`（`:1206`）、`send_sucess` / `send fail`（`ota_monitor_frame.c:1004/1007`）、`nimble_os`、`flag open nimble_os`、`report moni info...`、`report part prog...`、`fit part moni data`、`part moni begin = %d`、`file size =%d` 等 | OTA/IAP 辅助打印，进 `ota_events/ota_errors/ota_success` |
| `Monitor Trans task: ...`、`Step: ...`、`trans crc32`、`trans resend`、`Discard stale ACK`、`Next segment waiting`、`Segment transmission completed`、`write file`、`file size`、`eCode`、`Resume full ack`、`error: %d, resp_index: %x, ack size: %d`、`Reack: ...` 等（`trans_file.c`） | 文件传输过程调试，进 `file_events/file_errors` |
| `Monitor Dynamic Calib` 等直接打印（见 IMU） | 实际输出无 `Monitor ` 前缀的走 Other/LSM6DS |

### 3.1 位域/枚举

- `ecu_mode_e`（`task_monitor/monitor.h:11-23`）：0 NULL（空/特殊 FCT）、1 SLEEP、2 WAKING、3 SLOW、4 FAST（正常工作）、5 FALLING、6 PWRSAVING、7 PWRWELLING、8 PWRSAVE、9 STOP、10 STOP_ENTER、11 STOP_EXIT。
- `mqtt_state_e`（`task_mqtt/mqtt.h:18-22`）：0 CLOSED、1 REGISTER、2 CONNECT、3 CONNECTED。
- `loc_state_e`（`task_location/location.h:5-8`）：0 CLOSED、1 GNSS_SCAN、2 GNSS_FIX。
- `uartComm_state_e`（`task_comm/uartComm.h:16-18`）：0 CLOSED、1 OPEN。
- `bt_state_t`（`task_btle/bt_service.h:67-73`）：0 CLOSED、1 OPENNING、2 OPENED、3 SLEEP、4 RESET、5 CLOSING。
- `crypto_status_e`（`task_btle/ble_crypto.h:18-23`）：0 NULL、1 PRE_INF、2 SET_PASSWORD、3 AUTH、4 DATA。
- `URL`（`MQTT_URL_*`）：11 TEST、12 BEIJ、13 FRA。
- `MC20_INF_SET` 位：`0x1 GSM_GPS、0x2 SPD_LIMIT、0x4 BMS_LOG_OFF、0x8 BLE_LOG_ON、0x40 POWERSAVE_ENABLE、0x80 STOP_ENABLE`；`MC20_INF_RTSTATE_BOOL2` 位：`0x1 POWERSAVE、0x2 STOP、0x4 OTA、0x8 BD_FLAG(标定完成)`。
- `MC20_INF_ECU_BOOL` 位：0x1 BLECON、0x2 NETCON、0x4 POWER、0x8 ACC、0x10 TIME、0x20 GPS、0x40 LOGIN、0x80 AUTH、0x100 PRO、0x200 CHG、0x400 P、0x800 IAP、0xF000 KIND。
- `NB_INF_BOOL` 位：0x1 ACCON、0x2 LOCK、0x4 SEAT_OPEN、0x8 BLUETOOTH、0x10 LOST、0x20 CHARGFULL、0x40 PASSWORD、0x80 CHARGING、0x100/0x200/0x400 LI_BAT1/2/3_IN、0x800 ACT、0x1000 SIM_ACT、0x2000 BRAKE_ON、0x4000 SEAT、0x8000 SIDE。

### 3.2 电源/SOC 计算（`monitor.c:221-222`、`common/utils.c:63-92`）

- `g_MC20CmdMap[MC20_INF_18650_VOLT] = volt / 10`：原始 Volt 字段单位 0.01V（409 → 4.09V）；解析器以 `volt_raw_min/max` 与 `volt_min_v/max_v = raw/100` 展示。
- `g_MC20CmdMap[MC20_INF_18650_SOC] = calc_batSoc_byVol(volt)`：`Bat` 为 SOC%，范围 0–100。换算常量：`V_FULL 4100`、`V_EMPTY 2750`、`VLow 3333`、`VLowCap 14`（mV，注意原始 volt 为 mV 级）。
- `PWR` g_bool：1 主电存在；`ACC`：1 ACC 开；`CHGing` 充电中；`CHGDone` 充电完成；`OCB`、`4VOUT` 输出开关。

## 4. 各模块打印与判定依据

### 4.1 MQTT（`task_mqtt/mqtt.c`）

- 1Hz 字段：`Monitor Task monitor ... mqtt:N`。
- 关键打印：
  - `MQTT Return code from MQTT connect is %d`（L837）：CONNACK 返回码（RC4 多为认证/鉴权配置类，非硬件）。
  - `MQTT mqtt server connect failed %d`（L759）、`MQTT mqtt server connect successfully`（L763，仅 TCP 成功）。
  - `MQTT mqtt_connect mqtt_server_connect failed`（L997）、`MQTT mqtt_connect mqtt_server_register failed`（L1016）。
  - `MQTT MQTT_STATE_CLOSED register successfully.`（L1202）、`MQTT_STATE_CLOSED register failed retry: %d.`（L1235）、`MQTT_STATE_REGISTER connect successfully.`（L1274）、`MQTT_STATE_REGISTER connect failed.`（L1309）。
  - `MQTT mqtt publish error: %d.`（L527）、`MQTT mqtt publish %x, %02x data successfully: %d.`（L530）、`MQTT_PUB_DATA failed, mqtt_connect`（L1372）。
  - `MQTT mqtt server register failed ret: %d`、`MQTT mqtt server subscribe failed ret: %d`、`MQTT mqtt server unregister...`、`Reset DATA CALL`（L632）、`*** DNS fail ***`（L947）、`mqtt open datacall_start... failed`（L973/979）、`rtc_syncBy_ntp_callback: %d`（L896/899，辅助）、`MQTT_CONN_HW_ERROR`（L1427）、`MQTT_CONN_PG_ERROR: %d`（L1434）、`MQTT Disconnected...`。
  - 失败复位线索：`RRRR`/`CCCC` 或 `[zhaoyong debug reset]monitor_mqtt_state...`、`bt_reset_evt_report(MQTT_TASK_ERROR)`、`ql_power_reset()`（长时连不上才可能触发）。
- 状态机：REGISTER(1) 尝试 CONNECT；失败每 20s 重试；单次注网连续失败 `count>=3` 清计数 + `switch_cfun()` + CLOSED + 反注册；累计失败 `>=10`（非 OTA/IAP/FCT）可能 `MONITOR_RESET`。
- 判定：`mqtt=3` ok；`mqtt=1` 且见 CONNACK 非 0（如 4）/connect failed/register failed 判 fail；`mqtt=2` 且无失败事件为 transient；`server connect successfully`/`register successfully` 单独不能判 CONNECTED；`publish successfully`/`ret 0` 辅助；`connack_return_codes` 统计各 RC 次数。

### 4.2 GNSS（`task_location/location.c`、`gnss.c`、`ikotek_gnss/*`）

- 1Hz 字段：`Loc` 状态机 `LOC` 前缀（`LOC_DEBUG` 默认开）与 `Monitor Task monitor ... gnss:N`。
- 关键打印：
  - `LOC LOC_STATE_CLOSED open successfully/failed`、`LOC_STATE_GNSS_SCAN close successfully/failed`、`LOC_STATE_GNSS_FIX close successfully/failed`、`LOC gnss close failed.`、`LOC GNSS close`。
  - `LOC LOC_GNSS_FIX speed = %d  gnss_speed = %f`（L374）。
  - `LOC LOC_GNSS_FIX Mask: %x, Fix:%d sig: %d lat: %10.7f lon: %10.7f, H: %f, D: %f, Sate use %d, Sata view: gp %d - gb %d. HDOP: %f`（L375；注意两个 `%d` 之间是空格不是逗号）。样例：`LOC_GNSS_FIX Mask: f, Fix:3 sig: 1 lat: 23.0253680 lon: 113.2412192, H: 57.500000, D: 9.789000, Sate use 32, Sata view: gp 12 - gb 16. HDOP: 0.470000`。
  - `LOC >+Ignore GNSS: %d %s`（`gnss.c:214`，NMEA 转发/忽略调试，不是错误；原始 NMEA 被拆多行）。
  - 裸行：`ik_printf("nmea output timeout!!!\r\n")`（`location.c:272`）、`ik_printf("gnss open failed!\r\n")`（`gnss.c:338`）、`ik_printf("gnss nmea parser init failed.\r\n")`（`gnss.c:349`）、`gnss_uart_init`（`ikotek_gnss/ik_gnss_app.c:84`：`ik_gnss_uart_open baud=%lu, ret:%d`）、`ik_gnss_task start, free_heap:%d`（`:448`）、`gnss_flag:0x%x`（`:454`）、`gnss_type:%d`（`:318`）、`fw update done, switch to AGPS`（`:390`）、`ik_read_file_size` 的 `open cfg file fail`（辅助）。
  - 辅助：`Monitor ST: %d, TIME: ...`、`Monitor CSQ : %d, SIG: %d, View: %d - %d.`、`LOC TS: ...`、`LOC LTE cell changed`。
- 判定：`gnss=2` + `LOC_GNSS_FIX` 明细 → ok；`gnss=2` 无明细 → warn；`gnss=1` → transient；`gnss=0` 且历史有 FIX → transient（当前关闭），否则 idle；裸超时/失败行取最新时序与最近 FIX 比较，最新为失败事件 → fail；`GNSS_FLAG` 只是 `gnss_open_flag`；`gnss_uart ret:-2` 语义未确认，不单独判失败。

### 4.3 蓝牙/BLE（`task_btle/bt_service.c`、`ble_service.c`、`ble_crypto.c`、`bts_dfx.c`、`bts_nvs.c`）

- 1Hz 字段 `BLE:N` 是 `get_bttask_status()`（`bt_state_t`），不是连接状态。
- `BT auth[%d],conn st[0x%02x],crypt st[%d],unlock en[%d],br rssi rt[%d],br rssi ref[%d],le rssi rt[%d],le rssi ref[%d], user_index[%d], ver:%04x`（`bt_service.c:801`）。
  - `conn st` 位（`bt_service.h:89-94`）：0x01 `STATE_LE_CONNECTED`、0x04 `STATE_BR_ACL_CONNECTING`、0x08 `STATE_BR_ACL_CONNECTED`、0x10 `STATE_LE_AVD_GOING`（广播/发现流程，不是连接）、0x20 `STATE_BR_HID_CONNECTING`、0x40 `STATE_BR_HID_CONNECTED`、0x80 `STATE_BR_HID_DISCONNECTED`。连接位=0x01|0x08|0x40，连接中=0x04|0x20。
  - `auth[n]` 是 `bts_unlock_allow()` 布尔（连接位非 0 + `unlock_enable!=0` + RSSI 条件），不是认证阶段/失败；`crypt st` 为 `crypto_status_e`；`unlock_en=0` 解锁未使能；RSSI 0 表示无读数/无参考。
- `BT bt_reboot reason:%02x, time:%llu`（`bts_dfx.c:409`；样例 reason 06、time 为 64 位大数）。非 ECU 整机重启，原因待版本确认，出现时 warn。
- 其他打印：`BT OPEN BT sucess can do next step`（L874）、`OPEN BT failed please check SW config`（L886）、`ECU BT open.`（L894）、`ECU BT open failed.`（L911）、`ECU BT open ok.`（L914）、`bt state : BT_STATE_...`（L1104/1116/1215/1242/1255）、`[warning]operate is busy...`（L192）、`close bt stack`（L300）、`[error], bt_service_queue is null`（L342）、`[warning], ecu is sleeped...`（L350/352）、`bt poll connect HID`（L549）、`rssi too low, disconnect acl.`（L834）、`pair timeout...`（L1620）、`handle ACL connect failed reason[%d]`（L1662）、`handle hid connect msg: result[0x%02x]`（L1714）、`bluetooth power on failed/success`（L1525/1532）、`BTTASK_IND_BTFIRMWARE_ASSERT,power reset`（L1545）。
- BLE/BTS：`Read bt config info faild...`（`bts_nvs.c:78`）、`[error], bts_get_mac_from_str`（`bts_dfx.c:687`）、`ble_crypto_init`（`ble_crypto.c:56`）、`ble_crypto_try_default_pwd key_state = %d`（L120）、`ble_crypto_try_default_pwd, count[%d], faild[%d]`（L135/137）、`crypto_status: %d, nb_decrypt return: %d.`（L210）、`decrypto error, disconnect ble acl`（L224）、`[LE]notify failed...`/`[LE]indicate failed...`（`ble_service.c:265/1142/1147`）、`[LE]le disconnect %d`（L568）、`disable adv, g_NBCmdMap[NB_INF_BOOL] = [0x%x]`（L633）、`[error]ble_rx_len[%d]`（L698）、`ble_dev_paired_callback info->success_flag: %d`（L765）、`[info]handle GATT connected: role [%d] handle [%d]`（L859）、`[QEUC_BT][LE]handle GATT disconnected handler %d`（L893）、`[BTTEST] identity success...`（L963）、`[PAIRED BD index:...`（L982）；`ble_adv_set`（粘连拆分）。
- 样例旧固件 `BT auth ... ver:0766`，仓库 `FW_VERSION=0x0767`，版本差异不是故障。新固件样例无 `BT auth` 行（可能 BT_DEBUG/版本/配置差异），缺失不判故障。
- 判定：BLE:2 + 连接位 → ok（有 bt_error/reboot 或 auth=0 提示）；BLE:2 无连接位 → ok（无连接位空闲广播），若 `bt_reboot` 则 warn；BLE:0 → warn（配置/未启动/窗口不足）；BLE:1/4/5 transient；BLE:3 info；无 BLE 字段但 BT auth 有连接位 → ok；仅事件 → unknown。

### 4.4 UART/COMM/5AA5（`task_comm/uartComm.c`）

- 1Hz 字段 `uartComm:0/1`（0 CLOSED、1 OPEN），仅任务开启状态。
- `_5AA5_DEBUG` 默认开：`_5AA5 Receive 5AA5 cmd:len:...,src:...,dst:...,cmd:...,index:...,data:...`（L1913 附近）仅证明收到帧，解析器统计 `aa55_rx_count` 与 `cmd_counts`。
- `COMM_DEBUG` 默认关，打开后：`COMM 5AA5 frame checksum OK!!!!!!!!`、`COMM uartComm open uart[%d] failed!`（L2008）、`COMM Wait other data.`、`COMM Delete all.`、`COMM Move forward index: %d, len: %d.`、`COMM uartComm get config failed!`、`COMM uartComm_reset ================`、`COMM Task comm enter wait msg.` 等；含 failed/fail/error 进 `uart_failures`。
- 判定：`uartComm=1` 为 ok（任务开启）；`uartComm=0` warn；有 `uart_failures` 关注/降级；`_5AA5 Receive` 数量只作通信线索，不证明外设应答。

### 4.5 BMS/整车（`task_monitor/function.c`、`monitor.c`）

- 1Hz 字段：`BMS2.0`、`ECU_BOOL`、`NB_INF_BOOL`、`URL`、`GNSS_FLAG`、`poll`。
- 辅助打印：`bms_moni_way = %d`（function.c:1355）、`bms_report_zero`（L1385）、`bms_err_ala_nums = %d`（L1467）、`bms_report way = %d[,num = %d]`（L1479/1492）、`acc off report%d`（L1563）、`powerUp_commit_flag`（L2006）、`package_bms_info len: %d`（L2138/2157）、`BMSBMSBMS log set...`（L2563）、`BMS1/2/3 plug/lost............`（L4267-4296）、`Monitor SOCREAD step: ONE/TWO/TREE/Four/Five/Six`。
- 判定：无明确 BMS 告警/充电告警打印时 unknown（CDC 仅显示 BMS 相关状态字，无告警不代表通信一定正常）；BMS2.0=0 非故障；SOCREAD 全序列只代表轮询顺序；若有 BMS 告警/故障打印归 fail/warn。`bms_err_ala_nums` 非 0 关注。

### 4.6 胎压（`task_monitor/tire_pressure.c`、`memory_map/ecu_memoryMap.h`）

- 1Hz Monitor 格式：`Monitor TIREPRESS bt: %d mac: %d  scan: %d`、`Monitor RT press: %x, temp: %x`、`Monitor status: %x, high: %x, low: %x`、`Monitor COUNT: %04x`（`tire_pressure.c:430-467` 附近）。
- `bt`：1 `ECU_WITH_BT`、2 `TFT_WITH_BT`；`mac`：0 `BT_MAC_INVALID`（未绑定）/1 有效；`scan`：0 OFF/1 ON。
- `status`（`GAUGE_STATUS`）高字节=前轮、低字节=后轮；位：0x01 `GAUGE_STATUSBIT_BONDED`、0x02 `PRESS_LOW`、0x04 `PRESS_HIGH`、0x08 `TEMP_HIGH`、0x10 `LEAK`、0x20 `TIMEOUT`、0x40 `VOLT_LOW`（`ecu_memoryMap.h`）；告警位=`((status >> 8) & 0xFE) | (status & 0xFE)`（前/后轮分别去 BONDED 0x01）。`high/low/COUNT` 的高低字节同样按前/后轮拆分。
- `RT press` 为原始压力/采样值（未绑定全 0 或默认值）；`temp` 在未绑定时可能为 0x2828（10280，非真实温度）。
- 其他：`tire bind len: %d`、`tire_alarm_len: ...`（`third_part.c:127` 等辅助）；`Monitor LOCAL BT OPEN SCAN/CLOSE SCAN`、`BT whitelist clear`。
- 判定：无快照 unknown；`bt` 非 1/2 unknown；`mac=0,scan=0` 且无告警位 idle（非故障）；`mac=0,scan=1` transient；`mac=1` 有告警位 warn，无告警位 ok；`mac=1` 且 `status` 0x0101（仅 BONDED 位）`alarm_bits=((status>>8)&0xFE)|(status&0xFE)=0` → ok。

### 4.7 OTA/IAP（`common/ota.c`、`common/iap.c`、`common/ota_monitor_frame.c`、`common/global.h`）

- 1Hz 字段：`Monitor OTA flag: %d, IAP flag: %d, IAP convert: %d, OTA status: %x`（解析器同时兼容 `0x` 前缀与样例中 `OTA status: 0` 的十进制 0 写法）。
- `ota_flag` 位（`OTA_BOOLMARK_*`，`global.h`）：0x1 DIS、0x2 BMS1、0x4 BMS2、0x8 BMS3、0x10 ECU、0x20 BFG、0x40 MCU、0x80 CHG、0x100 VCU、0x200 ABS、0x400 TFT、0x800 HEP、0x1000 RWABS、0x2000/0x4000/0x8000 BMS_FINDMY1-3、0x10000 SWITCH_LEFT、0x20000 SWITCH_RIGHT、0x40000 HEP_BEHIND、0x80000/0x100000/0x200000 SHU1-3、0x400000 FL_APL、0x800000 HEAT_TE、0x1000000 BLE_SPEAKER、0x2000000 SPL、0x4000000 SFAL。
- `OTA_DEBUG` 默认关：`OTA dst id: %d code: %d, %x`、`OTA <-- //OTA DIS OVER`、`//OTA BMS OVER`、`MCU OVER`、`HEP OVER`、`ABS OVER`、`RW ABS OVER`、`BFG OVER`、`BOX OVER`、`left/right switch OVER`、`FINDMY1-3 OVER`、`SHU1-3 OVER`（ota.c:217-645）、`OTA Check IAP: %d, %s`（:791）、`OTA IAP successfully finish.`（:1057）、`OTA url: %s.`（:1250）。
- `IAP_DEBUG` 默认关：`IAP iap_sendState_switch state: %d - %d`、`IAP_info_init OK!`、`IAP size: %d.`、`Fota begin!, m_IAP_FileSize=%d`。
- Monitor 辅助：`Monitor ota ecu err`（ota.c:174）、`Monitor dwret = %d`、`Enter send,g_iap_filesize %d`、`iap part success`、`iap tft con %d`、`wait dis reset,%d`、`set ota suc flag %d`、`OTA_STEP_FINISH`、`MONI_DEBUG("OTA-finish")`；`ota_monitor_frame.c`：`fit part moni data %d`、`file size =%d,type =%d`、`lingbo os ver %d`、`part moni begin = %d`、`report moni info...`、`report part prog %d...`、`flag open nimble_os`、`send_sucess`、`send fail`、`send nimble_os`、`send dis nimble_os`。
- `OTA_STA_*` 状态枚举（`ota_monitor_frame.h:18-44`）：0x01 CMD_REV_SUC、0x02 CMD_REV_FAIL、0x03 CMD_REV_BUSY、0x04 CMD_REV_SIG_FAIL、0x05 CMD_REV_REF、0x22 DW_BEGIN、0x23 DW_IN_VE_FAI（完整性校验失败）、0x24 DW_FWT_CK_FAI（固件类型校验错误）、0x25 DW_URL_ERR、0x26 DW_HTTP_BUSY、0x27 DW_POWD、0x28 DW_POWD_OVER、0x29 DW_POWD_DEY、0x2B DW_TIMEOUT、0x3E DW_FAIL、0x3F DW_SUCESS、0x40 TRANS_BEGIN、0x41/0x42/0x43 TRANS_IAPB/IAPT/IAPC_F、0x67 TRANS_FAIL、0x68 TRANS_SUCESS、0xA4 SUCESS、0xA8 FAIL。**注意：`OTA status` Monitor 字段是 `ota_flag` 目标位掩码，不是这个 `OTA_STA_*` 进度枚举。**
- 判定：四项全 0 待机 ok；任一位非 0 transient；同时有 OTA/IAP 错误打印（fail/error/timeout/ssl init fail）→ fail；`OVER` 不是错误；`send fail`（版本号下发失败）不作为 OTA 整包失败（解析器错误匹配已排除 `send fail`，仅统计 `ota_events`）；有 OTA 错误但最新标志为 0 → warn。

### 4.8 文件传输与文件 I/O（`task_monitor/trans_file.c/.h`、`common/file.c`、`ble_file/*`）

- `Monitor Task step: %d, code: %d` 来自 `file_send_task.step/code`（`trans_file.h`）：
  - step：0 NONE、1 BEGIN、2 TRANS、3 CRC、4 FN（完成）。
  - code：0 OK、1 SIZE、2 FLASH_ERASE、3 FLASH_WR、4 UPDATE（无需更新）、5 INDEX、6 BUSY、7 FORMAT、8 CHECK、0x10 REACK（重复应答）、0x11 SYS、0x12 TIMEOUT。
  - 文件类型 `FILE_TYPE_*`：0x01 PHOTE（哨兵图片）、0x02 VIDEO、0x06 DEVICE_MSG、0x0A EASTER_EGG_SKIN、0x0B EASTER_EGG_SKIN_RULE、0x10 EASTER_EGG_VOICE；格式 `FILE_FORMAT_*`：0 NONE、1 ZIP、2 GZ、3 BIN、4 RFS、5 OPUS。
- 调试打印（`MONI_DEBUG`，`trans_file.c`）：`Trans task: %s, ...`（L524/525）、`trans resend`（L626）、`Discard stale ACK, step: %d`（L669）、`Next segment waiting`（L675）、`eCode: %x, ack index: %x, size: %d`（L679）、`Step: %d, total: %d, already send: %d, index: %d`（L680）、`trans crc32: %x`（L750）、`Segment transmission completed. send: %d - %d`（L765）、`info: %d %d %d %d`（L793）、`total len : %d`（L131）、`Trans file info len: ...`（L170）、`file name: %s`（L182）、`write file: %d, pos: %d, crc32: %x`（L321）、`file size: %d, crc32: %x`（L334）、`need send ack`（L346）、`trans crc: %x, calc crc: %x`（L364）、`Ret: %d, resp_index: ...`（L393/406/430）、`Reack: %d, resp_index: %x, ack size: %d`（L415）、`error: %d, resp_index: %x, ack size: %d`（L418）、`Resume confirmed...`/`Resume full ack: %u, total: %u`（L722/735）。`error:` 仅过程历史，解析器记录 `file_errors`，不直接覆盖最新 Task step。
- `common/file.c`（`FILE_DEBUG_ENABLE 1`，前缀 `File `）：
  - `File fopen file: %s failed.`（L21/48/70/94/116）
  - `File fwrite file: %s failed, code: %d.`（L32）与 `File fwrite file: %s failed code: %d.`（L54/76）
  - `File fread file: %s failed code: %d.`（L100/122）
- BLE_FILE（`BLE_FILE_DEBUG` 默认关，前缀 `FILE_DEBUG_LOG `）：`ONE BLOCK CONTAIN %d packets.`、`had request...`、`----- BLE FILE TRANSFER CRC FAILED -----`、`----- BLE FILE TRANSFER CRC CORRECT -----`、`... UART TRANSMIT FILE FRAME ...`、`... BLE RESPONSE FILE FRAME ...`、`UARTCOMM TASK:%d`、`UART TX TASK:%d`、`DUAL CACHE TASK:%d`、`DUAL SEND TASK:%d`、`ble file malloc failed.`、`BT FILE QUEUE FULL!!`、`drop idx...`。
- 判定优先级（当前 `_mod_file`）：最新 Task step/code 存在时：code 非 0/0x10 且 (step≠0 或 code≠0) → fail；step=4,code=0 → ok（若同时有 fwrite/fread/File error/BLEFile 过程错误/历史 error → warn 并保留 `file_done:true`）；code=0x10 → transient；step=0,code=0 → ok（有历史错误或 pre_warn → warn）；step 1-3,code=0 → transient。无 Task step 但有错误线索（File error 调试/`fwrite/fread failed`/`FILE_DEBUG_LOG` 错误）→ fail；只有普通 BLE_FILE 或文件调试事件 → info；都无 → unknown。启动 `fopen` 失败只记录在 `prelude.fopen_failed_paths`（7 路径样例：`U:/dvr_memorymap`、`U:/heat_te_memorymap`、`U:/ble_speaker_memorymap`、`C:/tft_url`、`C:/imu_data`、`U:/third_part`、`U:/ecu_auth_data`），不直接判 fail。

### 4.9 IMU（`task_imu/imu_ReadData.c`）

- 直接 `ik_printf` 输出（无前缀，不受 `IMU_DEBUG` 开关影响）：
  - `***********acc_quiet GET!***********`（L280）
  - `************IMU alarm sent remain count: %d,vibration_flag:%d`（L244）
  - `Dynamic Calib: Accel=%.2f mg, Gyro=%.2f dps, Accel_SD=%.4f, Gyro_SD=%.4f, Static_Delay=%d`（L436，高频）
  - `Dynamic calibration done: offset=%f,%f,%f rps`（L473，注意是小写 calibration）
  - `*************read_install_angle************`（L530 附近）、`read_install_angle`/`read_vcu_install_angle`、`imu_result.write_angle_flag = 1 Install_Angle:%d,%d,%d` / `=0`、`Begin angle calibration...`、`Angle calibration finish: ...`、`imu timer start`（辅助）
  - `[LSM6DS] init start`、`[LSM6DS] chip ID: 0x71`、`[LSM6DS] Detected: LSM6DSV16BX`、`[LSM6DS] init: get_chip_type=3, LSM6DS_CHIP_NONE=0`（常量，不是故障）、`[LSM6DS] chip type set: B_IMUCHIP_TYPE=2`、`[LSM6DS] calling enable...`、`[LSM6DS] LSM6DSV16BX initialized`、`[LSM6DS] enable done`、`[LSM6DS] init done`、`CHIP type: 2`。
  - `ql_securedata_store(bd) success: %d ret: %d`、`ql_securedata_store(bd) fail: %d ret: %d`、`ql_securedata_read fail: %d ret: %d`（L649-745）。
- `IMU_DEBUG`（默认关，前缀 `IMU_DEBUG_LOG `）：`timeflag:%d,%4.2f,...` 高频调试（`imu_ReadData.c:216`）。
- `Monitor FILE: C:/imu_data, -1`（L535/739 `MONI_DEBUG("FILE: %s, %d", IMU_DATA_PATH, ret)`）仅是安装角读取文件返回值（-1 表示未读到/缺失），归为 IMU 辅助/启动线索，不判故障。
- 判定：IMU 任务创建失败 → fail；`imu_failures`（`ql_securedata_store/read fail` 等）→ warn；有 `Dynamic calibration done` 且伴随 sampling/acc_quiet/LSM6DS 初始化 → ok（`imu_calibrated:true`）；仅 Dynamic Calib/acc_quiet → transient；仅 LSM6DS 初始化 → info；无打印 → unknown。

### 4.10 三方外设绑定（`task_monitor/third_part.c`）

- 每轮 `part_bind_display()` 连续输出 10 行（槽位 0..9，行内无槽位号），每行：
  `state: %d, PartID: %x, valid: %d, Localkey: %s, ttr: %d`（L203-214）。
  - `state`：0 `PART_STATE_IDLE`、1 `PART_STATE_BUSY`；`valid`：0 `PART_VALID_DISABLE`、1 `PART_VALID_ENABLE`；错误/绑定码：`BIND_ERRORCODE_NOBIND=0x10`、`BIND_ERRORCODE_BINDED=0x11`；`PART_COMM_MASK`：DVR 0x1、FL_APL 0x2、HEAT_TE 0x4、BLE_SPEAKER 0x8、SPL 0x10、SFAL 0x20。
  - 空槽形态：`state: 0, PartID: 0, valid: 0, Localkey: <空>, ttr: 0`。
- 轮询请求：`Monitor Read dvr PN`/`Read dvr ver` 等（`function.c:3368-3421`），仅请求发起，不证明外设应答；`Monitor Read Log id: %d, step: %d, request no: %d`（`:4380/4473`）辅助。`tire bind len: %d`、`tire_alarm_len:...` 辅助。
- 判定：按 10 行一组快照（余数 `partial_slot_lines` 另计）：全空闲 → idle；存在 `state=1`（BUSY）或部分有效/绑定中 → transient；有有效绑定记录（`PartID!=0` 且 `valid=1` 或 `ttr>0`）且无 BUSY → ok；无行或不足 10 行没有任何完整快照 → unknown。全 0 不判故障也不代表外设正常。

### 4.11 语音/音效（`task_monitor/voice_upd.c`）

- `Monitor Voices match: %d, %d, %d, %d`（L300：`onValue, offValue, onCount, offCount`），旧固件样例全 0。
- `Monitor RULES dis: ... set: ...`（L447）、`Voices tft crc32: ...`（L340）、`voiceInfo_crc32_valid: ...`（L802/821）、`voiceSend_recv: %d`（L618）、`parse_index_from_url: %d`（L678）、`parse_type_from_url: opus/-1/0/wav`（L691-706）、`xxxcount: %d, voice_step: %d, voice_code: %d, index: %d`（L739）、`Voice file len: %d`（L945）、`VOICESEND_STEP_START: %d - len: %d`（L984）、`VOICESEND_STEP_SEND: %d - %d, index: %d, checkSum: %x`（L1014）、`VOICESEND_STEP_SEND. step: %d, code: %d`（L174）、`VOICESEND_STEP_FN`、`VOICESEND_CODE_TIMEOUT`（L158）、`Voice trans send start failed`（L144）、`ACC on, abort voice file transfer, step: %d`（L115）。
- 判定：有 `VOICESEND_CODE_TIMEOUT`/发送失败等错误 → fail；有正常 Voices match/发送事件 → info；无打印 → unknown。`Voices match` 计数仅辅助，不判故障。

## 5. 关键误判速查

| 现象 | 正确理解 |
|---|---|
| `Volt: 409` | 4.09V（原始 0.01V）；不是 40.9V/409V |
| `Bat: 100` | SOC 100%，不是 mV |
| `mqtt: 1` + `Return code ... is 4` | REGISTER 尝试连接，CONNACK RC4（认证/配置类）失败；蜂窝硬件不直接判坏 |
| `mqtt server connect successfully` | 仅 TCP 连接成功，不是 MQTT CONNECTED(3) |
| `MQTT_STATE_CLOSED register successfully` | 仅注网注册成功，仍非 CONNECTED |
| `gnss: 1` / `Ignore GNSS` / `GNSS_FLAG: 1` / `Monitor CSQ/SIG` | 搜星/调试/开关状态，非定位成功 |
| `gnss: 2` 但没有 `LOC_GNSS_FIX` 明细 | 打印缺失/片段，判 warn，不直接 ok |
| `gnss_uart_init ret:-2` | 语义未确认、常与 ret 0 并存，不单独判失败 |
| `BLE: 2` | 蓝牙任务已开启，不是已连接 |
| `conn st 0x10` | `STATE_LE_AVD_GOING` 广播/发现流程，不是连接 |
| `auth[0]`, `unlock_en 0`, `crypt st 0`, RSSI 0 | 未连接/未使能时的正常组合，不是认证失败 |
| `bt_reboot reason: 06` | BT 模块复位记录，不是 ECU 重启；原因待版本确认 |
| `ver: 0766` | 样例固件版本与仓库 0x0767 差异，不是故障 |
| `BMS2.0: 0` | 非 BMS2.0 模式/默认，不是故障 |
| `SOCREAD step: ONE..Six` | 轮询顺序，不证明 BMS 通信/电池正常 |
| 胎压 `mac=0 scan=0 status=0 temp=0x2828` | 未绑定默认值，不是传感器故障 |
| 三方全 `state:0 PartID:0 valid:0` | 空闲/未配置，不是成功；`Monitor Read ...` 只是请求 |
| `OTA status: 0x10` | 是 `ota_flag` 的 ECU 目标位，不是进度值 16 |
| `OTA <-- //OTA DIS OVER` | 结束提示，不是错误；`send fail` 是版本号下发失败 |
| `File fopen file: ... failed` | 启动配置读取失败并回退默认，不直接判 FS 故障 |
| `File fwrite/fread ... failed` | 文件读写错误，关注（warn/过程错误线索） |
| `FILE_DEBUG_LOG ` | `BLE_FILE_DEBUG` 前缀，不是 `File `；默认关 |
| `LSM6DS_CHIP_NONE=0` | 常量打印，不是故障/空芯片 |
| 重复 `[LSM6DS] init start/initialized` | 不直接判 ECU 重启 |
| `Dynamic Calib:` 高频打印 | 正常校准过程，无 `done` 时 transient |
| `uartComm: 1` / `_5AA5 Receive` | 任务开启/收到帧，不是外设应答 |
| `Voices match: 0, 0, 0, 0` | 仅匹配计数，不是故障 |
| `Monitor: 0 0` | DVR 调试头状态，不是错误 |
| `CC1161W` 等 | 日志尾噪声，进 `noise`；不臆测 |
| 长断层 + 尾部 `ecu_mode: 8` | 先怀疑抓包/CDC 暂停/省电休眠，不直接判 ECU 故障 |
| OTA/IAP/GNSS/COMM/LOG/LCC/ODM/IMU/BLE_FILE DEBUG 无输出 | 默认关闭所致，不代表模块无流程/正常 |

## 6. 样例基线（当前解析器结果）

### 6.1 cdctest.txt（gb18030，2396 行，29 Monitor 块，2026-12-12 19:43:52.337–19:44:24.397，时长 32.06s）

- 编码 `gb18030`（含首启乱码），`valid_print_count=1202`，空行 1223，无时间戳 1。
- summary：`ok=6, fail=1, transient=1, warn=1, unknown=2, idle=2`。
- 模块：
  - ecu ok `ECU_MODE_FAST(4)`；
  - power ok `PWR=1 ACC=0 CHGing=0 CHGDone=1 OCB=0 4VOUT=0`，Bat 94–100%，Volt raw 405–416（4.05–4.16V），samples 29；
  - **mqtt fail**：`mqtt=1`（REGISTER），CONNACK RC4×2、`connect failed`×2、`server_register_failed`×2、`register_success`×1、TCP success×2，NTP callback 成功 2，未到 CONNECTED；
  - gnss transient：`gnss_state=1, fix=false`，`open_success=1`，Ignore GNSS 45，gnss_uart ret `{0:1, -2:2}`，无 `LOC_GNSS_FIX`；
  - bt warn：Task BLE=0 全程，无 BT auth / bt_reboot；
  - uart ok：`uartComm=1`，`_5AA5 Receive` 4（cmd 4×4），COMM 事件 0；
  - bms unknown：BMS2.0=0，BOOL=0x0416 [NETCON,POWER,TIME,P]，NB_INF_BOOL=0x802 [LOCK,ACT]，URL=12，SOCREAD 完整 ONE→TWO→TREE→Four→Five→Six，bms_moni_way 0，ala_bms_report_limit=1，poll=12/17；
  - tire idle：57 快照，bt=1/mac=0/scan=0/status=0000/RTpress=0000/temp=2828/COUNT=0000；
  - ota ok：29 块全 0；
  - file_transfer ok：29 条 Task step=0/code=0，无 fwrite/fread 失败；
  - imu ok：`Dynamic calibration done` 1 次 offset=(0.000276,-0.002357,-0.002007) @19:44:09:335，Dynamic Calib 282，acc_quiet 2，LSM6DS init start 2/initialized 2（`Detected: LSM6DSV16BX`）；
  - third_party idle：140 行/14 快照全空槽，poll 14；
  - voice unknown：无 Voices match / VOICESEND。
- prelude：fopen 失败 7 路径 8 行（`U:/dvr_memorymap`、`U:/heat_te_memorymap`、`U:/ble_speaker_memorymap`、`C:/tft_url`、`C:/imu_data`×2、`U:/third_part`、`U:/ecu_auth_data`）；fwrite/fread 0；hexdump 30；gnss raw 片段 45；startup read_install_angle 2；`misc_counts` 空；无开关命令。
- debug 计数：Monitor 521、MQTT 25、_5AA5 4、LOC 46、File 8、DynamicCalib/IMU raw 285、Bracket logs 38（ik_gnss_task 31、gnss_uart_init 3、ik_read_file_size 1、handle_get_ver_event 2、handle_fw_update_event 1）；BT/BLE/IOV/GNSS/OTA/IAP/COMM/LOG/LCC/ODM/IMU/BLEFile 为 0。`seen_in_log` 仅 Monitor/MQTT/_5AA5/LOC/File/DynamicCalib/Bracket 为 true。
- unknown=0，noise=4（含 CC1161W）。

### 6.2 cdctest1.txt（utf-8，6017 行，84 Monitor 块，20:29:10.575–20:49:17.715，UTC？2026-12-12）

- 时长 1207.14s（约 20.12min），中间断层约 18.66min（20:30:37.489 → 20:49:17.310）。
- summary：`ok=5, fail=1, transient=2, warn=1, unknown=2, idle=2`。
- 模块：
  - ecu transient：`ecu_mode=8`（PWRSAVE，尾部；RTSTATE_BOOL2 bit0=1），提示抓包尾部/省电期间 CDC 可能停输出；
  - power ok：PWR=1，Bat 94–100%，Volt raw 405–418（4.05–4.18V），samples 84；
  - **mqtt fail**：`mqtt=1`，CONNACK RC4×5、connect_failed×4、server_register_failed×5、register_success×3、TCP success×5，未到 CONNECTED；
  - gnss transient：`gnss_state=1, fix=false`；
  - bt warn：BLE=0 全程；
  - uart ok：`_5AA5 Receive` 9（cmd 4）；
  - bms unknown：BMS2.0=0，ECU_BOOL 0x0414/0x0416/0x0406，NB=0x802，URL=12，SOCREAD 完整，acc off poll 10，ala_bms_report_limit 2；
  - tire idle：190 快照；
  - ota ok：84 块全 0，无 OTA/IAP 事件；
  - file_transfer ok：84 条全 0/0；
  - imu ok：done=1 offset=(0.000649,-0.003677,-0.002420) @20:29:25.019，Dynamic Calib 282，acc_quiet 8，LSM6DS init 0；
  - third_party idle：390 行/39 快照，poll 30；
  - voice unknown。
- prelude：fopen 0；hexdump 84；gnss raw 片段 177；NTP 成功 3。
- debug 计数：Monitor 1599、MQTT 73、_5AA5 9、LOC 180、DynamicCalib/IMU raw 291、Bracket bands 104；unknown=0，noise=2。

### 6.3 sleepcdc9.txt（utf-8，6688 行，78 块，2026-12-08 15:27:05.740–15:27:47.548，时长 41.81s）

- summary：`ok=8, warn=1, unknown=1, idle=2, info=1`。
- 模块：
  - ecu ok `ECU_MODE_FAST(4)`；power ok `PWR=1 ACC=1`，Bat 95–100%，Volt raw 406–416，samples 78；
  - **mqtt ok**：`mqtt=3` CONNECTED，`publish` 成功 26，MQTT `ret` 78 条全 0，connect_manage 8；
  - **gnss ok**：`gnss_state=2, fix=true`，`LOC_GNSS_FIX` 26 条，最新 `Fix:3 sig:1 lat 23.0253545 lon 113.2412248 H 55.7 D 289.992 Sate use 32 gp12 gb16 HDOP 0.423`，Ignore GNSS 150，gnss_uart ret `{0:2, -2:2}`；
  - **bt warn**：`BLE:2`（OPENED），BT auth 80 条 `conn st=0x10`（LE_AVD_GOING 广播/发现中，非已连接）、`crypt=0`、`unlock_en=0`、`auth[0]/unlock_allowed=false`、RSSI 全 0、`user_index=0`、`ver=0766`，`bt_reboot` reason 06×2（同一时刻 15:27:12:758）；无连接位、无 BLE 前缀事件；
  - uart ok：`uartComm=1`，`_5AA5 RX` 0，COMM 事件 0；
  - bms unknown：BMS2.0=0，ECU_BOOL 0x045e/0x047e，NB_INF_BOOL=0x0，URL=11，SOCREAD 完整，bms_moni_way 0，powerUp_commit_flag 2，package_bms_info 2，ala limit 0；
  - tire idle：156 快照，bt=1/mac=0/scan=0/status=0/temp=2828；
  - ota ok：78 块全 0；
  - file_transfer ok：78 条 step0/code0；
  - imu ok：done=2，最新 offset=(0.001081,0.003905,-0.006171) @15:27:14:286，Dynamic Calib 510，acc_quiet 6；无 LSM6DS 行；
  - third_party idle：340 行/34 快照全空槽，poll 38；
  - voice info：`Voices match` 78 次全 `(0,0,0,0)`，无 VOICESEND。
- prelude：`mqtt_bts_event_report_count` 8，`transfer_len_count` 4，hexdump 82，gnss raw 片段 150，BT auth ver 0766；OTA/IAP/COMM DEBUG 前缀无。
- debug 计数：Monitor 1548、MQTT 112、BT 84、IOV 2、LOC 238、DynamicCalib/IMU raw 518、Bracket 90；unknown=0，noise=4。

### 6.4 BT1208.txt（utf-8，3344 行，39 块，同 15:27 时间段子集）

- summary 同 sleepcdc9：`ok=8, warn=1, unknown=1, idle=2, info=1`。
- mqtt ok state=3（publish 13/ret 39 全 0/connect_manage 4）；gnss ok fix（`LOC_GNSS_FIX` 13，gnss_uart ret `{0:1, -2:1}`）；**bt warn**（BLE:2，BT auth 40 条 conn 0x10，bt_reboot reason 06×1）；power ok、ecu ok；uart ok；bms unknown（NB_INF_BOOL=0x0，URL=11）；tire idle（78 快照）；file_transfer ok（39 条全 0/0）；ota ok（39 块全 0）；imu ok（done=1 offset=(0.001081,0.003905,-0.006171)，Dynamic Calib 255，acc_quiet 3）；third_party idle（170 行/17 快照，poll 19）；voice info（Voices match 39）。
- prelude：mqtt_bts_event_report_count 4，transfer_len_count 2，hexdump 41，gnss raw 片段 75。
- debug 计数：Monitor 774、MQTT 56、BT 42、IOV 1、LOC 119、DynamicCalib/IMU raw 259、Bracket 45；unknown=0，noise=2。

## 7. 解析器扩展建议

1. 新打印先抓原始行（保留主机时间戳/换行/粘连线），确认属于哪条通道/源码宏、默认开关状态。
2. 在 `Analyzer._feed_*` 中增加匹配并保存 `{ts,line,text/指标,ev}`；若为新前缀，更新 `SEGMENT_START_MARKERS`、`_classify_simple`、`_feed` 分派；若是粘连的新模式，更新 `_split_dvr_remainder` / `_split_simple`。
3. 在 `_mod_*` 中给出 `level`（只用 ok/info/transient/warn/fail/idle/unknown）、`status`（短结论）、`detail`（数据+解释）、`evidence`（时间/行号/原文）、`metrics`（给报告/JSON）、`notes`（误判提示）、`facts`（供 `--expect`）。同步更新 `LEVEL_CN` 或 `EXPECT_HELP`（如需新别名）。
4. 新通道加入 `_debug_channels()` 表；新启动/开关线索加入 `_prelude_info()`；需要时间线的加入 `build_extra_timeline()`。
5. 添加合成/真实样例回归到 `tests/test_cdc_status.py`，运行 `python -m unittest discover -s "D:\sdk\QDM562EA\.github\skills\qdm562-cdc-status\tests" -v`。
6. 注意固件版本差异：样例 `ver:0766` 与仓库 `0x0767`；若固件改了格式，需同时兼容旧/新格式（如 `File fwrite` 逗号有/无）。
