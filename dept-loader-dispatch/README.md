# 部门加载器安装（三端分发）

一个技能打包了三端的部门加载器安装包：**用户说一句「安装加载器」，AI 先判自己在哪个端，再把活交给对应端的安装包。**

## 包里有什么

| 文件 | 端 | 包内结构 | 用途 |
|---|---|---|---|
| `Doubao-dept-installer.zip` | 豆包 | `bin/` 三件（`dept.py` / `dept.cmd` / `dept.ps1`）+ `dept-router/` + `排错手册.md` + `连接器添加指南.png` | 豆包端安装 |
| `Workbuddy-dept-installer.zip` | WorkBuddy | `bin/` 六件（多 `mcp-block.json` / `mcp-state.cmd` / `mcp-state.ps1`）+ `dept-router/` + 排错手册 + 图 | WorkBuddy 端安装 |
| `Quecagent-dept-installer.zip` | QuecAgent | `scripts/`（`main.json` / `loader_payload.b64` / `install_all.*`）+ 连接添加指南 | QuecAgent 端安装（一次装全部 agent） |

`SKILL.md` 是三端共用的**分发技能**（`dept-loader-dispatch`）：只做「判端 → 选包 → 转交」，三端安装步骤互不通用，各自以包内 `SKILL.md` 为准。

## 用法

1. 把本目录（或其中一个 zip）交给 AI，说「安装加载器」；
2. AI 用五条通道判端（技能根路径 → 环境变量/父进程 → WMI → 计划任务 → 问你），**判不出就停，不许猜端、不许三端齐装**；
3. 解压对应 zip 到临时目录（**不要**解进 skills 目录），Read 包里 `SKILL.md` 并按它执行；
4. 三个端的共同红线：**用户没回「加好了」之前，不许进下一步、不许自检、不许宣布装好**。

判端之后要做的自检：`doctor` 最后一行、`whoami` 的 `configs_http`、`dict` 条数、`usage` 是否已报。
版本戳两套别串：豆包 / WorkBuddy 看 `~/.dept/version`，QuecAgent 看 `~/.dept/state/loader_version`。

## 注意

- 安装包内含部门 MCP 的 Bearer key（明文，写在各端 `SKILL.md` / `mcp-block.json` / 排错手册里），仓库按内部使用对待：**别外传、别贴到客户可见的地方**。
- 三端流程不可互换：豆包只能界面手加连接器（AI 不许写配置）、WorkBuddy 有 `mcp-state.cmd` 判态且不许反复删连接器、QuecAgent 走 driver 卡片 `run_tool_batch`。
- 同一动作最多试 2 次；装不动就跑 `doctor` 把输出整段交回，停手，别硬凑。
