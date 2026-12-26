---
name: cat-log-parse
description: 用纯脚本（不打开 CATStudio 界面）解析 CATStudio 离线日志 .icl + .ild，可配合同版本固件包的 KERNEL_MDB.txt，输出逐秒吞吐曲线、UE 文本时间线、秒级空洞与 CP 重启判读，并直接生成 Excel + HTML 看板。用于这些场景：CAT LOG 打不开 / 一片未解码；CATStudio 离线解析导不出、想批量跑；.icl/.ild 是什么格式、怎么解；KERNEL_MDB 对不上、MDB 到底能解什么；压测 FAIL 要证明模组是不是重启了；要把 CAT 日志变成可筛选的表格和可视化图表；别人说"丢个日志加 MDB AI 就能解析"到底能不能。触发词：CAT LOG、CATLOG、CAT 日志、.icl、.ild、KERNEL_MDB、MDB、CATStudio、离线解析、UE 日志、cannot open CAT log、modem log、CP 重启、日志断流。
---

# CATStudio 离线日志解析

`.icl` + `.ild` 是 CATStudio（翱捷/ASR CRANE 平台）录的 UE 私有二进制日志。**没有任何公开格式规范，CATStudio 也没有命令行入口**，所以本 skill 用逆向出的容器结构直接读记录，不碰 GUI。

## 铁律

1. **禁止 GUI 自动化**：`CATStudio.exe` 无命令行参数，`UELogExporter.exe` 只导 `com_*.bin` 不能导 icl，`CATSCLASS.txt` 没有脚本接口。已实测用桌面自动化会被拒且不稳，不要试。
2. **禁止说"解不了"就收工**：容器层和文本层一定能解（见下）。只有**字段级信号解码**必须回 CATStudio。
3. **不要用 `.mdb` 当解码器**：MDB 只是字典，见 `references/mdb-notes.md`。

## 快速开始

```powershell
# 0) 先把文件拷到纯 ASCII 路径（原路径常带中文和分号，且 CATStudio 运行时会独占锁文件）
#    锁文件时 Copy-Item 会报 "being used by another process"，先关 CATStudio 或换一份副本

py -3 scripts/catlog.py <x.icl> <x.ild> validate        # 结构自检，应全部 0
py -3 scripts/catlog.py <x.icl> <x.ild> --hour 10 stats # 总览：时段/峰值/空洞/tick 复位
py -3 scripts/catlog.py <x.icl> <x.ild> --hour 10 stats --json out.json
py -3 scripts/catlog.py <x.icl> <x.ild> --hour 10 volume -o volume.csv      # 逐秒吞吐
py -3 scripts/catlog.py <x.icl> <x.ild> --hour 10 texts  -o texts.tsv       # 全部可读文本
py -3 scripts/catlog.py <x.icl> <x.ild> --hour 10 timeline --from 10:23:45 --to 10:24:10 -o win.tsv
py -3 scripts/catlog.py <x.icl> <x.ild> --hour 10 grep -k "BT_MGR|Xmodem|CP_SDK"   # 正则找事件
py -3 scripts/catlog.py <x.icl> <x.ild> --hour 10 dump --from 10:23:51 --to 10:23:56 --text-only

# 一步出报告（xlsx + 自包含 HTML 看板）
py -3 scripts/report.py <x.icl> <x.ild> --hour 10 --window 10:23:30-10:24:15 -o <输出目录> --title "QDM562_1903轮"
```

`--hour` 是**起始小时**（从证据包时间窗或文件名取），不传就只显示 `MM:SS`。记录里只有「分」「秒」两个字段，小时不在记录中。

## 判读口径（这套指标是三次实测出来的）

| 现象 | 含义 | 怎么确认 |
|---|---|---|
| **tick 归零/大幅回退** | **CP 侧复位重启**（硬判据） | `stats` 的「tick 复位」；载荷 +8 处 u32 单调计数回退 >10 万 |
| **某秒记录数为 0** | 设备停摆窗口 | `volume` 里该秒 = 0；连续 0 秒即复位/挂死窗口 |
| 秒级速率骤降到正常值 10% 以下 | 停摆前兆 | 正常 QDM562 约 2000–2500 条/秒 |
| 复位后 4000+ 条/秒尖峰 | 重新初始化流量 | 版本横幅、SIM、PDP、AT 通道重建、BT 固件重下载全挤在这几秒 |
| 单次 `reset bt mgr` / `Xmodem reset success` | BT 侧动作，需结合上下文 | `grep -k` 取时间点 |

复位窗口后面一定要跟一遍 `timeline`：重启后固定出现版本横幅（`CRANE_CAT1_CP_SDK_...`）→ `getSimIdFromChnlId` → `AT*LTECOEX=1` / `AT+CGDCONT` → `Set Cfun=1, reset=0` → BT `Xmodem reset success`。这条链就是"模组重启导致蓝牙掉链、手机重连失败"的证据链。

## 能解到哪一层（别夸大）

| 层 | 结果 | 说明 |
|---|---|---|
| 容器层 | **100%** | 记录边界、时间戳、通道、载荷长度；ILD 索引链零断裂 |
| 文本层 | **100%** | 载荷里带 ASCII 的记录（典型 25.8%）解出 UE printf 原文：AT 指令、源码路径、BT 状态机、RRC 日志 |
| 字段层 | **不可解** | 需要 CATStudio + 同版本 MDB，见 `references/mdb-notes.md` |

## 常见坑

- **文件被 CATStudio 独占**：运行中的 CATStudio 会锁住 `Exec\Bin Logs\*.ild`，`Copy-Item` 直接 `PermissionError`/`being used`。先关工具，或用证据包里的副本。
- **路径带中文/分号**：`Log 2026-12-21 14;37;14_File51.icl` 这种，先复制成 `cat_a.icl` 纯 ASCII 名再跑。
- **本环境只有 PowerShell，没有 Bash**；Python 用 `py -3`（`python` 可能不存在）。`py_compile` 会因缓存目录报错，语法检查改用 `python -c "import ast;ast.parse(...)"`。
- **不要用 PowerShell 的 `R`** 做函数名（是 `Invoke-History` 别名）。
- **记录里的 ch 字段（+22，0–1023）不是消息码**：全文件基本取满 1000 个值，是通道/流 ID。别再按"消息码 → MDB SignalTable id"去映射，映射不上是正常的。
- **文件尾有约 200 字节收尾**，最后一条记录 end < 文件长度，属正常。
- 一个 209 MB 的 icl 全量扫一遍约 40–60 秒，加 `--json` 存结果复用，别反复扫。

## 文件

- `scripts/catlog.py` —— 解析器 CLI（stats / validate / volume / texts / timeline / grep / dump）
- `scripts/report.py` —— 生成 `<title>.xlsx`（汇总/每秒吞吐/关键事件/窗口文本）+ `<title>.html`（ECharts 看板，双击即开）
- `references/icl-format.md` —— 逆向出的二进制结构、字段偏移、已校验数值（改解析器先看这个）
- `references/mdb-notes.md` —— KERNEL_MDB.txt 分段结构、能解/不能解、为什么对不上
