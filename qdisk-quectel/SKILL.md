---
name: qdisk-quectel
version: 1.1.0
description: 移远网盘 (Quectel Netdisk / qdisk.quectel.com) 下载工具。把网盘中的文件或整个目录下载到本地指定位置。触发词：移远网盘、Quectel网盘、qdisk、下载网盘、网盘下载。
type: tool
---

# 移远网盘下载工具 (qdisk-quectel)

通过 `qdisk.quectel.com` 的 REST 接口，把网盘里的文件 / 文件夹下载到本地任意目录。
无需手动处理登录时的 RSA 加密 —— 首次用本地保存的账号密码（或手动贴 refresh_token）登录，之后脚本自动续期。
注意：**access_token 本身短时效（实测约 1-2 小时），没有长期缓存 token 这回事**——过期时脚本会自动用本地凭据重新登录，对使用者无感。

## 适用场景
- “把移远网盘里某个目录下载到 D:/xxx”
- “下载网盘里某个文件/某个项目的最新版本”
- “列一下网盘某个路径下有什么”

## 文件位置
- 主程序：`~/.workbuddy/skills/qdisk-quectel/qdisk.py`（纯标准库，无需 pip 安装，也不再依赖 openssl）
- 运行期状态：`~/.qdisk-quectel/.token_cache.json`、`~/.qdisk-quectel/.cred.dpapi.json`
  （**放用户目录，不放 skill 目录**：skill 目录会被同步/打包/上传，不能带凭据。旧版放在 skill 目录的文件会在首次运行时自动迁移；可用环境变量 `QDISK_HOME` 指定其他目录）

## 认证（首次使用一次即可）

> 说明：飞书里点开移远网盘不用登录，是飞书 SSO 只在那次网页会话里生效，**不会把 token 交给命令行脚本**。所以脚本必须自己持有一份凭据，二者不能互相替代。

### 方式 A：账号密码一次性登录（推荐，长期免登录）
在**你自己的终端**里执行一次（密码用 getpass 交互输入，不进命令行历史）：
```
python qdisk.py auth --set-cred
```
脚本会把账号密码用 **Windows DPAPI** 加密后存到 `~/.qdisk-quectel/.cred.dpapi.json`（只有本机、当前 Windows 用户能解密，非明文；不要拷到别的机器）。
**换电脑或换 Windows 用户后，各自再执行一次 `auth --set-cred` 即可**：旧机器的凭据带不过来（DPAPI 绑机器+用户），这是安全特性；没凭据时脚本只给指引、不会崩。
之后 access_token 过期（约 1-2 小时）、或 refresh_token 失效时，脚本会**自动用该凭据重新登录**，无需任何人工操作。
相关命令：
```
python qdisk.py auth --status        # 查看本地凭据与令牌状态
python qdisk.py auth --login         # 用已保存的凭据立即登录一次
python qdisk.py auth --clear-cred    # 清除本地保存的账号密码
```

#### 账号密码 RSA 登录铁律（2026-12-10 实测坑，自己写登录代码必读）
1. **账号逐字复制、大小写敏感**：各站点账号不同，禁止用 Windows 用户名 / git email / 小写化推导，禁止跨站共用。
2. **密码 RSA 填充是 PKCS#1 v1.5 加密（00 02 + 随机非零字节）**：写成签名填充（00 01）必挂。
3. **密文进表单必须 urlencode**：base64 里的 `+` 会被后端当空格，这就是"RSA 时好时坏"的真因。
4. **登录表单必带**：`auth_type=rsa_area`、`scope=ui`、`client_id/client_secret=quectel`、`terminal:web`、`devicesn`。
5. **返回 400 ≠ 密码错**：先调一次 `mfa-open/check` 再下结论；连续反复试错会把账号锁 10 分钟。
6. **凭据只存本机**（DPAPI 加密的 `~/.qdisk-quectel/.cred.dpapi.json`），绝不写进 skill 目录、仓库或任何会被同步/上传的地方。

### 方式 B：手动贴令牌（不保存密码）
登录网盘网页版后，打开浏览器 DevTools → Application → Cookies，找到：
- `quectel_refresh_token` —— 刷新令牌（会自动续期，但本身也会过期）
- `quectel_token` —— 形如 `bearerxxxx-xxxx`，去掉 `bearer` 前缀即为 access_token

然后执行（任选其一）：
```
python qdisk.py auth --refresh-token <quectel_refresh_token 的值>
python qdisk.py auth --token <quectel_token 去掉 bearer 前缀>
```
也可通过环境变量覆盖：`QUECTEL_REFRESH_TOKEN`、`QUECTEL_TOKEN`。
refresh_token 过期后会回退到方式 A（若已用 `--set-cred` 存过凭据）。

