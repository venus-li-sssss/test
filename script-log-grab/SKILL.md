---
name: script-log-grab
description: 按压测脚本日志抓取/分包设备日志。当用户说"根据错误轮次把日志抓出来/按轮次放到文件夹/把 FAIL 轮次的脚本日志+设备日志整理好/根据脚本日志抓 CDC、CAT、DEBUG 日志/按事件或时间段抓日志/日志按轮次分包/写报告前把某几轮日志找齐"时使用。输入脚本日志 run_YYYYMMDD_HHMMSS.log（及设备日志目录）→ 输出按轮次划分的文件夹（脚本日志片段 + CDC + CAT + DEBUG/com + 截图 + 说明与总览），支持 --fail / --rounds / --event / --since --until。
---

# script-log-grab — 根据脚本日志抓日志（按轮次分包）

压测跑了几百上千轮后，要把「错误轮次 / 某事件轮次 / 某时间段」对应的脚本日志、设备 CDC、CATStudio 抓包、DEBUG/串口日志和截图整理成清晰目录时用我。**只读源日志，不修改任何原始文件。**

## 快速开始

脚本：`scripts/grab_logs.py`（纯标准库，Python 3.8+）。

```powershell
# ① 所有 FAIL 轮（RESULT status=FAIL 或 device_fails 非空）——最常用
python <skill>\scripts\grab_logs.py --script-log "D:\...\run_20261221_210032.log" --out "D:\...\关闭打开感应解锁问题" --fail

# ② 指定轮次（支持区间 1903,2723 或 26-30）
python <skill>\scripts\grab_logs.py --script-log "D:\...\run_xxx.log" --out "D:\...\第1903_2723轮" --rounds 1903,2723

# ③ 按事件关键词/正则（命中轮次内任意一行即选该轮，多词用 |）
python <skill>\scripts\grab_logs.py --script-log "D:\...\run_xxx.log" --out "D:\...\转圈卡住轮次" --event "转圈卡住"

# ④ 按时间段（选与该时间窗重叠的轮次；可叠加 --event 只取其中命中的轮次）
python <skill>\scripts\grab_logs.py --script-log "D:\...\run_xxx.log" --out "D:\...\某时间段" --since "2026-12-22 10:00:00" --until "2026-12-22 10:30:00" --event "连接不成功"

# ⑤ 只预览不落盘（先确认选中轮次/日志命中，再正式跑）
python <skill>\scripts\grab_logs.py ... --fail --dry-run
```

常用参数：

| 参数 | 说明 |
|---|---|
| `--script-log` | 必填，脚本日志 `run_YYYYMMDD_HHMMSS.log`（正在写入也能读，共享读） |
| `--out` | 必填，输出根目录（按轮次建子文件夹） |
| `--fail` | 默认选择器：RESULT `status=FAIL` 或 `device_fails` 非空 |
| `--rounds` | 指定轮次/区间，如 `1903,2723`、`26-30` |
| `--event` | 事件关键词/正则（Python re，多词 `\|`），如 `"转圈卡住\|WDA\] 异常"` |
| `--since/--until` | 时间段 `YYYY-MM-DD HH:MM:SS`；单独用=选重叠轮次，配 `--event`=只取时段内命中的轮次 |
| `--all` | 全部轮次（轮数多时慎用） |
| `--tag` | 文件夹后缀（默认自动：`FAIL-<device_fails>` 或命中关键词） |
| `--dev-log-dir` | 设备日志目录，默认 `C:\Users\venus.li\Desktop\logs`（放 `CDC_*.log`、`DEBUG_*.log`、`com*_*.log`、`script_*_*.log`） |
| `--cat-dir` | CATStudio 日志目录，默认 `D:\CATStudio_V3_0_1_76\Exec\Bin Logs`（`Log YYYY-MM-DD HH;MM;SS*.icl/.ild`） |
| `--video-dir` | 录像目录 `video\run_<runid>`（默认由脚本日志名自动推导，找 `shots\*.png` 和 `RESULT.video`） |
| `--no-cat` / `--no-cdc` | 不抓 CAT / 不抓 CDC+DEBUG |
| `--copy-cat` | CAT 也复制（默认同盘 NTFS 硬链接，跨盘才复制） |
| `--dry-run` | 只打印选中轮次、时间窗、会命中哪些 CDC/CAT/串口文件，不写文件 |

