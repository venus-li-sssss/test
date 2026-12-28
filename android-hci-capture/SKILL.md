---
name: android-hci-capture
description: 安卓（Android）手机蓝牙 HCI 抓包（btsnoop 日志）。触发词：安卓抓 HCI、Android 蓝牙抓包、btsnoop、蓝牙 HCI 信息收集日志、安卓蓝牙日志、手机侧蓝牙报文、无 root 抓 HCI、感应解锁压测安卓抓包、小米蓝牙日志。输入：一台已连 ADB 的安卓机（可不 root）→ 输出：Wireshark/tshark 能直接打开的 btsnoop_hci.log（可选再转 pcapng）+ 一份「开关有没有开、日志在哪、能不能读」的状态体检。含与 iOS btlogger 的对照、格式解析依据、已知坑。
---

# 安卓蓝牙 HCI 抓取（btsnoop）

## 0. 一句话结论

**Android 没有 iOS `btlogger` 那样的实时 HCI 流。** 非 root 的唯一路子是系统内置的
「启用蓝牙 HCI 信息收集日志」，它把 HCI 写成 **btsnoop 格式**文件；PC 侧要做的只是
「确认开关状态 → 触发/找到导出 → 拉回来 → 分析」。开关本身必须在手机上点一次（`adb` 改不了）。

## 1. 实测环境

2026-12-28 在压测机上实测：

| 项 | 值 |
|---|---|
| 手机 | Xiaomi `23127PN0CC`（HyperOS）、Android 16 / SDK 36、`ro.build.type=user`、`ro.debuggable=0`、未 root |
| ADB | `D:\adb_fastboot\adb.exe`（1.0.41 / 29.0.6） |
| PC 分析工具 | Wireshark 3.4.7：`C:\Program Files\Wireshark\tshark.exe` / `editcap.exe` / `capinfos.exe` |
| iOS 侧参照实现 | `D:\QDM562\QDM562_感应解锁压测\感应解锁压力_V03\HCI抓取\hci_capture.py`（btlogger 流式 pcapng + 200MB 分段 + 断线重连） |

### 1.1 已证实（本机 adb 只读查询 / 本地反编译 / 脚本自测）

| # | 事实 | 证据 |
|---|---|---|
| 1 | adb shell（uid 2000）**读不到** `/data/misc/bluetooth/logs` | `ls: Permission denied` |
| 2 | **开不了** snoop：`adb shell setprop persist.bluetooth.btsnooplogmode …` 被 SELinux 拒（rc=1，`Failed to set property`） | 实测；所以「纯 adb 全自动开启」这条路在 user 版上不通 |
| 3 | 开发者选项里仍有该开关，且它写的是 sysprop | `Settings.apk`：`res/xml/development_settings.xml` 有 `bt_hci_snoop_log`；`BluetoothSnoopLogPreferenceController` + 常量 `BLUETOOTH_BTSNOOP_LOG_MODE_PROPERTY = "persist.bluetooth.btsnooplogmode"`、`BluetoothProperties$snoop_log_mode_values` |
| 4 | 现在有没有开，可以纯读判断 | `dumpsys bluetooth_manager` → `sSnoopLogSettingAtEnable = EMPTY`（未开）。字段名说明该值是在**蓝牙 enable 时**被读取的 |
| 5 | **小米定制：有免 root 的导出目标** | `com.android.bluetooth` 的 `AdapterService.dump()` 里带常量 `/sdcard/btsnoop_hci.log`、`/sdcard/MIUI/debug_log/common/com.android.bluetooth/btsnoop_hci.log`、`BTSNOOP_LOG_DEST/SOURCE`，并有 `dump btsnoop_hci.log error!`；机上 `/sdcard/MIUI/debug_log/common/com.android.bluetooth/` 目录已存在（当前空） |
| 6 | btsnoop 格式解析（纯 Python，不依赖 Wireshark） | 文件头 `btsnoop\0` + `u32BE version=1` + `u32BE datalink`；每条记录 24 字节头（orig_len / incl_len / flags / failures / timestamp 均大端，timestamp 是「自 0000-01-01 的微秒」，减 `0x00E03AB44A623800` 得 unix）；payload = **1 字节 H4 类型 + HCI 报文**；`flags` bit0=方向（1=收到）、bit1=命令/事件 vs 数据 |
| 7 | `datalink` 必须是 **1002** | 写成 100 时 tshark 直接报 `btsnoop: datalink type 100 unknown or unsupported` |
| 8 | btsnoop → pcapng 转换 + 协议识别链路可用 | `tests/make_sample.py`：造样例 → `editcap -F pcapng` → `tshark` 对**原 btsnoop** 和 **pcapng** 都正确解出 `HCI_CMD Sent Create Connection` / `HCI_EVT Command Complete` / `L2CAP` |
| 9 | 没开 snoop 时，跑 `dumpsys bluetooth_manager` 不会凭空生成 `/sdcard/btsnoop_hci.log` | 实测（返回后文件仍不存在） |

