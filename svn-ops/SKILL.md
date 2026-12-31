---
name: svn-ops
description: Use this skill when 用户要对移远/IKOTEK 内部 SVN 做下载或上传：SVN 下载、SVN 上传、SVN 检出 checkout、SVN 提交 commit、svn 更新、拉代码、把报告传到 SVN、从 SVN 取文件、看 SVN 历史、SVN 提交历史、SVN 地址、svn log、SVN 工作副本、QDM559 报告目录、软测 SVN、ODM SVN、192.168.25.180。输入「远端路径或项目名」→ 输出「本地文件」或「一次带日志的提交」。一个脚本封装 svn 命令行，自动处理中文路径、GBK 输出、自签证书、免密凭据。NOT for git（用 git），NOT for 飞书云盘（用 feishu-software-download）。
---

# SVN 下载与上传（svn-ops）

把公司内部 SVN（`https://192.168.25.180/svn/ODM`，移远软测 ODM 库）的常用动作收敛成一条命令：
**下载（co/up）、上传（upload/ci/import）、看历史（log/st/diff）、删远端（rm/mkdir）**，
中文路径、GBK 输出、自签证书、免密登录这些坑脚本里已经处理掉。

```
python <skill目录>/scripts/svn_ops.py <子命令> ...
```

脚本只依赖标准库，svn 客户端在本机（SlikSVN 1.8.5 / TortoiseSVN 命令行）。

## 一、什么时候用我

- 用户说「帮我从 SVN 下载 XX」「把这份报告传到 SVN」「这个版本 SVN 上提交过几次」「SVN 上那个目录里有什么」
- 生成测试报告后要**归档到 SVN**（配合「版本系统测试报告生成」skill）
- 要在软测 ODM 各项目的 `02_SoftwareTestingReport` 等目录里取/放文件

纯 git、飞书云盘、移远网盘(qdisk) 不适用本 skill（见文末对照）。

## 二、最快上手

```bat
set SV=python "<此 SKILL.md 所在目录>\scripts\svn_ops.py"

%SV% ls 报告                      :: 列 SVN 上 QDM559 的测试报告目录（预设别名）
%SV% co 报告 --local QDM559报告    :: 整目录下载到本地
%SV% up --local QDM559报告         :: 更新工作副本
%SV% upload 报告.docx "报告/版本测试报告/报告.docx" -m "V22 报告归档"   :: 一步上传
%SV% log 报告 -l 10               :: 看最近 10 条提交
```

**四个预设别名**（`%SV% presets` 看全量），直接当 target 用，省得敲长路径：

| 别名 | 展开 |
|---|---|
| `软测` | `branches/软测` |
| `项目` | `branches/软测/02_Project Level` |
| `mob` | `branches/软测/02_Project Level/01_MOB` |
| `报告` | `branches/软测/02_Project Level/01_MOB/QDM559/03_ProjectTest/02_SoftwareTestingReport` |

别名后面还能接子路径，例：`报告/版本测试报告` 自动展开成完整 URL。

## 三、SVN 目录结构（先查地图再敲路径）

**`references/svn_tree.md` 是内部 SVN 的目录地图**（2026-12-31 快照）：仓库总览、
组织级体系库、统一项目模板（`01_ProjectPlan / 02_RequirementManagement / 03_ProjectTest /
04_ProjectManagement`，报告都在 `03_ProjectTest/02_SoftwareTestingReport` 下的六个子类目录）、
01_MOB 全部 121 个项目名、常用 target 速查表。

不确定某个项目/目录存在不存在时：**先读 references/svn_tree.md**；要精确最新内容再
`ls` / `tree` 现查，别凭印象猜路径。地图过期时的更新方法写在文件末尾「维护说明」。

## 四、target 怎么写（所有子命令通用）

target 支持三种写法：

1. **完整 URL**：`https://192.168.25.180/svn/ODM/branches/软测/...`（脚本会自动按段 URL 编码中文/空格）
2. **相对仓库路径**：`branches/软测/02_Project Level/01_MOB/QDM559`
3. **预设别名**：`报告`、`报告/对外测试报告`、`mob/QDC538`

换仓库用 `--repo https://.../svn/xxx` 或环境变量 `SVN_REPO`。

## 五、子命令表

