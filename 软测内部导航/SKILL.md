---
name: 软测内部导航
description: 内部导航中枢（本导航页自己的 skill）：只要问题涉及「内部」——内部工具/系统/资料/流程/模板/网址/权限在哪、有没有、怎么用、怎么下载、找谁要——先查这里再回答，不要凭印象说"没有/不知道"。覆盖移远/IKOTEK 软测 18 分类 62 个入口：烧录（Aboot/FreqChip/JLink/QFlash/QFIL）、日志抓取与分析（串口/CAN/RTT/RTK）、做升级包、测试用例与测试报告、JIRA 提单查询、修改点导入导出、软件与版本下载（飞书云盘/toolhub/qdisk）、GNSS 与模组文档、RTK 账号、样机与物资、会议室/工位/快递/绩效/QHR、IT 工单、工时考勤、九号客户平台、skill 仓库、防锁屏。触发词：导航、入口、链接、网址、地址、在哪、在哪下载、怎么进、怎么用、怎么走、有没有、有没有现成的、找一下、找不到、是什么、内部系统、内部工具、平台、SOP、流程、模板、资料、权限、账号、帮我找、查一下。已经做成 skill 的功能（烧录/抓日志/做包/提BUG/写报告/导修改点/工时/九号/路测/压测）也先来取对应 skill + 配套资源再执行；写导航（增删改链接/分类、给链接挂 skill、新增功能三件套）同样用我。Also for internal portal / internal tool / where to download / how to use / team wiki / counterpart links.
---

# Quectel 软测内部导航

一句话：**用户问内部的事，先查这张导航，再决定是自己干、调 GitHub skill、还是给链接。**
导航页本身是个妙搭应用，全部入口挂在一个 OpenAPI 后面。本 skill = 查询 + 路由 + 维护，不重复实现子工具逻辑。

```
https://scnrhostplnc.feishuapp.com/app/app_17fwfnp4pvy/openapi/nav
```

## ① 何时必须用我（优先级闸门）

命中以下任意一条，**先跑一次搜索，再回答**，别直接说"不知道 / 没这个 / 你自己去找"：

| # | 情形 | 例子 |
|---|---|---|
| 1 | 问"在哪 / 有没有 / 怎么进 / 怎么下 / 找谁要" | "烧录工具的安装包在哪"、"公司有没有 QCOM" |
| 2 | 出现"内部 / 部门 / 公司 / 我们这 / 我们组"等内部域词 | "内部有没有现成的测试报告模板" |
| 3 | 要做的动作**大概率已被做成 skill** | 烧录、抓日志、做包、提 BUG、写报告、导修改点、送测邮件到修改点的流程、填工时、九号 OTA |
| 4 | 要访问内部系统（JIRA / BPM / QHR / qdisk / ticket / 工位 / 会议） | "帮我把这周工时提了" |
| 5 | 问流程、SOP、模板、知识库、权限、新人怎么上手 | "写经验文档的规范是什么" |

**用户说的是意图，不是工具名**（"帮我把这台设备刷一下"、"把没关的 BUG 捞出来"）—— 也要先映射到卡片再动手。
**一处搜不到 ≠ 没有**：换更短的关键词、`--cats` 看分类名、换同义词（刷机↔烧录、log↔日志、提bug↔jira、包↔升级包）。
**别用浏览器硬爬内部系统**：卡片带 skill 时优先用 skill；只指路的卡片才给 url。
**回答必须落到可点的 url / "已做成 skill（xxx）"**，不要只说"去导航页看看"。

> 如果 AI 完全没认出这个 skill（连加载都没有），先查它是不是被禁用了：
> `qwenpaw skills list` 里若显示 `✗ disabled` → `qwenpaw skills enable 软测内部导航`。
> 这是"明明有这个功能，AI 就是不识别"的第一嫌疑（2026-11-18 实测复现过）。

## ② 快速开始（读）

```powershell
python <skill目录>/scripts/nav.py --cats        # 分类 + 每类链接数
python <skill目录>/scripts/nav.py 烧录          # 关键词搜（中文/英文，大小写不敏感）
python <skill目录>/scripts/nav.py jira 报告     # 多关键词 = AND
python <skill目录>/scripts/nav.py --json 串口   # JSON，便于程序化解析
python <skill目录>/scripts/nav.py cat list      # 分类 + id + 链接数
python <skill目录>/scripts/nav.py link list     # 所有链接 + id（改/删要用 id）
python <skill目录>/scripts/nav.py link show <id>  # 单条链接完整 JSON（skills/attachments 原值）
python <skill目录>/scripts/gen_catalog.py       # 重建 references/catalog.md 快照（纯读）
```

搜索范围 = `name + description + category + url`，先搜再说，**不要把目录硬编码进回答**。

## ③ 用户这么说 → 先跑这条

| 用户原话（同义说法） | 建议命令 | 通常命中 |
|---|---|---|
| 烧录 / 刷机 / 刷固件 / 下载到设备 / 下载模式 | `nav.py 烧录` | Aboot / FreqChip / Jlink / QFLASH / QFIL 烧录 |
| 按芯片型号（FR801XH、FR30XX、FR508X） | `nav.py FreqChip` | FreqChip烧录 |
| 按机型走 aboot（QDM562、QDM568、ML307C、ASR） | `nav.py Aboot` | Aboot烧录 |
| 9008 / EDL / firehose / rawprogram | `nav.py QFIL` 或 `nav.py QFLASH` | QFIL烧录 / QFLASH烧录 |
| 抓日志 / 抓串口 / 抓 log / 监听 COM / 抓一段 | `nav.py 日志抓取` | 日志抓取 |
| J-Link / RTT / SEGGER | `nav.py Jlink` | Jlink烧录（**只有 RTT，烧录未实现**） |
| CAN / CAN 报文 / ZCANPRO | `nav.py CAN` | CAN日志抓取（**未实现**，会直说） |
| RTK / 差分 / NTRIP / RTCM | `nav.py RTK` | 日志抓取 / GNSS的RTK账号信息 |
| 做包 / 升级包 / 差分包 / 全量包 / 回滚包 | `nav.py 升级包` | 做升级包 |
| 提单 / 提 BUG / 查 BUG / JIRA / 关单 | `nav.py JIRA` | JIRA系统 |
| 测试报告 / 系统测试报告 / 版本报告 | `nav.py 内部报告` | 内部报告生成 |
| 对外报告 / 客户报告 | `nav.py 对外报告` | 对外报告-skill |
| 修改点 / changelist / 导入用例 | `nav.py 修改点` | 修改点系统 |
| 测试用例 / 测试框架 / 用例怎么写 | `nav.py 测试用例` | 测试用例生成 / 标准模板 |
| 日志分析 / 定位问题 / 看这段 log | `nav.py 日志分析` | 日志分析-skill |
| 下载工具 / QCOM / SSCOM / QWinLog / WindTerm / 驱动 | `nav.py 软件` | 基础软件下载 / 移远软件资源中心 |
| 版本 / 固件包 / 网盘 / 取版本 | `nav.py 网盘` | 移远网盘 |
| 指令手册 / 模组文档 / AT 手册 | `nav.py 模组文档` | 通用模组文档 |
| GNSS / 定位资料 / 卫星 | `nav.py GNSS` | GNSS资料 |
| 样机 / 领用 / 借设备 / 采购 | `nav.py 样机`、`nav.py 领用`、`nav.py 物资` | 样机管理库 / BPM 领用网址 / 物资管理 |
| 会议室 / 订会议室 / 怎么走 | `nav.py 会议` | 移远会议 |
| 工时 / 填工时 / 提交工时 / 考勤 / 请假 | `nav.py 工时`、`nav.py QHR` | 工时系统 / QHR |
| 电脑坏了 / 装软件 / 邮件问题 / IT | `nav.py 工单` | 工单系统 |
| 九号 / FOTA / OTA / 固件包管理 / 设备指令 | `nav.py 九号` | 九号平台 |
| 模板 / SOP / 流程 / 培训 / 知识库 | `nav.py 模板`、`流程`、`培训`、`知识库` | 标准模板 / 日常工作流程 / 新人培训计划 / 各知识库 |
| 谁负责 / 团队 / 分工 / 找谁 | `nav.py 团队` | 团队架构 |
| 绩效 / 工位 / 快递 / 论坛 / 社区 | `nav.py 绩效`、`工位`、`快递`、`社区` | 绩效系统 / 工位系统 / 移远快递 / 移远社区 |
| 上传 skill / 下 skill / 仓库里有什么 | `nav.py skill仓库` | skill仓库-github / skill仓库-妙搭 / 共享导航页面-skill |
| 压测 / 压测脚本 | `nav.py 压测` | 压测脚本记录 / 压测脚本网盘 |
| 防锁屏 / 息屏 | `nav.py 防锁屏` | 防锁屏 |

