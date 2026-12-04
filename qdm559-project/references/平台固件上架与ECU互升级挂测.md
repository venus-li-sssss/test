# 九号平台固件上架 + ECU 互升级挂测（QDM559 实测记录）

> 适用：QDM559 整车中控板 ECU（STM32G0B0）用九号 OTA 平台做 `0244 ↔ 0245` 自动交替压力测试。
> 全部数据来自 2026-12-02 本机实测（设备 sn `48DGZ2602J0022`、IMEI `862708046065376`）。

## 0. 一条命令就能跑起来

```powershell
# 1) 隧道（没有就起；OpenSSH 7.7 的 askpass 用不了，用 paramiko 版）
Test-NetConnection 127.0.0.1 -Port 1080 -InformationLevel Quiet
Start-Process python.exe -ArgumentList "socks_tunnel.py","--listen","127.0.0.1:1080" -WorkingDirectory <559_upgrade> -WindowStyle Hidden

# 2) 独立 CMD 窗口跑挂测（console-run skill）
python <console-run>\scripts\console_run.py --title "QDM559 ECU 0244-0245 挂测" --log-dir <559_upgrade> -- python QDM551平台IOT升级压力_V21.py

# 3) 看状态：一次读完就退出，不要轮询
python <559_upgrade>\status.py            # 进程 + 脚本日志尾 + RTT 关键行
python <559_upgrade>\status.py --platform # 再加平台任务（需隧道）
```

## 1. 固件上架：平台接口与踩坑链

**首选 `ninebot-project` 的 `add` 命令**，下面这些坑它都替你处理了：

```powershell
python <ninebot-project>\scripts\ninebot_ota.py add --file V0.2.4.4.bin `
  --model kBwCVBq4,K21101 --part-code Z0DK --version 0244 `
  --desc "移远内部固件，请勿升级！！！" --desc-en "QDM559 ECU 0244"
```

### 1.1 为什么文件名是 `V0.2.4.4.bin`

平台**从上传文件名推断固件版本**，`firmware-info` 里 `file_version` 为 `null` 时 `add-firmware-new` 直接
`4025 固件版本(0244)与文件版本(null)不一致`。裸名实测全部失败：

| 上传名 | 结果 |
|---|---|
| `SteelDustApp_ota.bin` / `QDM559_ECU_0244.bin` / `0244_SteelDustApp_ota.bin` | file_version=null → 4025 |
| **`V0.2.4.4.bin`** | 解析 `0244` → `resultCode 1000` 成功 |
| **`V0.2.4.5.bin`** | 解析 `0245` → 成功 |

### 1.2 自建脚本时撞过的 4 连坑（顺序即踩坑顺序）

1. 空 body 只报 5 个必填：`status / description / md5_verify_code / firmware_version / file_id`；
   带 `"relate_version": []` → `JSON parse error`（该字段不吃空数组）→ **整个字段省略**。
2. 缺 `productVehicleModelStringList` → `1001 服务器异常`（服务端 NPE）；补 `[["kBwCVBq4","K21101"]]` 才进业务校验。
3. 只给 `vehicle_model_codes: ["K21101"]` 不够，还要对象数组
   `[{"vehicle_model_code":"K21101","product_key":"kBwCVBq4",...}]`。
4. `s3-upload` 的 multipart **必须带** `product_key / firmware_type / firmware_version / vehicle_model_codes / id`
   表单字段，否则文件版本解析不出来。

### 1.3 成功记录（可直接照抄字段）

| 项 | 0244 | 0245 |
|---|---|---|
| 上传名 | `V0.2.4.4.bin` | `V0.2.4.5.bin` |
| file_id | **137351** | **137352** |
| md5 | `ED55166A3AA59EDF0276DD26A51F285C` | `A19EC9F66A4A3E978D225BC0231D306A` |
| 大小 | 265,504 B | 265,536 B |

公共字段：`product_key=kBwCVBq4`、`firmware_type=ECU`、`firmware_level=1`（测试版）、`encrypt_1=2`、
`status="1"`、`part_code=["Z17H","Z0DK","Z17G"]`、`open_diff=0`、`is_milestone=0`、车型只挂 `K21101`。
既有模板记录：`id=38799`（ECU 0243，file_id 121501）、`id=38795`（ECU 0242，file_id 121495）。

上架后回查（能选到即成功）：
`GET /service/iot-ota-console-api/hardware/firmware/firmware-version-select?product_key=kBwCVBq4&firmware_type=ECU`

## 2. device.yaml 逐项（0244↔0245）

```yaml
device_imei: "862708046065376"
is_vpn: False
ota_type: Plateform          # 脚本里就是这个拼写
fota_combination: 1
fota_group_list: [[ECU]]
fota_version_dict:
  ECU: {version_a: "0244", version_b: "0245"}
verify_initial_version: True
first_upgrade_version: A
wait_time: 60
fota_part_timeout: {ECU: 600}
check_version_flag: True
is_updata_task_id: False
fail_stop_flag: False
```

- **必须在脚本所在目录启动**：`yaml_import()` 用相对路径 `device.yaml`，并把所有键 `globals().update()`。
- `ex_version_list` 自动构造 `0244→0245` 与 `0245→0244` 两条，`run()` 每轮滚动，不用改 yaml。
- `is_updata_task_id`：注释写"国内 False、国外 True"，本机海外美洲版实测 **False 可跑通**，沿用。

## 3. 脚本逆向结论（`QDM551平台IOT升级压力_V21.py`，约 12,916 行）