## 常用命令
```bash
# 1) 列出某路径内容
python qdisk.py ls --path "部门文件/IKOTEK/Project"

# 2) 树形查看结构（不下载）
python qdisk.py tree --path "部门文件/IKOTEK/Project"

# 3) 下载单个目录到本地（仅该目录下的文件）
python qdisk.py download --path "部门文件/IKOTEK/Project/ODM Project Files/SWE/external/MOB/QDM559/STM32G0B0/app" --output D:/qdisk/app

# 4) 递归下载整个目录树
python qdisk.py download --path "部门文件/IKOTEK/Project" --output D:/qdisk --recursive

# 5) 只下载文件名包含某关键字的文件
python qdisk.py download --path "部门文件/IKOTEK/Project" --output D:/qdisk --only "QDM559_STM32G0B0_APP"

# 6) 扁平输出：直接落到 --output，不再套用末级路径名作为子目录
python qdisk.py download --path "部门文件/IKOTEK/Project/ODM Project Files/SWE/external/MOB/QDM559/STM32G0B0/app" --output "D:/work/QDM559/version" --only "V20" --flat

# 7) 下载后自动解压 .zip（解压到与 zip 同名的子目录）
python qdisk.py download --path "部门文件/IKOTEK/Project/ODM Project Files/SWE/external/MOB/QDM559/STM32G0B0/app" --output "D:/work/QDM559/version" --only "V20" --flat --extract
```

### 典型工作流：下载并解压某个版本包到指定目录（一条命令搞定）
默认下载会在 `--output` 下再套一层末级路径名子目录（如 `version/app/V20.zip`），且不会自动解压。
实际常常希望 zip 直接落在目标目录、并解压成同名子文件夹（与现有版本包目录结构一致）。
用 `--flat --extract` 即可，无需再手动移动 / 解压：

```bash
# 正式版（app 目录）
python qdisk.py download \
  --path "部门文件/IKOTEK/Project/ODM Project Files/SWE/external/MOB/QDM559/STM32G0B0/app" \
  --output "D:/work/QDM559/version" --only "V20" --flat --extract

# 自升级版（app/TEMP 目录）
python qdisk.py download \
  --path "部门文件/IKOTEK/Project/ODM Project Files/SWE/external/MOB/QDM559/STM32G0B0/app/TEMP" \
  --output "D:/work/QDM559/version" --only "BETA260724" --flat --extract
```

执行后 `D:/work/QDM559/version/` 下会得到：
- `QDM559_STM32G0B0_APP_01.001.01.001_V20.zip`（zip 本体）
- `QDM559_STM32G0B0_APP_01.001.01.001_V20/`（解压内容：SteelDustApp.bin/.hex/.ota.bin）

> 不同版本在网盘不同子目录时，分别带对应 `--path` 跑一次即可；`--only` 用版本关键字（如 `V20`）精确命中单个文件，避免误下整目录。
> 若需核对客户版本号，可在解压后的 `.hex` 中搜 ASCII（如 `023E`），在 `.bin` 中搜字节 `02 3E`。

路径以空间根目录名开头：`公司文件` / `部门文件` / `我的文件`，后面用 `/` 接子目录。
也可直接给 `--folder-id` + `--space-id` + `--space-type` 跳过路径解析。

## 关键 API（已验证，供参考 / 排错）
- 认证：`POST https://sso-web.quectel.com/api/uaa/oauth/token`
  - refresh 模式：`grant_type=refresh_token&refresh_token=<RT>&client_id=quectel&client_secret=quectel`（form-urlencoded）
  - 返回的 `access_token` 用于网盘接口，请求头固定为 `Authorization: bearer<access_token>`（**bearer 后无空格**）
- 路径 → folderId：`POST https://qdisk.quectel.com/api/disk/v1/file/qry/queryFolderIdByPath`  body `{"path":"部门文件/..."}`
- 文件夹详情（取 spaceId/spaceType）：`GET /api/disk/v1/file/qry/deatil/<folderId>`
- 列文件：`POST /api/disk/v1/file/qry/file/page`  body `{"spaceId","fileId":<folderId>,"pageNumber":1,"pageSize":200,"validSpaceTypes":[...]}`
- 获取下载签名：`POST /api/disk/v1/file/qry/sign`  body 含 `bucket:disk, dataAction:DOWNLOAD, fileId, fileKey, fileName, folderId, spaceId, spaceType`
  - 返回 `data.url` 为 `fs-oss.quectel.com` 的预签名 S3 地址（AWS4-HMAC-SHA256，有效期 6h）
- 实际下载：直接 `GET` 上面的 `data.url`（预签名 URL 自带签名，无需额外鉴权头）
- 网盘接口需带的自定义头：`quectel-version: mxz`、`hiddenmsg: false`、`loading: false`、`origin`、`referer`

## 注意事项
- 预签名 URL 有效期约 6 小时；脚本对大目录会逐个文件实时签名再下载，不受影响。
- 默认下载会在 `--output` 下以路径末级文件夹名建子目录；加 `--flat` 可改为直接落到 `--output`；`--recursive` 会保留完整目录结构。
- 加 `--extract` 时，每个下载到的 `.zip` 会自动解压到与其同名的子目录（已做 zip slip 路径穿越防护）。
- 文件名中的 `\ / : * ? " < > |` 会被替换为 `_`。
- 若认证失效（refresh_token 过期），重新执行 `auth --refresh-token <新RT>` 即可。