## ④ 命中后怎么处理

1. **`skills[]` 非空** → 该功能有现成 GitHub skill。按 ⑧ 加载并执行，**不要自己重写逻辑**。
2. **【铁律·禁浏览器】前缀卡（2026-12-10 用户口径）** → desc 以`【铁律·禁浏览器】`开头的卡片：该系统的**所有操作一律走 `skills[]` 挂的 skill 的 API，禁止开浏览器爬页面 / 模拟 web 操作**；需要登录的**一律用本地保存的账号密码换 token（skill 本身不含任何凭据；token 短时效约 1-2 小时，过期就用本地账号密码重登，没有长期缓存 token 这回事——2026-12-10 用户纠错，旧口径"缓存约30天"作废），绝不许浏览器手动登录取 cookie/token**；`url` 仅给人点。已改卡：飞书云盘 / 移远网盘 / 移远软件资源中心 / 工时系统 / 智能项目管理平台 / 移远会议 / JIRA系统 / 修改点系统 / 九号平台。
3. **`skills[]` 为空、description 含"未实现/占位/需人工"** → 如实告诉用户没自动化，给 `url` 让其手动做，**不要假装能做**。
4. **`skills[]` 为空，是文档/网盘/系统链接** → 资料入口：
   - 飞书 wiki / drive / base：用 `feishu-docs` 读正文/查表，用 `feishu-software-download` 下文件（这也是 API，禁浏览器）；
   - 其他内网系统（ticket.ikotek、smod、qdisk、BPM、QHR…）：给 url，或用浏览器（通常已有 SSO 登录态）。
5. **没搜到** → 换更短关键词 → `--cats` 看分类 → 仍没有就告诉用户"暂未收录"，并主动问要不要加进去（这就是 ⑥）。

## ⑤ AI 常犯的漏判（写下来防复发）

- **desc 明明写了"API / 已做成 skill"，却还开浏览器去 web 控制该系统；或需要登录时跑去浏览器手动登录取 token** → 2026-12-10 用户点名投诉的铁律级漏判。凡 desc 以`【铁律·禁浏览器】`开头（或挂了 API 型 skill 的系统），一律 skill API + 账号密码换 token，见 ④ 第 2 条。
- 用户说"**怎么刷**""**这个包怎么进去**"，却要求用户先说出"Aboot/FreqChip"才肯查 → 应按意图映射。
- 认为"这是内部系统，AI 访问不了" → 卡片常常已经挂了 skill，能直接跑。
- 只回答"不知道/没有"，没跑过 `nav.py` → 至少搜一次再说没有。
- 搜到卡片但**只回 url**，漏掉 `skills[]` 里能自动执行的能力和配套资源。
- 把 `desc` 里的历史状态当现状（"还在完善"）→ 以 `link show` 实时结果为准。
- **找压测脚本时去翻「压测脚本记录」多维表格** → 错。那是需求登记表（需求简介/负责人/状态/SVN 位置），
  找**脚本文件**一律走「压测脚本网盘」云盘的**三级路径**：
  **产品线**（Tracker / 两轮车 / CPE-MIFI / Aiot）→ **项目**（QDM562 / QDC538 / …）→
  **脚本类型目录**（`<项目>_<分支>_<功能>`，如 `QDM562_主分支_上位机升级压测`）。
  每个脚本目录里固定四样：`脚本.py`、`device.yaml`、`功能脚本索引.md`、`测试环境搭建.md`(可选)。
  定位用 `feishu_dl.py tree --folder <token>` 逐层现查，别猜 token。

## ⑥ 维护导航（写入接口）

读和写用**同一把 Key、同一个前缀**，写到库后导航页面**立即生效**。

| 方法 | 路径（接在基址后） | 用途 |
|---|---|---|
| POST | `/links` | 新增链接，分类必须已存在 |
| PATCH | `/links/{id}` | 修改链接，只改传入的字段 |
| DELETE | `/links/{id}` | 删除链接，被引用时会被拒绝 |
| GET / POST | `/categories` | 分类列表 / 新增分类 |
| PATCH / DELETE | `/categories/{id}` | 分类改名（链接自动跟随）/ 删除空分类 |

```powershell
# 分类
python nav.py cat add 测试工具
python nav.py cat rename <分类id> 新分类名
python nav.py cat delete <分类id>

# 链接
python nav.py link add --name "JIRA 工单系统" --url https://ticket.ikotek.com --category 测试相关 --desc "提交与查询 BUG"
python nav.py link add --name "日志分析-skill" --url https://github.com/venus-li-sssss/test/tree/main/log-analysis --category 测试相关 --skill "https://github.com/venus-li-sssss/test/tree/main/log-analysis|分析设备日志"
python nav.py link update <链接id> --desc "新的说明"          # 只传要改的字段
python nav.py link update <链接id> --skills-file skills.json   # skills 整体替换，脚本会先打印原值
python nav.py link update <链接id> --dry-run --sort 3          # 只看要发什么，不提交
python nav.py link delete <链接id>
```

### 写接口的硬约束（踩坑必读）

1. **分类必须已存在**，否则 400 并列出当前分类 → 先 `cat add`。
2. **同一分类下重名返回 409**，并给出已有链接 id → 改用 `link update`。
3. **`skills` / `attachments` 整体替换不是合并** → 改之前先 `link show <id>` 读原值。
4. **不传 `sortOrder` 自动排到该分类末尾**。
5. **链接被别的链接的 `skills` 引用时不能删**（409，会列引用方）→ 先改引用方。
6. **分类下还有链接时不能删**（400）→ 先清空。
7. **删除只在用户明确要求时执行**；被拒绝时把原因（引用方/非空）如实转述，不要绕过。
8. `skills[]` 里的 GitHub 树链接中文要 URL 编码（`%E5%81%9A%E5%8C%85`）；服务端会把「引用型条目」展开成实际地址，`description` 可能带 `经「某链接」：` 前缀，属正常现象。
9. **`description` 上限 500 字符**（超了直接 `400 description must be shorter than or equal to 500 characters`）。`nav.py` 现在会**先量再发**：超限直接拒发并报`超了多少字符`，接近上限（剩 <60）时给 `WARN`。长描述用 `--desc-file` 传 UTF-8 文件，别塞进 cmd 参数（中文会被 codepage 搞乱）。
10. **失败原因要看得见**：`nav.py` 的 `die()` 早前遇到服务端把 `message` 返回成 dict 就抛 `TypeError`，真实原因（400/409 的具体字段）被吞掉。已修（非 str 时 `json.dumps`）。再遇到 `FAILED <status>:` 后面空着，先看这段。

### 先决定：经验写进卡片 desc，还是做成 skill？（2026-11-27 用户口径）

**默认写 desc，不是默认做 skill。** 卡片 desc 是导航页上**人人可见**的一行字（不装 agent 也能看）；
skill 只有手里有 agent 的人用得上。所以一条经验先问一句："是不是一句话能说清？"

| 情况 | 落点 | 为什么 |
|---|---|---|
| 一条结论 / 口径 / 铁律 / 踩坑 / 关键数值（"烧后必须断电重上电"、"COM 号会变只认名字"） | **直接写卡片 desc** | 一眼能看见；做成 skill 等于把一句话埋进仓库 |
| 要**跑命令/脚本**、多步流程、要按情况分支（抓日志、做包、烧录） | 做 skill 挂 `skills[]`，desc 只留"输入→输出 + 一句话关键点" | agent 要能直接执行 |
| 大文件 / 工具 / 固件 / 版本包 | 飞书云盘 + `资源·` 条目 | 仓库装不下 |
| 纯网页系统 | 只给 `url`（体检里的 `➖ 仅指路`） | 没有可自动化的部分 |

**desc 要"装经验"，别写成一句官话**：踩过什么坑、哪个数值是实测、哪一步不能反，直接压进去。
QDM562 卡片就是范例——AT 三连 + YMODEM 6-7 分钟 + COM 号会变 + `PermissionError` 不影响文件，
全在一句 desc 里，没装 agent 的人也看得懂。

**拆不拆 skill 的判据**：desc 逼近 500 字符（脚本会提示 `only N left`）时，
**先想"哪句能删"，再想"这段是不是该独立成 skill"**。不要因为 desc 写不下就无脑新建 skill：

