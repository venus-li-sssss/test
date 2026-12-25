---
name: script-rig
description: 脚本工装（ScriptRig）：Windows 桌面小工具 exe（C#/.NET 4.8 单文件，形态同 日志抓取.exe，不装运行库、不被 IT 拦）。看/搜平台脚本清单（**按项目分组**，可按项目/分类筛选）→ 一键下载（飞书云盘目录/文件链接、http 直链、本地路径）→ 改 yaml 配置 → 运行（python/exe）→ 实时日志 + 运行记录。**v1.1 起带「用例」页**：用例清单（多维表格/本地）导入 .xlsx/.csv、手工增改、【对应脚本+参数+判定】自动执行、人工/半自动确认、结果回写。触发词：脚本工装、ScriptRig、脚本清单、平台脚本、脚本下载、跑脚本、运行日志、脚本运行记录、多维表格脚本清单、按项目分类、用例清单、用例执行、导入用例、用例导入、执行用例、跑用例、判定 exit0 log:PASS。
---

# 脚本工装（ScriptRig）v1.1.0

一个「平台脚本管理小工装」：**看清单 → 下载 → 改配置 → 跑 → 看日志/记录**。
exe 的形态刻意对齐「日志抓取.exe」：**C# WinForms + .NET Framework 4.8，csc 编译，单文件 ~96 KB**
（不打包不自解压，放 C 盘双击即用；PyInstaller 那种 20MB onefile 会被 IT 拦、开不起来）。

## 在哪