| 位置 | 内容 |
|---|---|
| 321–332 | `yaml_import()`：读 `device.yaml` 灌 `globals()` |
| 7639 | `fota_download`：拼 `auto-group-send`，字段 `partType/otaTargetVersion/otaCurrentVersion/buttonDisplay` |
| 7755 | `fota_status_in_time`：读升级状态/进度 |
| 7811 | `get-upgrade-history`（`upgrade_status` 0 进行中 / 1 成功 / 2 失败 / "" 全部） |
| 7843 | `get-ota-code-list?otaTaskResultId=` |
| 8013 | `fota_disfota_api` → `fore-close-device-ota-task`，body `{"sn":...,"ota_task_result_id":N}` |
| 12915 | `__main__`：`while True: E.one_operation()`，**无限循环、无轮数参数** |

**死代码（别指望它）**：`set_fota_package` 未定义、`fota_package` 裸全局不存在 → 单件/旧组合路径是坏的；
实际生效路径是 `ota_type=="Plateform" and fota_combination==1` → `process_normal_fota(FOTA_LIST)`。

脚本自带 logger，输出 `debug_YYYY-MM-DD_HH-MM-SS.log`；`console_run.py` 另有一份 Tee 日志（UTF-16）。

## 4. 三条红线

1. **升级进行中不要杀脚本、不要重复下发**。
   - 杀进程 → 平台判"数据流上报，任务被终止"（任务 45407968）。
   - 紧接着再发 → `处理中，请勿重发` / `OTA远程失败`（任务 45407978）。
2. **下发前查 `upgrade_status=0`，列表为空才发**；残留任务用 `fore-close-device-ota-task` 收掉。
3. **依赖用占位模块**：pip 在本机不可用（pip 26.3 + urllib3 1.26.20 → `PoolKey.__new__() got an unexpected
   keyword argument 'key_proxy_ssl_context'`）。只缺 `pytest` 和 `zlgcan`，`_stubs\` 放空模块 +
   `PYTHONPATH` 即可；占位模块**必须有 `__all__`**（`from x import *` 会遍历它）。

## 5. 挂测实绩（2026-12-02，双向闭环）

| 时间 | 事件 |
|---|---|
| 17:45:22 | RTT `ECU version: 0x0245`（run 1 成功，平台“版本号验证通过”） |
| 17:49:15 | RTT `ECU version: 0x0244`（run 2） |
| 18:00:53 | `0x0245`，`g_OTA_MD5 = A1 9E C9 F6 …`（= 0245 包 md5） |
| 18:04:44 | `0x0244`，`g_OTA_MD5 = ED 55 16 6A …`（= 0244 包 md5） |

平台 `get-upgrade-history` 对应 17:52:28 / 17:56:20 / 18:00:13 / 18:04:04 四条 `upgrade_status=1`。
→ 两个方向、下发/校验链路都通；RTT 与平台双向印证，是这条链路的验收方式。

## 6. status.py（为什么要有它）

`status.py` 是本项目专用的**秒查**脚本：单次执行即退出（<5s），日志从文件尾部 seek 读固定字节，
Tee 日志自动按 UTF-16LE 解析，`--platform` 才联网查平台。

**反例（用户明确要求改掉）**：`Start-Sleep 60` + 循环整读 RTT 日志 / `Select-String` 全文件扫描 ——
日志越大越慢，还会被前台超时挪到后台，表现成"AI 一直卡着不动"。要持续观察就**重复调用 `status.py`**，
不要在一条命令里等。

## 7. 新车型追加关联（2026-12-04，K21104 / 868244083368683）

背景：同两个包换到**新车型**上跑，平台"可关联版本"里选不到 0244/0245 —— 因为固件记录只挂了老车型 `K21101`（漏挂）。

| 项 | 值 |
|---|---|
| 车型 code | `K21104`（赛格威越野电摩 Xaber 300 欧洲版-1，carModel `SGW8000DGY-E`） |
| 设备 | IMEI `868244083368683`、SN `48DJZ2646J0011`、VIN `LTUY36WL7T1000112`、productKey `kBwCVBq4`、ECU PN `Z17GAVN26LBD0019` |
| 固件记录 | 0244 = id `40639` / file_id `137351` / `V0.2.4.4.bin`；0245 = id `40640` / file_id `137352` / `V0.2.4.5.bin` |
| part_code | `Z17H,Z0DK,Z17G`（两个包相同） |

做法（**追加，不是替换**，保留原 `K21101`）：

```powershell
python ninebot_ota.py replace --id 40639 --add-model "kBwCVBq4,K21104" --dry-run   # 先核对 payload
python ninebot_ota.py replace --id 40639 --add-model "kBwCVBq4,K21104"             # 返回 edit-firmware-new 1000 成功
python ninebot_ota.py replace --id 40640 --add-model "kBwCVBq4,K21104"
```

- 对照：兄弟包 0242（id 38795）/ 0243（id 38799）本来就有 `K21101|K21104|K21105`，说明 0244/0245 属于漏挂而不是平台限制。
- 验收：`query --vehicle-model-code K21104 --type ECU` 能列出 0242/0243/0244/0245；`firmware-relate-versions "kBwCVBq4,K21104" --version 0244` 结果里含 0244。
- 实机：`upgrade 868244083368683 0245`（任务 `45412266`）、`rollback 868244083368683 0244`（任务 `45412268`）都 `upgrade_status=1`，设备最终停在 0245。

> **CLI 的 `upgrade` / `rollback` 会一直打"任务尚未生成"**，那不是失败，是 helper 轮询历史接口拿不到；
> 判据只看 `get-upgrade-history` 的 `upgrade_status` + `query-device` 的设备版本。