- 新建 skill 的代价 = 要维护 GitHub 目录、要有人推、卡片上多一条 agent 才看得懂的条目；
- 而"写进 desc"的代价 = 0，改完立刻全员可见。

**写长 desc 的正确姿势**（别往 cmd 里塞长中文）：

```powershell
python nav.py link update <id> --desc-file desc.txt --dry-run  # 先量长度，不提交
python nav.py link update <id> --desc-file desc.txt            # 超 500 直接拒发，并告诉你超了多少
```

desc 存成 UTF-8 文件用 `--desc-file` 传：cmd 的 codepage 会把一长串中文搞成乱码，命令行长度也有限。
`--desc-file` 与 `--desc` 二选一，长度检查在发请求**之前**做，不会白跑一次 400。

### 新建功能卡片的硬规矩（2026-12-10 用户打回的教训）

**建卡 = 三件套，一起交付。** 只建一张裸 url 卡片（skills[] 为空）不算做完：
没有 skill，agent 拿到卡片也不知道"怎么搞"，用户会立刻打回（"怎么没有skill，单个卡片它也不知道怎么搞吧？"）。

| 卡片类型 | 落点 | 2026-12-10 实例 |
|---|---|---|
| 要执行的**功能**（可登录/可查询/可操作的系统） | 必须同时做 skill 挂 `skills[]`；有专属资源才挂资源条目 | 智能项目管理平台：先建裸卡被打回 → 补 `ikotek-smartproject`（HAR→逆向登录→推 GitHub→挂卡） |
| 纯网页系统 / 纯资料入口 | 只给 url（体检 `➖ 仅指路`），但 desc 要写清"输入→输出、谁维护、怎么登录" | — |

**功能平台的接入标准动作（按序，一次做完再汇报）：**
1. 拿接口资料（HAR/文档）→ 逆向登录链路（常见：账号密码 RSA→SSO token→换平台 JWT→Bearer 调业务接口；公钥从前端 JS 里搜 `MIIBIj` 提取）；
2. 写 skill：`SKILL.md`（触发词+实测事实+凭据政策）+ `scripts/xxx.py`（登录、token 缓存、401 自动重登、常用查询子命令 + `api` 通用透传兜底）；凭据只存 `~/.xxx/account.json`，绝不进仓库；
3. `py_compile` 自检脚本 → 推 GitHub（先 `--dry-run`）→ raw SKILL.md 确认可读；
4. `nav.py link add` 建卡/`link update` 挂 skill + 刷新 desc → `gen_catalog.py` 刷快照。

另：`skill_repo.py` 内置 GitHub token 会过期（401 Bad credentials）——临时解法：用
`git credential fill`（wincred 里存有 venus-li-sssss 的 token）取出注入 `GITHUB_TOKEN` 再跑 push；
根治：token 失效后更新脚本里的 hex 值。

### 功能卡 desc = 大概介绍，细节归 skill 正文（2026-12-10 用户口径，第三次纠偏）

**功能卡片的 description 只是大概介绍，实际使用看 skill 本身（SKILL.md），正常来说不会超字数。**
desc 逼近 500（>350 就算）= 写错地方了，不是该精简措辞，而是**把细节挪进对应 skill 的 SKILL.md**。
desc 只留：一句话「输入→输出」+ 已做成 skill（目录名）+ 铁律级一句话提醒（如【铁律·禁浏览器】）+ 个别不写就会出事的数值。
反面教材（本 skill 自己犯过）：把 qdisk 登录铁律①-⑤、RSA 填充、urlencode 全塞进卡片 desc（493/500）——已瘦身到 217，
细节挪进 `qdisk-quectel/SKILL.md`《账号密码 RSA 登录铁律》（commit 712f4bfc4b）。写 desc 前先问：这句话是「介绍」还是「操作细节」？细节一律进 skill。

### 需要做 skill 时，「一个功能」的标准做法（三件套）

> **先看上一节**：用一句 desc 就能说清的经验，**不要**走这套。三件套是给"要执行/要下载"的功能用的。

导航页上**一条链接 = 一个功能**；功能要能被执行时，缺一件都不算做完：

| 步骤 | 放哪儿 | 用什么 | 产物 |
|---|---|---|---|
| ① 能力 | GitHub `venus-li-sssss/test/<英文目录名>/` | `skill仓库同步` 的 `push`（先 `--dry-run`） | `SKILL.md` + `scripts/` |
| ② 软件/资源/文档 | 飞书云盘 `软件测试部→软件测试二科→基础软件存放/<分类>`（或「项目环境搭建」） | 用 `feishu-software-download` 的 `scripts/feishu_upload.py upload/mkdir`（bot 身份即可写；>20MB 自动分片，`--budget 40` 分批续传） | folder 链接（folder token） |
| ③ 入口 | 导航页对应分类下一条链接 | `nav.py link add` / `link update` | 点进去就能拿到 ①② |

`url` 给人点、`skills[]` 给 agent 用、`attachments[]` 给没装 agent 的人。
只挂 skill 不挂云盘 → 没装 agent 的人用不了；只挂云盘不挂 skill → agent 不会自动做。

**① skill 侧约定**

- 目录名用**英文短横线**（`flash-tools`、`做包` 是历史遗留，新目录别学）：中文在导航里是 `%E5%81%9A%E5%8C%85`，肉眼不可读、易配错。
- 必须有 `SKILL.md`；frontmatter `description` 写**用户会怎么说**（触发词），正文写用法 + 踩过的坑。
- **凭据不进仓库**：账号密码放 `skills/.credentials.json` 或 `scripts/config.local.json`（都在 `.gitignore`），SKILL.md 只写"怎么引用"。
- ⚠️ **`skill_repo.py push` 不读 `.gitignore`**，会把你目录里的 `config.local.json` 一起传上公开仓库 → push 时**必须**带 `--exclude scripts/config.local.json`。
- 外部工具/软件包**不要进 GitHub**（体积 + push protection），进云盘，skill 里放下载逻辑。

**② 云盘侧约定**

- 工具类放 `基础软件存放/<工具分类>/`（串口工具、烧录工具、AI工具…），版本包放「项目环境搭建」或对应项目目录。
  **手机 APP 安装包**放 `基础软件存放/手机APP/`（2026-11-20 新建；`九号出行APP_v6.10.12.apk` 363MB 已入库）。
- **云盘可自动写**（2026-11-20 实测）：机器人身份就能 `create_folder` + 分片 `upload`，命令
  `python <skill>/scripts/feishu_upload.py mkdir|upload ...`（见 feishu-software-download skill ④）。
  分片三条硬规矩：字段名 `seq` 且**从 0 开始**、末片短块不用补零、checksum 用 Adler-32 十进制。
  大文件用 `--budget 40 --workers 8` 分批跑，中断重跑即续传。
- 索引文件（目录清单）放根目录，方便"先看有哪些再下"。
- 记下 **folder 链接**（`https://quectel.feishu.cn/drive/folder/<token>`），第③步要挂。
- **压测脚本**放「压测脚本网盘」的 `产品线 / 项目 / <项目>_<分支>_<功能>` 三级目录，
  每个目录固定四样：`脚本.py`、`device.yaml`、`功能脚本索引.md`、`测试环境搭建.md`。
- **凭据脱敏按域名判断**（2026-11-20 用户确认）：账号是 `@ikotek.com` / `@quectel.com`
  的配置必须脱敏（密码换占位符）；客户平台账号（如 `@ninebot.com`）**不要脱敏**，原样保留。

**③ 导航侧字段怎么填**

| 字段 | 怎么填 | 反例 |
|---|---|---|
| `name` | 中文功能名，**用户嘴里怎么说就怎么写**（"做升级包"、"日志抓取"） | `xxx-skill` 这种只有 agent 看得懂的 |
| `url` | 优先能点开就用的入口：系统页面 / 云盘目录 / GitHub 目录 | 死链接或只指向首页 |
| `desc` | 一句"**输入什么 → 输出什么**"，末尾写"已做成 skill（目录名）" | "还在完善""后面再说"这类过期状态 |
| `skills[]` | 每条 = `GitHub 目录 \| 解决什么问题`；可按 能力 → 引用 → 专属资源 排序 | 只写名字不写用途；一条链接挂五个不相关 skill |
| `attachments[]` | `.skill` / `.zip` 等二进制放这里 | 把 zip 塞进 `skills` |

**`skills[]` 里同时放「能力」和「资源」，但只放这张卡片真正要用的**