退出码：0 成功；2 未选中任何轮次（检查选择器）。

## 输出目录（清晰明了）

```text
<out>\
├── 00_总览.md                 # 生成时间、命中规则、逐轮表（结果/时间/各日志数量）
├── 轮次清单.csv               # UTF-8 BOM，Excel 直接开
├── 00_原始完整日志\           # 脚本日志 + ios_rounds_<runid>.json 的快照（避免日志继续涨/被覆盖）
└── 第270轮_1224_040635-102022_严重-WDA掉线约6小时\
    ├── 轮次说明.md            # 时间、结果、device_fails、覆盖时间表、关键日志摘录
    ├── 01_脚本日志\           # 该轮在脚本日志里的完整片段（含 RESULT）
    ├── 02_设备日志\
    │   ├── CDC日志\           # 与轮次时间窗重叠的 CDC 整文件（10MB 滚动，可能跨多个）
    │   ├── CAT日志\           # 与轮次时间窗重叠的 .icl/.ild 成对（硬链接原文件）
    │   └── DEBUG日志\         # DEBUG_*.log / com*_*.log / script_*_*.log
    └── 03_截图证据\           # 该轮时间窗内的 shots\HHMMSS_*.png（也包含摘录里的 [截图] 路径）
```

某类日志没有覆盖时，会在对应子目录写 `无CDC日志_说明.txt` / `无CAT日志_说明.txt` / `CAT覆盖不足_说明.txt` / `无DEBUG日志_说明.txt`，并在 `轮次说明.md` 标注——**不要静默缺目录**。

## 工作流（照做）

1. **先确认脚本 & 找对日志**：用户给的路径就是权威。若日志里没有任何 FAIL、但用户说"有 N 个 FAIL"，**不要硬套**：先全量核对 RESULT/JSON（`"FAIL"` 计数、`status`、`device_fails`），再在同目录 `run_*.log` 里找真正符合的日志，把候选（文件名 + FAIL 轮次 + 时间 + device_fails）摆给用户确认后再动手。2026-12-24 实例：用户说 `run_20261223_214644.log` 有 2 个 FAIL，实测该文件 306 轮全 PASS、JSON `FAIL:0`；全目录唯一 2 FAIL 的是 `run_20261221_210032.log`（第 1903、2723 轮，`系统弹窗「连接不成功」`，场景 keep_bt），确认后才做。
2. **先 `--dry-run`**：确认选中轮次数、每轮时间窗、CDC/CAT 命中是否符合预期（尤其 CAT 跨多个 200MB 文件时）。
3. **正式跑**，检查输出目录：轮次文件夹数量、每轮 `轮次说明.md`、缺失说明文件。
4. **向用户汇报**：选了几轮、列出轮次/时间/原因、每轮抓到哪些日志；**如实说明缺失项**（例如 `Desktop\logs` 只有 12-23 的 CDC，12-22 的 FAIL 轮没有 CDC/DEBUG；CAT 只到 10:14:02）。

## 关键经验（踩过的坑）