| 命令 | 作用 | 关键参数 |
|---|---|---|
| `ls <target>` | 列远端目录（带版本/作者） | — |
| `tree <target>` | 递归列目录树 | `--depth 2` |
| `co <target> [--local 名]` | 下载（checkout）；已是工作副本自动转 update | `--depth empty/files/immediates/infinity`、`-r 版本号` |
| `up [--local 目录]` | 更新工作副本 | `-r` |
| `upload <本地文件/目录> <target> -m "日志"` | **一步上传**：自动定位父目录工作副本（没有就 checkout）→ 拷贝 → add → commit | `--wc` 指定已有副本 |
| `ci [--local 目录] -m "日志"` | 提交本地改动 | `--message-file 文件.txt` 长中文日志、`--add-first` 先 add 新文件 |
| `import <本地目录> <target> -m "日志"` | 整目录导入远端（**远端该路径必须不存在**） | — |
| `log <target 或 --local> -l N` | 提交历史 | — |
| `st [--local 目录]` | 看本地改动状态 | — |
| `diff [--local 目录]` | 看改动内容 | `-r` |
| `add <文件...>` / `del <文件...>` | 纳入版本控制 / 标记删除（之后要 `ci`） | — |
| `rm <target> -m "日志"` | **直接删远端**文件/目录（不走工作副本） | — |
| `mkdir <target> -m "日志"` | 远端建目录 | — |
| `cat <target>` | 直接看远端文件内容，不落盘 | — |
| `info [target/--local]` | 看 URL / Revision | — |
| `proj <项目名> [--sub 子路径]` | 按项目名快速 checkout（如 `proj QDM559 --sub 03_ProjectTest/02_SoftwareTestingReport`） | `--group` 默认 `01_MOB` |
| `reg` / `presets` | 看本地目录↔远端URL 登记表 / 看预设 | `reg --forget 路径` |

## 六、上传到底走哪条路（选对了才不报错）

```
要传的东西在本地、SVN 上还没有这个文件
        └─ upload <本地> <远端目标路径> -m "日志"     ← 最省事，首选
        └─ import <本地目录> <远端路径> -m "日志"     ← 整目录一次性导入（远端路径须不存在）

已经 checkout 了工作副本，改完要提交
        └─ ci --local 工作副本 --add-first -m "日志"   ← 新文件用 --add-first 自动 add

直接删/建远端，不想到本地
        └─ rm / mkdir <target> -m "日志"
```

- **提交一定要写日志**：SVN 不允许空日志，脚本会拦你。
- 长中文日志用 `--message-file log.txt`（脚本内部 `--encoding utf-8`，避免 cmd codepage 乱码）。
- `upload` 会把父目录的**整个工作副本**放在 `~/.svn-ops/wc/`（按 URL 命名），并登记进 `~/.svn-ops/registry.json`；下次同目录上传直接复用，不重复 checkout。

## 七、实测口径（踩过的坑，写死在脚本里）

1. **中文路径必须 URL 编码**：`branches/软测` 直接传给 svn 会 `E170000 URL 不存在`。
   脚本 `quote_url()` 按段编码，且先 unquote 再 quote，重复传已编码的 URL 不会二次编码。
2. **自签证书**：SVN 服务器是内网自签 https，脚本固定带 `--trust-server-cert --non-interactive`，否则卡证书确认。
3. **免密凭据**：优先用 svn 自己的凭据缓存（`%APPDATA%\Subversion\auth`，本机已缓存 192.168.25.180）。
   没缓存时脚本会明确提示：手动 `svn list <仓库根>` 输一次账号密码（之后长期免密），或设 `SVN_USER` / `SVN_PASS`。
   **凭据不写进脚本、不进仓库**。
4. **GBK 输出**：svn 在中文 Windows 输出是 GBK，脚本先按 utf-8 解、失败回退 gbk，避免中文提交信息乱码。
5. **out of date（E195020）**：提交前别人已更新 → 脚本报「先 update 再提交」，不盲目重试。
6. **别名后面带子路径**：`报告/版本测试报告` 已支持前缀展开（早期只支持整段命中，踩过坑）。

## 八、和相邻 skill 的分工

| 要下的东西 | 用哪个 |
|---|---|
| 内部 SVN 上的版本/报告/脚本 | **本 skill（svn-ops）** |
| 飞书云盘里的软件/安装包/版本包 | `feishu-software-download` |
| 移远网盘 qdisk 上的资源 | `qdisk-quectel` |
| 生成的报告归档到 SVN | 本 skill 的 `upload`（配合「版本系统测试报告生成」） |

## 九、自检（换机器第一次跑）

```bat
%SV% presets
%SV% ls 报告          :: 能列出来 = svn 可用 + 有网络 + 已免密
%SV% log 报告 -l 1
```

三条通了就能正常用。认证失败退出码 2，路径不存在/其它错误退出码 1。