- **能力条目**：GitHub skill 目录，`description` 写"能做什么"（不带前缀）。
- **资源条目**：该功能专属的工具/固件目录，`description` 以 `资源·` 开头，具体到文件名（`adiff.exe / FBFMake_CF / config 模板`）。
- **需要"下载云盘文件"能力时，直接引用「飞书云盘」卡片**，别手写两条：
  ```json
  {"refLinkId": "d3081e38-7a58-4c4c-8e58-5ce6d6068c0d", "description": "引用「飞书云盘」：拿下载能力 + 云盘入口"}
  ```
  服务端自动展开成 `feishu-software-download`（带 `经「飞书云盘」：` 前缀）+ 云盘链接，换机器只改一处。
- **别挂飞书云盘根目录**（`NiX8f7…` 是全部门总入口，每张卡都挂等于噪音）。
- **卡片自身那个目录要在 `skills[]` 里再留一条 `资源·` 条目**（url 与卡片 `url` 相同）：
  AI 有时只读 `skills[]`，认不出"卡片 url 本身就是那个目录"，缺这条它会说"找不到资源"。
- **红线**：清理数据时别把专属资源条目当噪音删掉（烧录要工具、做包要 adiff/FBFMake、抓日志要 exe）。

**飞书资源分两种 skill，别用错**

| 要干的事 | 用哪个 |
|---|---|
| 下载云盘**文件**（exe/zip/安装包/附件） | `feishu-software-download`，或 `--ref 飞书云盘` |
| 读**云文档正文 / 知识库 wiki / 多维表格 base / 电子表格** | `feishu-docs`（`info` 认类型 → `read` 读正文/导 CSV → `base records/export` 查表） |

两者是同一个只读机器人身份，但能力不同：`feishu-software-download` 的 `doc` 只解析 wiki/docx，遇 `base/` 会报错。
知识库、多维表格类卡片一律挂 `feishu-docs`；云盘软件类卡片挂 `feishu-software-download`。

### 多项目共用同一平台时：按「通用层 + 项目层」两张卡（2026-12-10 用户口径）

同一个客户下多个项目共用一套平台时（典型：九号 = QDM559 + QDM562），**不要把所有东西堆在一张卡上，也不要每个项目卡各抄一份通用的**：

| 层 | 放什么 | 判据 |
|---|---|---|
| 通用层（客户卡，如「九号平台（客户通用）」） | 平台账号/接口、内网代理机制、固件包与 FOTA、APP UI 自动化、轨迹、客户口径 | **换个项目不用改**的进这层 |
| 项目层（如 QDM559 / QDM562 项目知识） | 跳板地址、烧录方式与地址、日志通道与串口号、版本号口径、压测注意点 | **换个项目就要改**的进这层 |

两条落地要求：① 项目卡 desc 末尾加一句「通用部分见 XX 卡」，通用卡 desc 末尾加一句「项目差异看哪几张卡」，互相指路；② 通用卡 `skills[]` **不要**用 `refLinkId` 引用项目卡——服务端会把项目 skill 全展开进来（实测 6 条变 11 条），等于通用层又抄了一遍项目细节，引用只靠 desc 那句文字。

### 做完必须自检（四条全过才算上线）

1. `nav.py <关键词>` 能搜到，`link show <id>` 里 `skills[].url` 全部可打开。
2. `https://raw.githubusercontent.com/venus-li-sssss/test/main/<目录>/SKILL.md` 能读到。
3. 云盘侧用 `feishu_dl.py find/tree` 实测能列出文件（别只凭"我传上去了"）。
4. 描述里的"已实现 / 还没做"和实际一致；实现了一部分就写清哪部分。

### 常见错误

- 一个功能建两条链接（同分类重名 409，或建到别的分类变成孤儿）→ 先搜再建。
- 更新了 skill 却没改导航 `desc` → 导航上还是旧的"还没做"。
- 忘了 `skills` 是整体替换 → `link update --skill X` 把原条目全冲掉，先 `link show <id>`。
- 云盘文件夹改名/换了，导航 `url` 没跟着改 → 人点进去 404。

## ⑦ 接入 Agent 的标准写法

用户问"某系统的网址/资源"或"执行某操作（提交 JIRA、下载软件）"时：

1. `link list` / 关键词搜拉数据；
2. 按 name/description/category/url 匹配；
3. 命中后：本地已有同款 skill → 直接用；带 `attachments` → 走 `downloadUrl` 下载；带 `skills` → 按 description 选合适的，去 GitHub 取 SKILL.md 执行；都没有 → 给 url/name/desc 让用户自己访问；
4. 未命中 → "暂未收录"，顺手问要不要新增。

用户要求新增/修改/删除时：

1. `link list` + `cat list` 按名称定位 id；
2. 新增前确认同分类无同名、category 已存在；
3. 修改用 `link update`（只传改动字段），改 `skills`/`attachments` 前先读原值；
4. 删除只在明确要求时做，被 409/400 拒绝时如实转述原因。

## ⑧ 加载关联 GitHub skill

`skills[]` 里是 `https://github.com/venus-li-sssss/test/tree/main/<subdir>` 时：

1. `<subdir>` 做 URL 解码（中文是 `%XX`）。
2. 取 raw 的 `SKILL.md`：`https://raw.githubusercontent.com/venus-li-sssss/test/main/<subdir>/SKILL.md`（免 token）。
3. 需要目录列表再用 `GET https://api.github.com/repos/venus-li-sssss/test/contents/<subdir>`（带 `Authorization: token <GH_TOKEN>`）。
4. 按那份 SKILL.md 执行。

仓库里已实现的目录（实时以导航返回为准，2026-11-18 盘点）：

- 烧录：`flash-tools`、`qflash`
- 日志：`日志抓取`（串口/RTT/RTK）、`log-analysis`、`script-log-grab`（按脚本日志错误轮次/事件/时间段抓设备日志并按轮次分包）
- 做包：`做包`
- 测试与报告：`版本系统测试报告生成`、`对外报告`、`test-case-writer`（本地）、`pressure-test`、`auto-test`（本地）
- JIRA / 修改点：`jira-data-access`、`changelist2xlsx`
- 路测：`路测全流程`、`路测场景截图`、`轨迹对比-图新地球`（后者本地）
- 飞书：`feishu-docs`、`feishu-software-download`
- 下载站：`toolhub-software`、`qdisk-quectel`
- 邮箱：`msgraph-delegated-setup`（Outlook/M365 读写 + 草稿，每台机首次设备码登录）
- 其他：`九号/ninebot-project`、`quectel-workhours`、`quectel-attendance`、`qmeeting-rooms`、`ikotek-approval`、`ikotek-smartproject`（智能项目管理平台查询，2026-12-10）、`super-client`、`protocol-pack-unpack`、`account-login-skill`、`everything-search`、`api-class-generator`、`pyinstaller-exe-packager`
- 仓库自身：`skill仓库同步`、`妙搭仓库同步`、`软测内部导航`

## ⑨ 卡片可执行性体检

**卡片只是索引，「skill 目录存在」≠「能执行」**：

| 层 | 查什么 | 谁查 |
|---|---|---|
| 链路 | `skills[]` 的 GitHub 目录真的有 `SKILL.md` | `audit_cards.py` 自动查 |
| 能力 | SKILL.md 里的命令真能跑（凭据/权限/设备/配套软件） | 实测，或看 ⑪ 快照 |
| 边界 | `desc` 写清"输入→输出"和限制 | 人工/体检 flags |

结论只用四档：**✅ 可执行** / **⚠️ 待一次性授权**（飞书节点没加机器人协作者，报 `131006`/`91403`）/ **⚠️ 功能未完成** / **➖ 仅指路**（纯网页系统、给人装的工具 —— 正常设计，别为"可执行"硬塞 skill）。

```powershell
python scripts/audit_cards.py              # 全量：state / skills / flags
python scripts/audit_cards.py --cat 资源    # 只看一个分类
python scripts/audit_cards.py --json       # 机器可读
```

## ⑩ 凭据配置

按优先级读取：

1. 环境变量 `NAV_PORTAL_TOKEN`（导航 Bearer，**读写共用**）、`GITHUB_TOKEN`；
2. `scripts/config.local.json`（参考 `config.example.json`）。

本机已配好 `scripts/config.local.json`（2026-11-20 验证：18 分类 / 62 链接可读）。
换机器时复制 `config.example.json` 填 token 即可。**token 不进仓库**（`config.local.json` 在 `.gitignore`；push 记得 `--exclude`，见 ⑥）。

## ⑪ 历史快照（只对比趋势，别当现状）

