# ikotek 智能项目管理平台（smartproject.ikotek.com）

通过 `scripts/smartproject_api.py` 查询/操作 ikotek 智能项目管理平台（2026-12-06 上线）：
项目检索、项目任务/需求/成员/文档/阶段、工作台简报、我的待办、硬测送测单、试产单、
会议纪要、JIRA 关注、飞书群绑定。账号密码登录拿 token，不依赖浏览器。

接口与登录协议来自 2026-12-10 的 HAR 抓包 + 前端 JS 逆向（未实测登录，首次使用
`login` 子命令验证；若报 RSA 错误看下面「密钥轮换」）。

## 凭据政策（重要，先读）

- skill 目录内**绝不存放真实账号密码**，只有假示例 `config.example.json`。
- 凭据解析顺序：`--user/--pass` → 环境变量 `IKOTEK_USER`/`IKOTEK_PASS` → 本地文件
  `%USERPROFILE%/.ikotek/account.json`（与 ikotek-approval 工时 skill 共用同一账号文件）。
- 首次使用若凭据不存在：向用户索要 ikotek 账号+密码，运行 `login --user X --pass Y`，
  脚本自动保存到 `~/.ikotek/account.json`。密码不回显、不进仓库。

## 实测/抓包接口事实

| 用途 | 请求 | 关键点 |
|---|---|---|
| SSO 登录 | `POST sso-web.ikotek.com/api/uaa/oauth/token`（表单） | `grant_type=password&username&password(RSA PKCS#1 v1.5 加密)&scope=ui&client_id=quectel&client_secret=quectel&auth_type=rsa_area`；成功=顶层 `access_token`(UUID, expires_in 43199) |
| 换平台 JWT | `POST /api/v1/auth/sso-login` | JSON `{"sso_token":"bearer<UUID>"}`（前缀 bearer 直接拼无空格）；返回平台 JWT access ~2天 + refresh ~7天 |
| 业务鉴权 | `Authorization: Bearer <JWT>` | 全部 `/api/v1/*` 接口统一；401 脚本自动重登 |
| RSA 公钥 | 前端 `Login.js` 内置 2048bit | 公钥已内置脚本；**密钥轮换**：重新抓 `https://sso-web.ikotek.com/js/Login.*.js` 搜 `MIIBIjAN` 替换脚本里的 `SSO_RSA_PUBLIC_KEY` |

已验证可用的业务接口（前缀 `https://smartproject.ikotek.com/api/v1`）：

| 子命令 | 请求 | 说明 |
|---|---|---|
| `me` | GET `/auth/me` | 当前用户 id/email/full_name |
| `briefing` | POST `/dashboard/workbench/briefing` `{}` | 工作台简报 |
| `my` | POST `/dashboard/workbench/me` `{}` | 我的待办/逾期/关注（summary.overdue 等） |
| `filters` | POST `/dashboard/workbench/filters` `{}` | 阶段/状态/项目经理/产品线字典（筛选项的 value 要从这里拿） |
| `projects` | POST `/dashboard/projects/search` | 项目检索；body 含 category/project_name/project_status[]/offset/limit/project_initiation_from/to（默认近 365 天，HAR 实测该窗口返回 0 条，查不到时放宽 `--from 2000-01-01`） |
| `tasks --project <UUID>` | POST `/dashboard/projects/tasks` | 项目任务汇总 summary（total/finished/overdue/milestone）+ items[]（task_code JH 开头） |
| `req --project` | POST `/dashboard/projects/requirements` | 立项需求关联（IPMS 来源） |
| `members --project` | POST `/dashboard/projects/members` | 项目成员 |
| `stages --project` | POST `/dashboard/projects/stages` | 项目阶段 |
| `documents --project` | POST `/dashboard/projects/documents` | 项目文档 |
| `hw-tests` | POST `/dashboard/projects/hardware/tests` `{"type":"硬测送测单"}` | 硬测送测单（JIRA 来源，jira_key/status/priority） |
| `hw-trials` | POST `/dashboard/projects/hardware/trials` | 试产单 |
| `meetings` | POST `/dashboard/projects/meetings/list` | 会议纪要 |
| `jira-follows` / `jira-persona` | GET `/dashboard/jira/follows` `/dashboard/jira/persona` | JIRA 关注与角色 |
| `pms-groups` | GET `/dashboard/pms-bindings/groups` | 飞书群绑定 |
| `pms --project` | GET `/dashboard/pms-bindings/projects/<UUID>` | 项目 PMS 绑定详情 |
| `api` | 任意 | 通用透传，平台迭代出新接口时先用它探 |

注意：HAR 里 `projects/search`、`meetings/list`、`workbench/me` 都返回过空列表，
是数据侧问题不是接口问题；接口本身 HTTP 200 正常。项目 UUID 从 `projects` 的
`items[].id` 拿，或从 `pms-groups`/导航 url 里取。

## 执行方式

```
python <skill_dir>/scripts/smartproject_api.py <子命令> [参数]
```

标准流程：用户问"项目进展/任务/风险" → 先 `projects` 找到项目 UUID（可 `--name 关键词`），
再 `tasks --project <UUID>` / `req --project` 拉详情；问"我的事" → `my`；问"平台有啥筛选项"
→ `filters`。返回 JSON 较大时默认截 6000 字符，`--max-chars 0` 看全量。

### 失败处理

- `缺少 ikotek 账号/密码` → 向用户索要后 `login --user X --pass Y`。
- `SSO 登录失败` → 账号/密码错或 RSA 公钥轮换（见表格"密钥轮换"）。
- HTTP 401 → 脚本已自动重登一次；仍 401 检查账号权限。
- 接口 404/字段变化 → 平台 AI 开发迭代快，以 `api` 透传实测为准，更新本 SKILL.md。