### 1.2 未证实（下次手机能操作时按 §3 走一遍就能定论）

1. 开了 snoop 之后，究竟是 **dumpsys 就会导出**，还是**只有 MIUI「反馈问题/日志抓取」或 `adb bugreport` 才导出**。
   （`scripts/hci_android.py pull` 会先试 dumpsys 触发，找不到就明确提示走 bugreport。）
2. `adb bugreport` 的 zip 里到底有没有 btsnoop（脚本会自动搜 `btsnoop` / `bluetooth/logs` 并解出来，成功/失败都有明确输出）。
3. btsnoop 文件的大小上限与轮转行为（iOS 侧是自己按 200MB 切段；安卓这台的栈上限需要实测，决定 `watch --interval` 给多大）。
4. 非小米 ROM（Pixel/三星）没有第 5 条那对 `/sdcard` 路径，只能 bugreport 或 root。

## 2. 脚本 `scripts/hci_android.py`

只用标准库 + `adb`（Wireshark 可选，用来转 pcapng）。

```bat
python scripts\hci_android.py status                                  :: 只读体检：属性/dumpsys/候选路径/结论
python scripts\hci_android.py pull --outdir D:\QDM562\hci_android --tag round12
python scripts\hci_android.py watch --outdir D:\QDM562\hci_android --interval 60
python scripts\hci_android.py bugreport --outdir D:\QDM562\hci_android
python scripts\hci_android.py info D:\QDM562\hci_android\btsnoop_xxx.log
python tests\make_sample.py                                           :: 离线自检（不需要手机）
```

- `status`：打印机型/build type、4 个 snoop 相关属性、`sSnoopLogSettingAtEnable`、
  `/data/misc/bluetooth/logs` 是否可读、3 个导出候选路径，最后给一句「该干什么」的结论。
- `pull`：跑一次 `dumpsys bluetooth_manager` 触发导出 → 逐个候选路径看大小 → `adb pull` →
  解析包数与起止时间 → 有 editcap 就顺手转 `.pcapng`。文件名 `btsnoop_<时间戳>[_tag].log`。
- `watch`：`pull` 的循环版（大小没变就跳过），适合与压测并行；掉线只等待不报错，Ctrl+C 收尾。
- `bugreport`：兜底。生成 `bugreport_*.zip`，在包里搜 `btsnoop|bluetooth/logs`，命中就解出来。
- `info`：离线解析任意 btsnoop（包数 / 时间范围 / 方向分布 / 是否截断），用来快速判断某段有没有抓到东西。
- ⚠️ 拉到的是一次**整文件快照**：如果拉的时候栈还在写，脚本会提示「仍在增长」，别当成完整窗口。

## 3. 标准流程（无 root）

1. **一次性**：手机 `设置 → 开发者选项 → 启用蓝牙 HCI 信息收集日志` → 选「启用」（full，别选 filtered，
   否则部分报文被丢）；然后**关一次再开一次蓝牙**（该值是蓝牙 enable 时读的）。
2. `python scripts\hci_android.py status` 复核：属性应变成 `full`，`sSnoopLogSettingAtEnable` 不再是 `EMPTY`。
3. 跑压测；每轮结束 `pull --tag roundNN`（或直接 `watch --interval 60`），文件时间范围要和 `script_log` 对得上。
4. 分析（Wireshark 直接打开 `.log` 也行）：

   ```bat
   tshark -r btsnoop_x.log -Y bthci_evt -T fields -e frame.time -e bthci_evt.code
   tshark -r btsnoop_x.log -Y "bthci_cmd.opcode==0x0405"          :: Create Connection
   tshark -r btsnoop_x.log -Y "bthci_evt.disconnect_reason==0x13"  :: remote user terminated
   editcap -F pcapng btsnoop_x.log out.pcapng
   ```

   常用显示过滤名：`bthci_cmd` / `bthci_evt` / `btl2cap` / `btatt` / `btsmp` / `btbrlmp`。