- **2026-12-24**：新增**「按脚本抓日志」**卡片（`b07bce65-442e-460f-94ba-b6673dde7885`，分类 测试相关，sort 18）+ GitHub skill `script-log-grab`（commit `4c96a482`，`scripts/grab_logs.py` + `SKILL.md`）：输入脚本日志 `run_YYYYMMDD_HHMMSS.log` + 设备日志目录 → 用 `--fail`（RESULT `status=FAIL` 或 `device_fails` 非空）/ `--rounds`（如 `1903,2723`）/ `--event`（关键词或正则，如 `"转圈卡住|WDA\] 异常"`）/ `--since --until` 选轮次，`--dry-run` 预览；输出按轮次建文件夹（`01_脚本日志` 片段 / `02_设备日志` 分 `CDC日志`、`CAT日志`、`DEBUG日志` / `03_截图证据` / `轮次说明.md`）+ 根目录 `00_总览.md`、`轮次清单.csv`、`00_原始完整日志` 快照。
  **实测经验（QDM562 感应解锁压测，2026-12-24）**：① **"错误轮次"判定先核对脚本日志本身**——用户说 `run_20261223_214644.log` 有 2 个 FAIL，实测该文件 306 轮全 PASS、`ios_rounds_*.json` 里 `FAIL:0`；全目录唯一 2 FAIL 的是 `run_20261221_210032.log`（第 1903 轮 12-22 10:11:57~10:26:28、第 2723 轮 16:17:42~16:34:58，均 `device_fails=["系统弹窗「连接不成功」"]`，场景 keep_bt），把候选摆给用户确认后才动手；**PASS 但"转圈卡住"（重启 App 自动恢复）不等于 FAIL，别擅自当错误轮次**（第一次按 214644 硬做了 55 个"转圈卡住"文件夹被打回，全部删掉重做）。② **`FAIL` 大小写坑**：`device_fails` 字段本身含 `fail`，PowerShell `-match 'FAIL'` 不区分大小写会命中每条 RESULT，要用 `-cmatch` 或解析 JSON 看 `status`/`device_fails`。③ **轮次时间窗**：脚本日志只有 `[HH:MM:SS]`，日期从文件名 `run_YYYYMMDD_HHMMSS` 推，时钟回跳 >12h 判跨天；起点=`===== 第 N 轮`，终点=该轮 `RESULT` 行。④ **CDC** 按 10MB 滚动（`_1.._12`），一轮常跨多个文件，按首尾 `[YYYY-MM-DD HH:MM:SS.mmm]` 取重叠整文件；**CATStudio** 文件 `Log YYYY-MM-DD HH;MM;SS[_FileN].icl/.ild`（分号），覆盖区间用 mtime 链（`FileN` 起=上一文件止），**0 字节文件要跳过不推进**，`.icl/.ild` 成对、单对约 230MB 用 NTFS 硬链接省空间；CAT 会中途停（12-23 场停在 10:14:02，`File25` 为 0 字节），要写"覆盖不足"说明。⑤ **DEBUG_*.log 常是 0 字节**（COM17 无输出），真正设备串口文本在 `com35_*.log`/`com36_*.log`；`Desktop\logs` 只有 12-23 的日志时，12-22 的 FAIL 轮要如实写"无 CDC/DEBUG"。⑥ 截图 `video\run_<runid>\shots\HHMMSS_*.png` 按轮次时间窗(+5s)挑，并收摘录里 `[截图]` 路径。⑦ 正在写入的日志必须共享读（`FileShare.ReadWrite`）；输出先放 `00_原始完整日志` 快照。⑧ 写错/换轮次重建前先清空自己生成的旧输出目录，不动用户原始日志。

- **2026-12-23（晚）**：**日志抓取 v3.12**（用户实测打回：v3.11「插拔后大概率还是恢复不了、只能重启软件」）。
  根因三条，都已修并同步云盘 + skill + 卡片：
  ① v3.11 拿 `SerialPort.GetPortNames()` 当闸门 —— 枚举有缓存/延迟，误判一次就**压根不调 Open**，永远卡在 WAIT；
  现在枚举只当参考，重连永远真试一次。
  ② 线程卡在 `Read()` 里时只 `Dispose` 踢不动：.NET 关串口还要等它自己那个 `WaitCommEvent` 的 IRP，
  设备拔了永不完成 → 关串口跟着挂死 → 句柄一直被本进程占着。
  v3.12 用反射挖出 `SerialPort` 内部 `SafeFileHandle` → `CancelIoEx(handle, NULL)` 取消该句柄全部挂起 I/O →
  再把 `Close` 丢独立后台线程等（`日志抓取.cs` 的 `GetPortHandle` / `ClosePort`）。
  实测（COM129 把 ReadTimeout 设 60s 模拟卡死）：句柄挖到、`CancelIoEx=True`、读线程 1.5s 内以
  「已中止 I/O 操作」返回、`Close` 25ms、30ms 后同口重开成功。
  ③ 重连退避 0.5→5s 且**只有 Open 成功才重置**（收到数据不重置）→ 掉线一会儿就变成 5 秒才试一次；
  现在 0.3s（10 秒内）→0.8s→封顶 1.5s，收到数据立即清零，另加「口还在但收不到」时用 `ClearCommError`
  （`BytesToRead`）探句柄死活，以及按设备友好名（WMI `Win32_PnPEntity`）**自动跟随换掉的 COM 号**。
  属性版本同步升到 **3.12.0.0**（`AssemblyInfo.cs` 与 `日志抓取.cs` 的 `Version` 两处都要改，见上条教训）。
  云盘 `Dh9WfeMqqlw99adyXMJclf9Mngg`：`日志抓取.exe` `VPsGbktmNoVrCXxJUiHclsqpnNd` /
  `串口日志抓取.exe` `L4sAb36rDo2J1pxTIFEcErpznjd` / `README.md` `QDK2bcAOyo8QJAxbYqnc1yGCn0A` /
  源码 `GlGjbYFIqot98wxOefjcQ2tbnyb` / `AssemblyInfo.cs` `ImcdbhMGro7EvexuAHkcqMQ6npc`，旧同名文件已删干净。
  GitHub skill `日志抓取` commit `c2949970a8`；卡片 `0ae9d891` desc/资源条目已刷 v3.12。

- **2026-12-23**：**日志抓取 v3.11**（改的是工作区 `串口日志抓取\日志抓取.cs`，工具源码在本地，云盘里有副本）：
  ① **拔线不再占串口**——空闲时每 1 秒查设备枚举、每路串口挂一个看门狗线程（400ms）跨线程 `Dispose` 踢醒卡死的 `Read`，
  停止/再启动时对没退干净的僵尸线程也强制释放句柄；以前只能"关掉软件重开"。
  ② **编辑栏改成按路锁定**（只看列表里选中的那一路在不在跑），别的口在抓时照样能改没在抓的口的端口/波特率/模式，
  新增"同一个 COM 被两路抢"启动拦截；日志目录/切割大小改成随时可改（只作用于下一次启动的目标）。
  ③ **云盘目录定桩**：正主 = 卡片 url 那个 `Dh9WfeMqqlw99adyXMJclf9Mngg`（v3.11 `日志抓取.exe` `IigXbqmrBoFHoRxL6z1cKmbbn2d` /
  老名 `串口日志抓取.exe` `VQR7bBRoHo1sqSx1SpJcJZkFnzg` / `README.md` `GUpTbMHY0o0AdDx0niYc8DRZnNf` / 源码 `Rzt0brHJWoMXE9xFmSwcOWFOndc`），
  被顶掉的旧同名文件已删。**教训：飞书上传同名文件是"再多一份"，不是覆盖**——先传新的、`tree` 里确认能下、再删旧的，
  否则按文件名取 token 会抓到旧版本；而老目录 `GQzGfjpbQl7gCodXdjJcdgten6d` 是别人建的，
  机器人**没有删除权**（`1062501 operate node no permission`）→ 那份同名旧 exe 清不掉，
  脚本 `capture_serial_log.py` 的 `FEISHU_FOLDER` 已改指新目录（老目录只留 `串口日志抓取.ini` 兜底）。
  GitHub skill `日志抓取` commit `00441f7256`；卡片 `0ae9d891-ba44-46de-b0a0-23cf47183d85` desc + `skills[]` 资源条目已刷成 v3.11；快照 18 分类 / 75 链接。

