# CAT LOG 与空口 .btt 解析（QDM562 实测）

两类底层日志的解析入口与踩坑记录（2026-12-25，QDM562 蓝牙配对超时分析时整理）。

## CAT LOG（模组/CP 日志）

- 文件：`Log YYYY-MM-DD HH;MM;SS_FileNN.icl` + 同名 `.ild`，**必须成对**（同目录同 basename）。
- 工具：CATStudio `D:\CATStudio_V3_0_1_76\Exec\CATStudio.exe`（V3.0.1.76，ASR 平台）。
- **必须有与固件版本匹配的 DB 文本 `DBG/KERNEL_MDB.txt`**：
  - 在固件版本包里：从网盘拉的 `LTE01R07A05_BT_C_SDK_A_SDK_QDM562CNAK_..._<ver>.zip` 解压后 `DBG/KERNEL_MDB.txt`（8MB 文本，含 DbVersion/Enums/Signals…）。
  - CATStudio 配置里记作 `CP_DB_TEXT_PATH`（`Exec\Config\CATStudio_*_Offline.xml` / `_Online.xml` 的 `TXT_CP_DB_PATH_Device0/Path_N` + `Last_CP_DB_TEXT_PATH`）。
  - 没有匹配的 MDB：消息解码不出来，只能看到 `.icl` 里内嵌的文本打印。
- 离线模式可开多个 CATStudio 进程（在线模式只能一个）。启动会弹 Select Configuration File → 选 offline。
- 菜单 `Log → Open Log File` 导入 `.icl`（或 ZipLog）。
- LogViewer 有 MultiFind / Bookmark / GoTo（手册 `Manual\CatStudio_OfflineLogAnalysis_Tutorial_Brief_chs.pdf`）。
- 经验：**QDM562 的 CAT LOG 是 CP（modem）日志，不含 BT 栈打印**（搜不到 `pair timeout` / `bts_` / `acl`）。蓝牙配对超时这类问题在 CDC（ECU 打印）+ HCI（手机 pcapng）层定位；CAT 用来确认基带侧无异常（掉网/assert/复位等）。
- 版本对应：QDM562 V768 的 MDB 在 `..._768.zip\DBG\KERNEL_MDB.txt`（V767/V769 同理，各版本自己的 DBG）。

## 空口 .btt（Ellisys Trace File）

- 文件头 `Ellisys Trace File`；**tshark / Wireshark 读不了**；只能用 Ellisys Bluetooth Analyzer：
  `C:\Program Files (x86)\Ellisys\Ellisys Bluetooth Analyzer\Ellisys.BluetoothAnalyzer.exe`（本机 5.0.7587，32 位）。
- 大文件（200MB+）加载慢（约 1 分钟、内存约 1GB）；32 位进程要留意内存。
- **命令行启动**：`Ellisys.BluetoothAnalyzer.exe <path.btt>` 可直接打开；普通 `Start-Process` 起的进程会随父 shell 退出被带走 → 用 WMI `Win32_Process.Create` 或 schtasks 才能常驻。
- **程序化解析（官方 Remote Control API）**：
  - Remote API 包：https://www.ellisys.com/better_analysis/bta_remote_api.zip（2.4MB）→ 含 Python SDK `ellisys-analysis-automation`（`pip install`，0.2.0）、C# SDK、`btacli`、API 文档与 `Sdk/Analysis/Python/llms.txt`。
  - 但需要 **Remote Control 插件**：`Tools → Remote control interface` 对话框提示
    `The Remote Control plugin is not installed on this computer.`（本机装的 Analyzer 没带该插件；zip 里也只有 SDK/btacli/文档，没有插件 DLL）。
    没插件时 SDK 的 `ea.launch(exe, trace=...)` 连不上（Remote Control 端口不监听；进程只监听 50051 EbqLink），命令行 `/remote-control-port=` 也只是指定端口、不会打开开关。
  - 若装了插件：`ea.launch(exe, trace=...)` → `analyzer.overview()` → `ov.set_query(...)` 过滤 → 导出 CSV；用法见 SDK 的 `llms.txt`。
- **手动导出（插件没装时可用）**：Ellisys 打开 `.btt` → `File → Export → Active Overview Rows`（或 Bluetooth raw data and payload）→ 选时间范围 → CSV/XML。
- 经验：空口层一般只做确认；时间对齐时各层时钟源不同，按 ±0.5s 留余量。