- **判定"错误轮次"之前先看脚本返回码语义**：这类压测脚本 `RESULT` JSON 里 `status` 只有 `PASS/FAIL`，**FAIL = 出现过真实设备失败**（`device_fails` 非空，如系统弹窗「连接不成功」「配对不成功」、扫描超时未发现设备），**即使重试后连上了也判 FAIL**；流程异常/脚本异常不算 FAIL。所以 `--fail` 用 `status=FAIL or device_fails 非空` 双条件最稳。
- **`FAIL` 关键字大小写坑**：`device_fails` 字段本身含 `fail`，用 PowerShell `-match 'FAIL'`（默认不区分大小写）会命中每一条 RESULT。要判断真 FAIL 必须用 `-cmatch`，或解析 JSON 看 `status`/`device_fails`。
- **PASS ≠ 没问题**：脚本全 PASS 时仍可能有大量"转圈卡住"被重启 App 自动恢复的轮次、WDA 掉线等待数小时的轮次。这些事件用 `--event` 抓（例如 `--event "转圈卡住"`、`--event 'WDA\] 异常|引导页没走到蓝牙步骤页'`）；**但"错误轮次"以用户口径为准，用户只认 FAIL 时不要擅自把"转圈卡住"当错误轮次**（第一次做错就是 214644 全 PASS 硬做了 55 个"转圈卡住"文件夹被打回）。
- **轮次时间窗**：脚本日志只有 `[HH:MM:SS]` 没有日期；日期从文件名 `run_YYYYMMDD_HHMMSS` 推，时钟往回跳超过 12h 判跨天。轮次起点 = `===== 第 N 轮` 行时间，终点 = 该轮 `RESULT` 行时间（未结束轮取最后一行时间）。
- **正在写入的日志**：压测可能还在跑，读脚本日志/CDC 必须 `FileShare.ReadWrite`（Python 普通 `open` 在 Windows 会 PermissionError）。输出里自动放一份快照到 `00_原始完整日志\`。
- **CDC 日志**：`CDC_YYYYMMDD_HHMMSS.log` 按 10MB 滚动切分（如 `_1`..`_12`），一轮跨多个文件很正常；按每个文件首/尾行 `[YYYY-MM-DD HH:MM:SS.mmm]` 求覆盖区间，取所有与轮次窗重叠的文件，整文件复制（原样）。
- **CATStudio 日志**：文件名 `Log YYYY-MM-DD HH;MM;SS[_FileN].icl/.ild`（是 `;` 不是 `:`）。同一会话按 `_FileN` 序号递增；**覆盖区间要用 mtime 链推导**：base 结束=其 mtime，`FileN` 区间 = [上一个文件 end, 本文件 end]；**0 字节文件（会话结束的空文件）跳过、不能推进 end**。`.icl/.ild` 必须成对，用 CATStudio 打开；单对约 230MB，同盘用 NTFS 硬链接省空间（`os.link`，跨盘自动复制），删链接不影响源文件。
- **CAT 会中途停**：CATStudio 停止后不再产生文件（例：12-23 那场 CAT 在 10:14:02 停，而脚本跑到 10:30+），`File25` 为 0 字节。工具会写 `CAT覆盖不足_说明.txt`，汇报时要说清覆盖到几点。
- **DEBUG_*.log 可能是 0 字节**：COM17（DEBUG 口）常没有输出，文件 0 字节 ≠ 抓失败；真正的设备串口文本在 `com35_*.log` / `com36_*.log`（监听脚本抓到开机引导+运行日志），按首尾时间戳覆盖区间一起放进 `DEBUG日志\`。设备日志目录里只有某一天的文件时（如只有 12-23），其他日期的轮次就没有 CDC/DEBUG，如实写"无"。
- **截图**：`video\run_<runid>\shots\HHMMSS_<原因>.png`，文件名前缀是时分秒；按轮次时间窗（+5s 容差）挑，同时收摘录里 `[截图] <相对路径>` 指定的。相邻轮次时间窗可能只差 1 秒，别把上一轮末尾截图算进来（如 `101325` 属于 10:11:57 开始的那轮，而不是 10:10 那轮）。
- **先删旧错结果再重建**：输出目录如果之前放错，重新生成前清空（只删自己生成的目录，别动用户原始日志）。

## 已落地实例（2026-12-24）

- `run_20261221_210032.log`（12-21 21:00~12-22 19:29，keep_bt，3126 轮：3124 PASS / 2 FAIL）
  - 第 1903 轮 12-22 10:11:57~10:26:28（870.5s）：`系统弹窗「连接不成功」`；CAT File50/51，截图 3 张。
  - 第 2723 轮 12-22 16:17:42~16:34:58（1035.9s）：`系统弹窗「连接不成功」`；CAT File68，截图 3 张。
  - `Desktop\logs` 只有 12-23 的设备日志 → 这两轮无 CDC/DEBUG。
- `run_20261223_214644.log`（12-23 21:46 起，ignore_bt）：全 PASS；用 `--event "转圈卡住"` 可抓自动恢复的转圈轮次，`--event 'WDA\] 异常'` 抓第 270 轮 WDA 掉线 6 小时。