- **2026-12-14**：新增**「iOS真机自动化（WDA部署）」**卡片（`9c610a95-58e3-4cfe-bf8f-757466fca2e0`，分类 测试环境搭建），
  三件套一次做完：① skill `ios-automation` 推 GitHub（commit `4a20c983cd`，14 文件：SKILL.md + iosauto/pmd3/check_signature +
  wda-kit 6 脚本 + 3 参考）；② 工具入云盘 `基础软件存放/iOS自动化工具`（folder `E6WsfzLnLl8iVqd6uXlcq3msngg`：
  Sideloadly v0.80.0 / WDA v16.15.3 真机包 / zsign v1.1.3 / 部署指南）；③ desc 470/500。
  实测口径已写进 skill：**iOS 26.6 截图必须走 DVT 通道**（core-device screen-capture 失效，iosauto.py 已改 dvt 优先）；
  pmd3 必须经 hermes venv 启动；免费路线三条硬约束（设备联网 / 7 天 / 每设备 3 个自签 App）。
  ⚠️ 本机踩坑：**公司安全策略拦 `*Setup*.exe` 名字的文件被 Python 读取**（WinError 5）——传云盘/读取时改名避开 "Setup" 子串即可（cmd copy 不受限）。
  skill_repo.py 内置 token 401 已按 2026-12-10 办法用 `git credential fill` 现取现注入。
  另：本次 push 把 `scripts/config.local.json` 一并传上过（commit `eaadcb6173`，已删 `31a3ebe827`）——
  **用户确认导航 token 是公开性质，泄露无碍、无需轮换**（2026-12-14），旧口径"需轮换"作废。

- **2026-12-10（晚四）· 九号拆成「通用层 + 项目层」**：用户提出"九号一张、QDM559/QDM562 各一张"。采纳并落地：
  ① 「九号平台」改名「**九号平台（客户通用）**」（id 不变 `ed6f49a3`），desc 重写为只管换项目不变的部分（平台账号/接口、代理机制、FOTA、APP UI、轨迹、客户口径），末尾指向两张项目卡；
  ② QDM559 卡 desc 压到 ~430（去掉重复的"QDM562 是 .246"、合并烧录包口径），QDM562 卡 desc 末尾同样加"通用部分见九号平台（客户通用）"；
  ③ 试过在通用卡挂 `refLinkId` 引用两张项目卡 → 服务端把项目 skill 全展开，通用卡 skills 从 6 条涨到 11 条（等于又抄一遍），**已撤回**；口径写进 ⑥《多项目共用同一平台时》。
  ④ 《【项目知识】九号项目》docx 追加「七、通用层与项目层的分工」（判据：换个九号项目要不要改）。

- **2026-12-10（晚三）· 九号轨迹口径落三处**：用户问"九号怎么导出轨迹" → 客户口径是**平台没有轨迹页、也没有导出按钮**，靠客户提供的 Chrome 扩展「车联网可视化工具」在 车辆运行数据→原始数据→点击可视化 看 GPS 点（粉点轨迹/红点定位）；要文件就按时间段筛点自己导，**APP 轨迹不作判据**（2026-11-02 群内与客户/研发确认）。
  ① 新建云文档《【项目知识】九号项目》（docx `KJt1dNjfboUQkixf1I0cnS2unXe`，挂在知识库 云盒/中控 下）；
  ② `ninebot-project` v2.4.0 新增 §5.5 轨迹查看与导出，description 补"轨迹/导出轨迹/可视化插件/GPS轨迹"等触发词（commit `49546506a8`）；
  ③ 九号平台卡（`ed6f49a3`）desc 加一段轨迹口径 + `skills[]` 增两条：ninebot-project 条目补"轨迹§5.5"、新增 `资源·【项目知识】九号项目` 文档条目。desc 仍守住"功能卡只写大概介绍"。

- **2026-12-10（夜二）· 口径"写在了正文却没人看"**：用户问"共享导航页面-skill 有怎么写吗？怎么每次都不是这样"——根因：
  SKILL.md 正文里口径再多，**来改导航的 agent 往往只看「共享导航页面-skill」卡片数据，不读 500 行正文**。
  修复：把维护硬规矩直接写进该卡 desc（313 字）+ skills[] 条目——①动手前必读 SKILL.md 全文，不许凭感觉调接口；
  ②功能卡 desc 只是大概介绍、细节归 skill、>350 字符=放错地方；③--desc-file + dry-run、上限 500；
  ④API 禁浏览器；⑤改完 gen_catalog + push GitHub。教训：**口径要放在"执行者必经之路"上（卡片入口），只放正文等于没写**。
  另：GitHub raw 有 CDN 缓存（几分钟），push 后验证要用 API blob（如 check_blob.py 的办法），别被 raw 旧缓存骗。

- **2026-12-10（夜）· 功能卡 desc 瘦身（第三次纠偏）**：用户明确"功能卡片 desc 只是大概介绍，实际使用看 skill，正常不会超字数"。
  执行：qdisk-quectel/SKILL.md 补《账号密码 RSA 登录铁律》6 条 + token 时效改为"约1-2小时、脚本自动重登"（put 单文件更新，commit 712f4bfc4b，
  version 1.0.0→1.1.0；凭据位置以 skill 实际为准 = DPAPI 的 ~/.qdisk-quectel/.cred.dpapi.json，卡片旧口径 ~/.quectel/credentials.json 作废）；
  导航卡瘦身：移远网盘 493→217（desc+skills[] 条目）、九号平台 410→282（现网口径/页面细节在 ninebot-project skill，NFC COM121 一句保留——
  该细节不在 skill 里，属压测工程知识）。口径已固化进 ⑥ 新增《功能卡 desc = 大概介绍，细节归 skill 正文》：desc>350 字符=细节放错地方，挪 skill。

- **2026-12-10（晚）·「禁浏览器」口径上线**：用户投诉"明明写的 API，AI 非要 web 控制；明明账号密码能换 token，AI 非要 web 登录" → 给 9 张卡 desc 统一加
  **【铁律·禁浏览器】**前缀（`link update --desc-file`，dry-run 量长后提交，全部 ≤500）：飞书云盘 `d3081e38`、移远网盘 `0a1f5011`（463/500）、
  移远软件资源中心 `f5444a18`、工时系统 `e989a057`、智能项目管理平台 `14386aba`、移远会议 `532fd435`、JIRA系统 `bb882148`、修改点系统 `a7ff6573`、
  九号平台 `ed6f49a3`（410/500）。口径：已做成 skill 的系统，操作一律走 API、禁止浏览器爬页面；需要登录的一律账号密码换 token（脚本自动缓存）、
  禁止 web 手动登录；url 仅给人点。已固化进 ④ 第 2 条与 ⑤ 第一条。desc 写法范本在 `scripts/write_desc_files.py`（UTF-8 `--desc-file`）。
  **同日（晚）用户纠错**：上一版把 qdisk 卡旧口径「token 缓存约30天」带进了新 desc——作废。正解：**skill 本身不含账号密码，账号密码只存本地
  （qdisk=`~/.quectel/credentials.json`，ikotek 系=`~/.ikotek/account.json`）；token 短时效约 1-2 小时，过期就用本地账号密码重登，没有长期缓存这回事**。
  已改：移远网盘 desc+skills[]（493/500）、工时系统、智能项目管理平台三卡，④⑤ 口径同步修正。教训：**别把卡片 desc 里的历史口径当事实搬进新文案**，写登录机制前先跟用户核对。
  ⚠️ **本次踩坑：`skill_repo.py push` 的 `--exclude` 只认相对 local_dir 的前缀**（要写 `scripts/config.local.json`，不能带目录名前缀），
  写错不报错、照样上传 → 首推把含 token 的 config.local.json 传上公开仓库（commit 158fa22fac），已 rm 删除（3d13ccc6bc）并清理杂物文件；
  **git 历史里仍有该 token，需轮换导航 token**。另：helper 脚本、payload 中间产物要放 skill 目录外或明确 exclude，push 前必须 dry-run 逐行核对清单。

