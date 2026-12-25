# 案例：QDM562 第1903轮「连接不成功」— 配对窗口过期致 ACL 被拒（QDM562EA-381）

## 日志

| 文件 | 大小 | 角色 |
|:---|:---|:---|
| `run_20261221_210032_第1903轮.log` | 13KB | 脚本日志（该轮片段，10:11:57~10:26:28） |
| `CDC_20261221_143636_19.log` | 2.9MB | 设备 CDC 打印（10:06:46~10:30:07，事故在 10:23 段） |
| `hci_20261221_205833_001.pcapng` | 41.8MB | 手机侧 HCI 抓包（覆盖 10:22~10:23） |
| `20261222_101901.btt` | 213MB | 空口包 Ellisys Trace File（10:19:01~10:42:53，含事故段） |
| `Log 2026-12-21 14;37;14_File50/51.icl` + `.ild` | 2×~240MB | 模组 CAT 日志（File50 09:54~10:19，File51 10:19~10:41） |

设备：QDM562 EA，ECU APP **V768（0x0768）**，固件 `LTE01R07A05_BT_C_SDK_A_SDK_QDM562CNAK_01.001.01.001_768`（分支 EC616，平台 CRANELRH / CHIP_ID 0x1605）；手机 iPhone。

## 现象

第 1903 轮（场景 keep_bt：保留蓝牙配对，只回 App 关闭再开启感应解锁）判 **FAIL**，`device_fails = ["系统弹窗「连接不成功」"]`。
开启感应解锁进到「蓝牙配对步骤页」后在系统设置蓝牙列表点「🛵九号电动0009」→ iOS 弹「连接不成功」；重试点击 3 次无效后回 App 重新触发广播，第 2 次尝试连上并开启成功，但按规则本轮仍判 FAIL。

## 跨层时间线（核心）

| 时间 | 层 | 证据 |
|:---|:---|:---|
| 10:13:42.589 | CDC | `bts_start_pairing, os_type[2], user_index[0]`（App 下发 5AA5 `cmd 6f index 2` → `op_bt_unlock_eanble enable[1]` → 开始配对窗口） |
| 10:13:43 | 脚本 | 到达蓝牙配对步骤页，打开设置 → 蓝牙；随后 **WDA 取页面 source 异常**：等 305.6s（10:15:26→10:20:51）后又 invalid session 等 122.1s（→10:23:05） |
| 10:23:08.9 | 脚本 | 终于看到蓝牙页，发现设备并点击（第 1/3 次） |
| 10:23:09.749 | CDC | `handle ACL connection: handle 0080`（手机发起连接） |
| 10:23:09.751 | CDC | **`pair timeout, not allow to create acl`** → 10:23:09.895 `ACL disconnect reason 0x0016`（本端主动断开） |
| 10:23:09.535→09.701 | HCI | 手机 `Connect Complete`（status 0，对端 20:29:b9:f0:b2:c9）→ 0.166s 后 `Disconnect Complete`（reason **0x13** 远端终止） |
| 10:23:12.3~10:23:34.2 | CDC/HCI | 同上再重复 **7 次**（共 8 次：10:23:09/12/13/16/17/20/21/34；HCI 侧 8 次 Connect→Disconnect，逐条对齐）—— 对应脚本点击重试 3 次 |
| 10:23:37.324 | CDC | App 重发 5AA5 `cmd 6f` → `op_bt_unlock_eanble enable[1]` → **`bts_start_pairing`（第二次）** |
| 10:23:47.030 | CDC | `handle ACL connection: handle 0080`（这次不再 pair timeout） |
| 10:23:47.885 / 48.640 | CDC | `handle hid connect msg: result[0x00]` → `unlock result[3]`（解锁成功） |

交叉验证：第 2723 轮（16:17:42 起）同模板——16:19:29 到配对页 → WDA 卡 366.5s + 244.4s（≈10min）→ 16:33:51 点设备 → 16:33:59「连接不成功」；16:34:38 重新触发配对 → 16:34:42 点 → 16:34:49 直接连上。

## 分层结论

1. **脚本层**：FAIL 的现象时间（10:23:18 弹窗）落在 10:23:09 开始点设备的窗口内；该轮因 WDA 会话恢复卡了 ~9.5 分钟（`取页面 source` 异常 + invalid session id），导致从「开始配对」（10:13:42）到「点设备」（10:23:08）间隔 **567 秒**。第 2723 轮同因（间隔 ~870 秒）。
2. **设备 CDC 层**：设备对 8 次 ACL 连接都回 `pair timeout, not allow to create acl` 并立刻 `ACL disconnect reason 0x0016`（本端主动断）。第二次 `bts_start_pairing` 后 10 秒内 ACL 正常建立、HID 连接 `result[0x00]`、解锁成功。**说明设备蓝牙协议栈/射频/App 均正常，拒绝原因是「配对窗口过期」。**
3. **HCI 层**：手机侧 8 次 `Connect Complete(status 0)` 说明链路每次都建起来了，随后 `Disconnect Complete(reason 0x13)`（远端终止）与 CDC 的 `reason 0x0016` 是同一事件的两个视角。**排除手机蓝牙控制器/HCI 侧问题。**
4. **模组 CAT / 空口 .btt**：待补（CAT 需与 V768 匹配的 `DBG/KERNEL_MDB.txt`；.btt 需 Ellisys 工具打开）。按现有 CDC+HCI 证据已足以锁定方向。

## 已证实 / 已排除 / 待确认

- **已证实**：ECU 配对窗口过期时（距 `bts_start_pairing` 约 9~10 分钟）收到 ACL 请求 → 打 `pair timeout, not allow to create acl` → 主动断 ACL（0x0016）；重新 `bts_start_pairing` 后 10s 内可正常连接（两轮同模板）。
- **已排除**：手机侧蓝牙控制器问题（HCI 每次都能 Connect Complete）；ECU 射频/连接能力问题（配对窗口有效时立即连上）；App 开启流程问题（重触发后成功）。
- **待确认**：配对窗口的超时阈值（代码常量，未直接读到；由 567s/870s 被拒可推 < 567s）；CAT/空口层是否有额外异常（待解码确认）。
- **改进方向（供提单参考）**：APP 侧配对请求的重试/超时提示；ECU 侧 `pair timeout` 的提示语义（对端只看到「连接不成功」）；脚本侧 WDA 僵死会让配对步骤空等 10 分钟，可考虑在长等待后重新走配对请求。

## 本次做法与工具的对应

| 做法 | 手段 |
|:---|:---|
| 定位 FAIL 轮次与时间窗 | 脚本日志（`run_summary.py` / 逐轮日志） |
| 截取窗口内 CDC 行 | `window_patterns.py --from/--to` 或按时间过滤后的原始行 |
| CDC 判状态 | `qdm562-cdc-status` skill（BT auth / conn st 位） |
| 手机 HCI | `tshark -r x.pcapng -Y "bthci_evt.code == 0x03 \|\| bthci_evt.code == 0x05" -T fields -e frame.time -e bthci_evt.connection_handle -e bthci_evt.status -e bthci_evt.reason` |
| 模组 CAT | CATStudio 打开 `.icl`（需要固件包 DBG 的 `KERNEL_MDB.txt`） |
| 空口 .btt | Ellisys Bluetooth Analyzer（`*.btt` 非 pcap，tshark 读不了） |