| 东西 | 位置 |
|---|---|
| exe + 说明（云盘） | 基础软件存放 / 脚本工装　https://quectel.feishu.cn/drive/folder/QpPofLqiBlhRrVdFypkcpzjPnGg |
| 文件清单 | `脚本工装.exe` / `README.md` / `多维表格需求.md` / `脚本清单_模板.csv` / `manifest.example.json` / `脚本工装_v1.0.0_src.zip`（源码） |
| 部署 | exe 拷 C 盘任意目录（如 `C:\工装\脚本工装.exe`）；同级自动生成 `data\`（settings / manifest / runs.json / scripts / logs） |
| 脚本清单（平台） | 飞书多维表格「脚本清单」：https://quectel.feishu.cn/base/Gd5gbi8emaPI6RsqVh8c3f3Bnzf?table=tbl8jDsEGPIsPbLX （app `Gd5gbi8emaPI6RsqVh8c3f3Bnzf`，表 `tbl8jDsEGPIsPbLX`） |
| 源码（本机开发目录） | `C:\Users\venus.li\.qwenpaw\workspaces\default\gongzhuang\`（`cs/*.cs` + `build_exe.py`） |

## 界面（左列表 + 右 4 页签）

- 顶部：刷新列表 / 设置 / 搜索 / **项目**下拉 / 分类下拉
- 左列表：**按「项目」分组**（组头 = 项目名；`项目` 为空的行归「（未填项目）」排最后），每行 名称 · 版本 · 状态（未下载 / 已下载 / 有更新 / 运行中）
  - v1.0.1 起：项目分组 + 「项目」下拉筛选（按项目分类）；`项目` 列就是分组依据
- **运行**：参数框 + ▶运行 / ■停止 + 实时日志（err 红 / PASS 绿 / 系统行蓝）+ 日志文件路径
- **配置**：脚本目录下 yaml/yml/json/ini/cfg/conf/toml 的 编辑 / 校验 / 保存 / 导入… / 另存为… / 删除
- **详情 / 下载**：全字段 + 本地目录 + 「⬇ 下载 / 更新」+ 进度条
- **运行记录**：开始时间 / 结果（成功·失败·已停止）/ 耗时 / 退出码 / 日志（双击打开），存 `data\runs.json`

## 清单来源（设置 → 脚本清单来源，三选一）

1. **本地 JSON** `data\manifest.json`：`{"version":1,"scripts":[{id,name,version,category,project,kind,entry,args,config,url,sha256,updated,description}]}`
   （`kind`=python/exe，可省按 entry 后缀猜；`entry` 可省自动找第一个 .py/.exe）
2. **网页 JSON**：http(s) URL（也接受飞书云盘 `/drive/file/<token>` 的清单文件链接）
3. **飞书多维表格**（推荐，全员可维护）：把表链接粘进去即可（`.../base/<app_token>?table=<table_id>`）

### 多维表格「脚本清单」字段（列名照写，多余列不读）

| 列名 | 类型 | 说明 |
|---|---|---|
| 名称 | 文本（第一列，必填） | 空名称的行会被跳过 |
| 分类 | 单选 | 用于顶部筛选（现有：压测 / 校准 / 升级） |
| 项目 | 单选 | 现有：QDM562 |
| 版本 | **文本** | 文本变了 → 列表显示「有更新」；别用数字列（1.0→1） |
| 说明 | 文本 | 一句话 |
| 脚本类型 | 单选 | `python` / `exe` |
| 入口 | 文本 | 相对脚本目录的入口文件名（可带子目录，如 `感应解锁压力/stress_test.py`）；留空自动找 |
| 配置文件 | 文本 | 配置页默认打开哪个（如 `感应解锁压力/device.yaml`）；留空=取第一个 |
| 参数 | 文本 | 默认启动参数 |
| 链接 | **超链接**（type 15） | 云盘目录链接 / 云盘文件链接 / http 直链（zip 自动解）；文本列贴 URL 也能用 |
| 更新时间 | 日期（type 5）或文本 | 日期列的毫秒时间戳会转成 `yyyy-MM-dd` |

**权限**：机器人应用 `cli_a9bc97317fb89cc8`（同 日志抓取/飞书云盘 的公开 bot，凭据内置在 exe/各 skill）
对该表要**可编辑**（否则写记录 `91403 Forbidden`）；读只需可阅读。表当前已开可编辑。

### 「往平台加一个脚本」标准动作

1. 脚本（脚本.py + device.yaml + 说明）传飞书云盘 —— 压测脚本放「压测脚本网盘」三级路径
   （产品线 → 项目 → `<项目>_<分支>_<功能>`）；工具类放「基础软件存放/<分类>」。记下**目录链接**。
2. 多维表格加一行，链接列 = 该目录链接（或文件链接 / http 直链）：
   `POST /open-apis/bitable/v1/apps/Gd5gbi8emaPI6RsqVh8c3f3Bnzf/tables/tbl8jDsEGPIsPbLX/records`
   ```json
   {"fields": {"名称":"感应解锁压力 V03","分类":"压测","项目":"QDM562","版本":"V03",
     "说明":"…","脚本类型":"python","入口":"感应解锁压力/stress_test.py",
     "配置文件":"感应解锁压力/device.yaml","参数":"",
     "链接":{"link":"https://quectel.feishu.cn/drive/folder/<tok>","text":"同左"},
     "更新时间": 1798178780324}}
   ```
   （单选列的值必须是已有选项；超链接列是 `{"link":..,"text":..}`；日期列是毫秒数）
3. 用户侧：exe 里「刷新列表」→ 新行出现 → 下载 / 改配置 / 运行。

## exe 行为（实测口径）

- **下载**：`data\scripts\<id>\`；飞书云盘**目录**链接 → 递归（最多 10 层）把目录文件全拉下来；
  **文件**链接 → 拉单文件；http 直链 → 拉文件（zip 自动解，GBK 文件名自动还原）；本地路径 / `file://` 也算。
  下完写 `.installed.json`（version / installed_at / files）。整目录覆盖下载，不保留旧文件。
- **入口解析**：`entry` 相对路径 → 找不到就按文件名递归找 → 再退到第一个 .exe / .py。
   **工作目录 = 入口文件所在目录**（脚本读同目录 device.yaml 天然成立）。
- **运行**：python 用 `设置→Python 解释器`（空=自动：PATH 的 python.exe/python3.exe/py.exe → `%LOCALAPPDATA%\Programs\Python\Python3*`）；
  exe 直启。env 带 `PYTHONUTF8=1 / PYTHONIOENCODING=utf-8 / PYTHONUNBUFFERED=1`；
  stdout+stderr 合并逐行读（UTF-8 优先，非 UTF-8 自动按 GBK 兜底）。
- **日志**：`data\logs\<id>_<yyyyMMdd_HHmmss>.log`（边跑边写）；一次只跑一个；■停止 = `taskkill /F /T`（记「已停止」）。
- **配置校验**：yaml 是**基本检查**（Tab 缩进 / 引号 / 括号），json 真解析，ini 行格式；不是完整 YAML 解析器。
- **下载大文件**：>20MB 走 `drive/v1/files/upload_prepare|upload_part|upload_finish`（不是 `/medias/upload_prepare`，它的 parent_type 不收 explorer）。
  exe 下载侧 195MB 的 V03 目录实测 140.8s / 29 文件（含 go-ios/DDI/sideloadly）。

## 用例层（v1.1.0，第 5 个页签「用例」）

数据：**同一多维表格的「用例清单」表**（app `Gd5gbi8emaPI6RsqVh8c3f3Bnzf`，表 `tbl1FrEBBtwox8Yo`）。
exe 自动在同 base 里找表名「用例清单」；找不到/连不上 → 本地 `data\cases.json`。
设置里「用例清单表链接（可选）」可覆盖。

字段：用例编号(唯一键) / 标题 / 模块 / 项目 / 优先级 / **用例类型**(单选 自动·人工·半自动) /
前置条件 / 步骤 / 预期结果 / **对应脚本**(脚本清单的 名称 或 id) / **参数** / **判定** /
上次结果 / 上次时间 / 上次说明（后三个执行后回写）/ 启用(复选)。

- **判定**写法：留空 = `exit0`；`exit:N`；`log:PASS`（日志含该串）；`log:!FAIL`（日志不能含）；
  `file:result.json:status=PASS`（读脚本目录下结果 json 的字段 = 期望值）
- **用例类型**：`自动` = 跑脚本按判定；`人工` = 弹「步骤+预期」人点 PASS/FAIL/SKIP；`半自动` = 跑脚本 → 弹窗（日志尾 + 步骤/预期）人确认
- **导入**：用例页 [导入用例…] → 选 `.xlsx`（第一张表，第 1 行表头）/`.csv`（UTF-8/GBK 自动）→ 列映射（列名自动猜，可手改/忽略）
  → 按用例编号 upsert（同号更新 / 没有新增 / 空行跳过）→ 回写多维表格
  （列名别名：编号/用例编号/序号、标题/用例标题/测试项/名称、模块、项目、优先级、用例类型/类型、前置条件、步骤/操作步骤、预期结果/预期、对应脚本/脚本、参数、判定、启用）
- **执行**：多选 → [▶ 运行选中]；或 [▶ 运行筛选结果]（当前筛选全部，顺序逐条）；[■ 停止] = 杀当前脚本、剩余不跑（当前条记 SKIP）
- **结果**：`data\logs\case_<编号>_<时间>.log`、`data\case_runs.json`，并回写表 上次结果/上次时间/上次说明
- **自测（无界面）**：`csbin\gztest.exe selftest`（22 项：用例存取/7 种判定/人工·半自动回调/中途停止/CSV+xlsx 读取/列名猜字段）、
  `csbin\gztest.exe bittest`（真实「用例清单」表 增→改→写结果→读回→删 闭环，自动清临时行）、`csbin\gztest.exe cases`

## 已知限制

- 云盘里的 docx / sheet / bitable 节点不下载（只下 file 类型）；zip 里的 `.7z/.rar` 不自动解
- 一次只能跑一个脚本；sha256 字段只展示不校验
- 「有更新」= 清单里的 `版本` 与本地 `.installed.json` 的 version 字面不同
- 目录下载最大深度 10；目录里混的大文件会一起拉（V03 整套 195MB，只因含 Sideloadly/go-ios/DDI）

## 重新构建 / 自测

```bat
cd C:\Users\venus.li\.qwenpaw\workspaces\default\gongzhuang
python build_exe.py          :: csc.exe(.NET Framework 4.8 / C# 5 语法) → csbin\脚本工装.exe
csbin\gztest.exe demo|feishu|bitable|v03|zip <zip>     :: 命令行自测（核心逻辑）
```
**别用 PyInstaller**：那份 20MB onefile 实测被 IT 拦、开起来就崩；只有 csc 编的 ~96KB 单 exe 能跑。

## 常见故障

| 现象 | 原因 / 处理 |
|---|---|
| `91403 Forbidden`（写表） | 机器人对多维表格没有「可编辑」→ 分享→添加协作者→把应用加为可编辑 |
| `1061002 params error` | 链接里 token 不对（要 `/drive/folder/<真实token>` 或 `/drive/file/<token>`，不是自己起的名） |
| `91403/131006/1061004`（读表/读目录） | 该表/目录没共享给机器人应用 → 加协作者（可阅读） |
| 读到 0 个脚本 | 「名称」列没对上 / 名称为空行被跳过 |
| 找不到入口文件 | `入口` 写的文件名（或子目录路径）在下载目录里不存在 → 对照云盘目录改 `入口` |
| 找不到 Python | 设置里手动指定 python.exe |