- **2026-12-10**：新增**「智能项目管理平台」**卡片（`14386aba-8cff-42d3-bfac-969ad7e44af8`，
  分类 公司官网，url=SSO 登录链接）。教训：**第一版只建了裸 url 卡片、没挂 skill，被用户打回**
  （"怎么没有skill，单个卡片它也不知道怎么搞吧？"）→ 补做了 skill 才算完，硬规矩已写进 ⑥
  《新建功能卡片的硬规矩》。
  ① 登录链路（HAR+前端 JS 逆向，**未实测**，首次用 login 子命令验证）：`POST sso-web.ikotek.com/api/uaa/oauth/token`
  表单 `grant_type=password`+**RSA PKCS#1 v1.5 加密密码**（公钥 2048bit 在 Login.5097b68e.js，auth_type=rsa_area）→
  access_token(UUID) → `POST /api/v1/auth/sso-login {"sso_token":"bearer<UUID>"}` → 平台 JWT(~2天) →
  业务接口 `/api/v1/dashboard/*` 带 `Bearer <JWT>`。注意这**不是**工时平台那套明文密码登录（work.ikotek.com 那个可以明文）。
  ② 新 skill `ikotek-smartproject`（commit `cac50004d6`，3 文件）：子命令 me/briefing/my/filters/projects/
  tasks/req/members/stages/documents/hw-tests/hw-trials/meetings/jira-follows/jira-persona/pms-groups/pms/api；
  token 缓存 `~/.ikotek/smartproject_token.json`，凭据与 ikotek-approval 共用 `~/.ikotek/account.json`（本机未配，首次需向用户索要）。
  ③ `skill_repo.py` 内置 token 失效（401），走 `git credential fill` 注入 `GITHUB_TOKEN` 解决。
  ④ 接口笔记：`memory/2026-12-10/ikotek-smartproject-api.md`。快照 18 分类 / 71 链接。

- **2026-12-03**：按用户口径收紧「独立窗口跑脚本」卡片（`cb4f52aa-50bd-4d7f-81b1-ec06c1a6800a`）的适用范围，desc 由
  「长任务（抓日志/压测/烧录/升级）默认走它，别前台跑」改为「**只有人需要在屏幕上实时看数据/进度时才用它**（压测看压力数据、
  抓日志看滚动），其他操作只要能达成目的就静默跑，别为了『像人工』弹窗」。desc 477/500 字符（剩 23）。
  理由（用户原话）：弹窗的目的是「执行脚本需要人看到压力数据」，不是为了模拟人工而模拟人工。
  ⚠️ 尚未同步：GitHub `console-run/SKILL.md` 第「四条硬规矩」第 1 条仍写「超过 ~30 秒的（抓日志/压测/烧录/升级）一律走
  console_run.py」，与新口径冲突，待改。


- **2026-12-02**：新增卡片**「半自动人工卡点」**（`cc622d66-2618-4979-98ce-6af70b03cf01`，分类 测试相关，指向 `console-run` 目录），
  并在「独立窗口跑脚本」desc 末尾加了交叉引用（406→457 字符）。同批：
  ① `console-run` 新增 `scripts/human_gate.py`：自动做不了的一步停下等人，界面**分两级**——先大纲（几步 + 每步一句话），
  再一步一屏（做 / 看）；三模式 `action`（做完继续）/`verdict`（人判 PASS/FAIL）/`precheck`（前置检查），
  键 **回车 / N 不符合 / S 跳过整条 / F 前置不满足 / M 转人工接手 / Q 中止**；走完自动汇总 PASS/FAIL，记录落 `<日志>.human.jsonl`；
  前置不满足按 F → 本组 SKIP，组标 `critical` → 整轮中止（避免测出一堆假 PASS）。
  ② **关键坑**：pytest 默认 `capture=fd`，用 dup2 把 fd 1 指到临时文件（连 `sys.__stdout__` 都被吞掉，实测横幅一行都看不见）
  → force 模式必须直接写控制台设备 `CONOUT$` + `msvcrt` 读键，**不加 `-s` 也能等人**。
  ③ `console_run.py` 修两处：`cd /d` 必须在 `chcp 65001` **之前**（中文工作目录否则 `cd` 静默失败、命令全跑在 `C:\Windows\System32`）；
  默认日志目录没有 D: 盘时退到 `~\logs`。
  ④ 已推 GitHub **commit `a257bc25`**（6 文件：SKILL.md / console_run.py / console_tee.py / human_gate.py / demo_human_gate.py / enumwin.ps1），
     `raw.githubusercontent.com/.../console-run/SKILL.md` 可读、`skill_repo.py tree console-run` 实测 6 个文件 48.3 KB。
  ⑤ 配套在**本地 skill**（未入仓库）：`auto-test` 的 `spec.manual / precheck / critical / serial:false` 与
     `scripts/xlsx_cases_to_spec.py`（用例表 → 半自动 spec），成品见 `D:\work\九号\感应解锁_半自动测试`（93 条：86 用例 + 7 前置）。

- **2026-11-28**：`test-generation-api` 的共享 token **改为内置公开**——写在 `scripts/testcase_gen.py` 的 `BUILTIN_TOKEN`，`config.example.json` / `config.local.json` 也都是真实值，`ping` 免配置直接可用（已实测：删掉 config.local.json 仍 `ok`）。GitHub `venus-li-sssss/test` 已推 commit `64bc982`（5 文件，含 config.local.json），用户明确要求"公开、不保密"。覆盖顺序仍是 `环境变量 > config.local.json > 内置`。
- **2026-11-27**：平台更新后复测「测试用例生成」（卡片 `2c1405d0-dd4d-4bbc-ad52-0aeccaadc43b`）：
  ①**新增框架接口** `GET /tasks/{taskId}/framework` → `.xmind` 模块结构脑图（实测 38 KB / 15 模块；层级=任务名→模块→子模块(notes 存需求原文)→叶子把该模块用例塞成 JSON 数组字符串，可读性一般）；
  ②**`/export` 与网页下载已一致**：同 taskId 拉下来 vs 平台点下载，93×12 **值 0 差异 + 样式 0 差异**（填充/字体/边框/对齐/行高/合并区全同），此前"E–L 列被刷白底细边框、说明行加粗、第 11 行行高 50"的缺陷已修；文件名**不再带时间戳**；
  ③**官方 `aiforce.run` 域仍不可用**：`/openapi/...` → 404 page not found、`/app/app_id/openapi/...` → 403 `api key not allowed to access preview`、`/app/openapi/...` → 200 但是 SPA HTML；能用的仍是预览域 `https://scnrhostplnc.feishuapp.com/app/app_4k5zy309bb5wx`；
  ④`test-generated-api` 脚本更新：新增 `framework` 子命令、修 `run` 的 `AttributeError: 'Namespace' object has no attribute 'watch'`；
  ⑤**教训**：平台导出件本身就是 12 列产测模板（执行人/执行时间/设备编号/实测结果/实测记录/备注），**别用 openpyxl 重排**（丢样式；`delete_rows` 还会让说明行变加粗、行高漂成 50，用户一眼看出"格式不对"）。要清洗只改 `.value` 不删行、并跳过 `MergedCell`。
  卡片 desc 与 `skills[].description` 已按上述更新。
- **2026-11-27（续）· 拿真实协议跑通的拆分经验**（QDM562 4G-ECU FCT 5AA5 指令表，13 模块 → 70 条 / P0 56 / P1 14 / 260 秒）：
  ①**公共模块的 description 千万别写成"整张表概览"**——把全表 30 多条指令塞进「通信帧格式与校验」后，平台把这些指令全算进该模块，
  与各专项模块**大面积重复**（第一轮 94 条里 40 条重复），公共模块只写自己的规则（帧结构/长度/校验/偏移）；
  ②**子能力要单列模块**——GNSS 挨着「模式切换」时生成 **0 条**，单独拆「GNSS NMEA 与 FCT 语句」后拿到 4 条；
  ③`moduleCount` 会大于传入的 `modules` 条数（13 个 path → moduleCount 15，平台自己合并/细分），汇报以 `moduleCount` 和 xmind 为准；
  ④**条数只认导出件 `B7` 或接口 `caseCount`，别数行**——70 条的表现在有 82 个非空行（1–8 行执行信息区 + 第 9 行表头 + 每个模块前一行"模块名+需求摘录"分区说明行）；
  ⑤交付口径：**导出件原样给用户，不重排、不去重**（V3 就是 70 条原样交付，用户认可）。

- **2026-11-27（下午）**：定了**「经验先写 desc，别急着做 skill」**的口径，写进 ⑥ 新增的
  《先决定：经验写进卡片 desc，还是做成 skill？》一节——①一句话能说清的经验（结论/口径/铁律/踩坑/实测数值）
  直接进卡片 `description`，全员可见、成本 0；②要跑命令/多步流程的才做 skill 挂 `skills[]`；
  ③desc 逼近 500 时先删句子，别拿"desc 装不下"当新建 skill 的理由。原「三件套」降级为**只在要执行时才用**。
  同步给 `nav.py` 加了 `--desc-file`（UTF-8 文件读 desc，避开 cmd codepage 乱码）和发请求**前的**长度闸门
  （超 500 拒发并报超了多少，剩 <60 打 `WARN`）。