5. `pull` 拿不到文件 → `bugreport`；再不行 → 只能在手机上用 MIUI「反馈问题/日志抓取」生成一次日志，
   然后 `adb pull /sdcard/MIUI/debug_log/common/com.android.bluetooth/btsnoop_hci.log`。

## 4. 与 iOS 方案的对照（交付时怎么写）

| 项 | iOS（现有实现） | Android（本方案） |
|---|---|---|
| 实时性 | btlogger 流式写 pcapng，可 200MB 自动分段、隧道恢复自动重连 | **不能实时流**；只能按周期把 btsnoop 快照拉回 PC |
| 设备端前提 | 装 Apple「Bluetooth Logging」描述文件（约 4 天 `DurationUntilRemoval` 过期要重装） | 开发者选项一次开关（持久，重启不丢），但要**重开蓝牙**生效 |
| 取出方式 | 走 tunnel，PC 直接落盘 | `adb pull /sdcard/...`（小米）或 `adb bugreport`，root 后可直读 `/data/misc/bluetooth/logs/` |
| 文件格式 | pcapng（`SHB/IDB/EPB`） | btsnoop（Wireshark 两者都能开） |
| 是否影响自动化 | 与 WDA 共用 USB，要先起抓包再起 WDA | 不影响 ADB 自动化（只多几条只读 `dumpsys`/`pull`） |
| 空口/其它层 | 同样需要 Ellisys/`nRF` 才看得见空口 | 同左；见 §5 |

## 5. 其它路子与各自的坑

- **root 或 userdebug 机**：可直接 `adb pull`/增量读 `/data/misc/bluetooth/logs/btsnoop_hci.log`，
  也能 `setprop` 开 snoop，能做到跟 iOS 一样的实时分段——想要「安卓版 hci_capture.py」就得换这类机。
- **外接 BLE sniffer**（nRF52840 + nRF Sniffer for Bluetooth LE + Wireshark extcap）：完全不占手机和 ADB，
  真正的并行抓取；但**只有 BLE 空口**，抓不到 BR/EDR。QDM562 感应解锁的 HID 配对是经典蓝牙
  （App 页 `HidBrPairActivity`，`dumpsys` 里 `transport:BT_TRANSPORT_BR_EDR`），所以它只能当辅助层。
- **免 root 的最小可用兜底**：`dumpsys bluetooth_manager` 自带蓝牙栈事件文本日志
  （`shim::btm`：`Encryption success` / `ACL Disconnection initiated reason:HCI_ERR_PEER_USER` /
  `Bond state changed`），不用开 snoop 就能读到，压测失败时可先拿这一层判断「连上又被谁断的」。

## 6. 已知坑

1. **自己造 btsnoop 样例**：payload 必须带 1 字节 H4 类型（01 cmd / 02 ACL / 04 evt），`datalink` 写 1002；
   写 100 或不带类型字节，tshark 会解成 `Unknown HCI packet type`。
2. **HCI 里的 BD_ADDR 是小端**，显示成 MAC 要反转字节序（同一地址会看到两种写法）；
   先用已知车 MAC 校准脚本的字节序。
3. **手机经典蓝牙 MAC ≠ BLE 随机/解析地址**（详见导航页「蓝牙 MAC/BLE 地址辨识经验」卡）。
4. **开完开关不重开蓝牙 = 白等**：值是在蓝牙 enable 时读的，日志会一直是空的。
5. **快照不是流**：整文件拷贝，边写边拉可能不完整；`watch` 模式 + 用 `info` 校验包数/时间范围再下结论。
6. **换品牌就没有小米那两条 `/sdcard` 路径**：Pixel/三星只能 `bugreport` 或 root。
7. 过滤模式（filtered）会丢报文，压测定位问题一律选 full。