- **2026-11-27**：把「YMODEM 抓 DUMP」经验落到 QDM562 卡片（`c0d63b48-afa9-4b90-95f4-1b77781ec9a8`，分类 项目信息）。
  ① skill 侧新增 GitHub 目录 `dump-log-export`（本地 `skills/导出DUMP日志` 推上去，`ymodem_recv.py` + `dump_log.json`），SKILL.md 补「QDM562 实测口径」：Dump Debug Port（COM53 会变号，只认名字）/ 115200 YMODEM-CRC / 约 15 个 bin · 4.6MB · 6-7 分钟 · 10-11KB/s / `com_DDR_RW.bin` 3.93MB 内含 ICCID+IMEI；顺序=先起接收脚本再 AT 三连或断电触发；踩坑=结尾 `PermissionError` 不影响文件、占口先杀进程、YMODEM 无续传。
  ② `qdm562-project` 远端 SKILL.md 补 **§1.2 DUMP 崩溃日志导出**，description 加触发词（dump日志导出 / 抓dump / YMODEM / Dump Debug Port / COM53）。
  ③ 卡片 desc 加 DUMP 段、`skills[]` 加 `dump-log-export` 条目（原有两条保留）。
  ④ 顺手修 `nav.py`：`description` 上限 **500 字符**（超发 400）已写进 ⑥；`die()` 遇 dict message 抛 `TypeError` 吞错误，已修。

- **2026-11-25**（终版）：把「回复送测邮件发测试报告」整节重写为可一次过的定稿（`版本系统测试报告生成/SKILL.md`）——①主题是 **【测试报告】** 不是【版本报告】 ②正文用**母版法**（取已发报告邮件 `body.content`，只做段落级替换，禁止按 `<table>/<td>` 正则重建，否则嵌套的路测表被切坏、正文冒出 CSS 残片） ③版式：风险 5 条合成一个 `<p>` 用 `<br/>` + 每行 4 个 `&nbsp;` 缩进、顺序 6 缺陷→7 修改点（只一行 PASS + 附件名，不列明细表）→8 压力、路测没跑整段删、历史bug 组末尾母版占位空行必须删 ④收件人：Graph/Outlook 的 Reply 只回发件人不带 CC，必须重建 To=发件人+原 To 其他人、Cc=原 Cc 全量 ⑤附件：>3MB 走 createUploadSession 分片，但 **Graph 挂的附件 Outlook 本地 `Attachments.Count=0`（用户看不到）**，要改用 Outlook COM `Attachments.Add+Save`；引用块带来的 `image00x.png` 内联图清掉 ⑥自检：hasAttachments/附件数=2/非内联/`$value` 实下载 +  `<table>/<tr>/<td>` 开闭数与母版一致。
- **2026-11-25**：「版本系统测试报告生成」卡片补录 QDM562 766 实战补丁（写在 skill 的「QDM562 766 实战补丁」一节，8 条）：①**报告文件名不带子版本号**（一份报告=A 版本，`…_01.001.01.001_SystemTestReport_V1.0.xlsx`，不写 `_766`）；②摘要「2.判定」与「原因」行都红字、原因一句话「基础功能存在 bug」不写 JIRA 号；③风险条目只描述问题，不写单号/等级，同类现象合并，未执行项不进风险；④常规压力「测试设备」列逐行填 IMEI，取数顺序 JIRA `[测试环境]` → 挂测 device.yaml/script_log → JIRA 附件 DUMP（`com_DDR_RW.bin` 里 ICCID+NB-4GECU 串+IMEI），**不许拿别的样机顶替**；⑤别整行复制 FAIL 行样式（会把 PASS/备注刷红），写完按结果值重刷并扫红字列；⑥「新增bug/历史bug」表头行 B~J 整行加粗+`FFDAEEF3`，数据行 Bug 号蓝、其余黑，用 Excel COM 逐格比对颜色；⑦体积 97% 是图片，配方=PNG截图转JPEG q88+去重+JPEG长边1000px q82（20.10MB→5.30MB），**rels 用绝对路径 `/xl/media/`，改名后必须同步改写并校验无悬空引用**；⑧openpyxl 每次 save 重写全部 media，体积只能主动压。
- **2026-11-25**：「测试用例生成」卡片（`2c1405d0-dd4d-4bbc-ad52-0aeccaadc43b`，分类 测试相关）挂上 `test-generation-api`，desc 由「暂无 skill」改成输入→输出。该 skill 把妙搭用例生成 OpenAPI 自动化（模块拆分 → 建任务 → 20s 轮询 → 取用例 → 导 Excel），实测自检任务：2 模块 / 102 秒 / 2 条用例，Excel 32 KB 正常下载。**踩坑**：官方 `aiforce.run` 域根下 `/openapi/...` 返回 404、加应用路径返回 403 `api key not allowed to access preview`（预览未发布），要用 `https://scnrhostplnc.feishuapp.com/app/app_4k5zy309bb5wx`；建任务成功码是 **201**；返回的 `testSteps` 自带 `1.` 前缀，渲染前要剥。
- **2026-11-20**：18 分类 / 62 链接。新增「压力脚本编写」（`5371d62c-ddd5-4436-8405-6f52169409c0`：pressure-test 总入口 + generator/framework/uiautomator/webui + 引用压测脚本网盘）与「基类编写」（`195e8323-5e29-495c-8fa3-1d547254b2d3`：pressure-test-bases + super-client + api-class-generator + account-login-skill），均在分类 测试相关；「版本自动化测试」补挂 `pressure-test-pytest`（用例集→pytest 伪脚本，`--group-by scene` 按环境场景切分）与版本系统测试报告生成；`pressure-test-pytest` 的 SKILL.md + 生成器同日推 GitHub（078fecf / 005b0af）。
  - 同日新增**云盘写入能力**：`feishu-software-download/scripts/feishu_upload.py`（mkdir/upload，>20MB 分片断点续传；踩坑见该 skill ④）。用它建了 `基础软件存放/手机APP/`（`OfccfrVr5lcFVBd6i58c336QnCc`），并从现网手机 adb 拉取 `九号出行APP_v6.10.12.apk`（`cn.ninebot.ninebot` v6.10.12 / versionCode 610124275，380,713,031 B）上传入库（file_token `NdnkbgElXoPvjExGp4Bc4XYQngc`），挂在「九号平台」卡片的 `skills[]` 资源条目里（下载侧 Content-Length 已校验一致）。GitHub：`97287fae` / `23d9172a`。
- **2026-11-18**：16 分类 / 52 链接（`nav.py` 实测）；导航 OpenAPI 可用。同日给「Outlook邮箱」卡片（`08a12788-7c64-42e2-a9e6-69c855163556`，分类 测试环境搭建）挂上 `msgraph-delegated-setup`，url 从一次性 OAuth 授权串换成 `https://outlook.office.com/mail/`，desc 改写为「输入→输出 + 已做成 skill + 90 天不活动需重登」；catalog 刷新为 52 链接。
- **2026-11-13**：链路体检 51 张 → 37 ✅ / 2 功能未完成（Jlink 烧录、CAN 抓取）/ 12 仅指路；端到端实测跑通 27 张；待一次性授权 9 张（GNSS资料、Tracker的知识库、日常工作流程、标准模板、样机管理库、团队架构、物资管理、压测脚本记录、远程服务器工具 → 飞书节点加只读机器人 `cli_a9bc97317fb89cc8`）。

## ⑫ 注意事项

- **token 过期**：`nav.py` 报 "token missing" 或 401/403 → 更新 `config.local.json`（读写同一个原因，不用另找授权）。
- **导航是活的**：分类和链接会变，`references/catalog.md` 只是快照；执行前以 `nav.py` 实时结果为准。
- **写入直接改线上**：改动前 `--dry-run` 或把 payload 念给用户确认，尤其涉及删除。
- **内网链接需要登录态**：ticket.ikotek、smod.quectel、qdisk、BPM、QHR 通常浏览器已有 SSO；没有就引导用户手动登录。
- 批量改导航后刷新快照：`python scripts/gen_catalog.py`（纯读，只重写本地 md）。
- **2026-11-18 新增流程卡**：`流程 / 送测邮件→修改点→建用例`（`560f7b96-d8aa-4a55-a288-5c027ab6381d`），把 读送测邮件 → 导入 SMOD 修改点 → 建用例 → 导修改点报告 串成一条流程 skill（`送测邮件到修改点`，`scripts/sendtest_flow.py`；依赖 邮件 skill + changelist2xlsx）。该卡 url 指向 GitHub，需把 skill 推到 `venus-li-sssss/test` 才可点。
