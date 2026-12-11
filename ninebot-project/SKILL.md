---
name: 九号项目
description: 操作九号(Ninebot) 的一体化 skill，覆盖三条线：(1) IoT OTA 固件平台（iot-test.ninebot.com）的固件包查询与管理、固件包新增（真实二进制上传+提交+查重+预演）、固件包替换/编辑（换二进制、改关联车型/part_code、照抄配对包）、设备查询、FOTA 升级/回滚/状态；(2) 已连接 Android 手机上九号出行 APP 的 UI 控制（点击闪灯鸣笛/鸣笛/闪灯、感应解锁三件套：取消配对/开启/关闭感应解锁+蓝牙配对、查 APP 状态、截图验证），基于 uiautomator2 相对定位，一条指令即可完成；(3) 测试用例 Excel 执行化回填。触发词：九号、Ninebot、iot-test、固件、固件包、固件包管理、查询固件包、新增固件、添加固件、上传固件、替换固件、替换固件包、固件包替换、编辑固件、更新固件包、换固件、改固件、改关联车型、关联车型、part_code、edit-firmware、firmware-info、固件列表、固件统计、版本区间、OTA、升级包、差分升级包、回滚包、FOTA、升级、回滚、查看平台下发指令、平台下发、设备指令、链路核验、指令记录、设备控制、设备APP、控制APP、手机APP、闪灯鸣笛、鸣笛、闪灯、点击、UI自动化、uiautomator2、设备端、假超时、APP超时、重试、retry、组合指令、指令组合、超时重试、自动重试、滑动屏幕、swipe、上滑、下滑、设备信息、查看设备信息、查询版本、设备版本、固件版本、页面导航、去页面、导航到、页面树、回到首页、返回上一页、开机、关机、滑动开机、点击关机、通电、车辆电源、电源按钮、ninebot_features、功能封装、驻车感应、自动驻车、电子刹车、精准续航、氮气模式、彩蛋功能、倒车断电、安防设置、音效设置、灯光设置、自动锁车、运输模式、报警灵敏度、报警音音量、提示音音量、提示音音效、速度安全锁、能量回收强度、公英制切换、延迟关闭大灯、NFC实体卡、公共充电桩适配、充电功率限制、轨迹、车辆轨迹、查看轨迹、导出轨迹、轨迹导出、轨迹回放、车联网轨迹、可视化插件、原始数据、GPS轨迹、轨迹点、车辆运行数据。
version: 2.4.0
agent_created: true
---

# 九号项目 — Ninebot IoT OTA 固件平台操作 Skill

本 skill 封装了九号 IoT OTA 控制台（测试环境 `iot-test.ninebot.com`）的平台接口与操作规范，
**一体化**覆盖：设备查询、固件包新增（含真实二进制上传）、固件包替换/编辑（换二进制、改关联车型）、FOTA 升级/回滚/状态。

源信息：
- 平台现有接口/升级流程参考脚本：`D:\work\QDM559\脚本\升级脚本\QDM551平台IOT升级压力_V19.py`
- 新增接口（查询/新增固件包）来自 HAR 抓包：`C:\Users\venus.li\Downloads\iot-test.ninebot.com.txt`
- 内网连接方式（两个 bat，都在 `D:\work\QDM559\`，顺序不能反）：
  - `D:\work\QDM559\脚本连接内网.bat` —— 仅设置 `HTTP(S)_PROXY` 环境变量 + `pip install requests[socks]`，**不真正建隧道**（里面 `python your_script.py` 是占位）；跑它后还要在**同一窗口**带代理环境变量跑脚本，或依赖下面那条真正建隧道。
  - `D:\work\QDM559\连接九号内网.bat` —— **真正建立 SOCKS5 隧道**：`ssh -N -D 127.0.0.1:1080 ninebot\jhdk@10.99.82.46`。运行后**在中止窗口手动输入密码**，认证成功才会监听 `127.0.0.1:1080`。平台访问（含 `ninebot_ota.py` 的 `PROXIES`）全都走这个隧道。

配套文件：
- `scripts/ninebot_ota.py` —— 平台 helper（固件包查询/统计/新增（真实上传+查重+预演）/**替换·编辑（`replace --id`：换二进制、改关联车型/part_code、`--like` 照抄配对包）**、设备解析、FOTA 升级/回滚/状态、指令核验、一站式 `fota`）。**固件包管理见 §5.1（v2.2：新增 add + 替换/编辑 replace）。**
- `scripts/device_control.py` —— 设备端 APP UI 控制 helper（uiautomator2，相对定位）：`status`/`launch`/`tap`/`tap_xy`/`swipe`/`screenshot`/`dump`/`texts`/`wait`/`retry`/`get_device_info`/`get_battery_info`/`ble_upgrade_app`/`go_to_page`/`setting`/`toggle_setting`/`run`。**控制手机上九号 APP（如点击闪灯鸣笛、滑动屏幕、查设备版本信息、查电池数据、APP侧蓝牙升级）直接用它，不要走 dump+解析+input tap 的老流程。**
- `scripts/ninebot_features.py` —— **APP 功能高级封装**（v2.3 新增）：把 `device_control.py` 的底层能力封装成语义化的 Python 函数，每个功能都有 `set/status` 两种操作。覆盖安防设置/音效设置/更多功能根页开关/子页面功能/公共充电桩适配/设备信息查询等 30+ 功能。**自动检测灰色（不可用）功能，返回明确错误信息。见 §8.14。**
- `scripts/execute_testcases.py` —— 测试用例 Excel 执行化回填（读/写/贴图/统计）。
- `scripts/selftest_firmware.py` —— **固件包管理离线自测**（**52 项断言**，含新增 add 与替换 edit 两条链路；用真实 HAR 做基准 mock 全部网络请求，**不联网、不写平台**）。改完 `ninebot_ota.py` 的固件相关代码后先跑它：
  `python scripts/selftest_firmware.py --har <HAR路径> --file <任意 bin>`（无 HAR 时用内置期望值）。
- `references/api_reference.md` —— 各接口完整请求/响应示例与字段说明。

> 流程总览：平台侧 OTA 操作走 §1~§7（`ninebot_ota.py`）；**手机端 APP 点击/查看类操作走 §8（`device_control.py`）**。两者是不同场景，按需选用。

---

## 0. 总原则：做平台操作前必须先连内网

任何访问 `iot-test.ninebot.com` 的接口调用，都必须先建立内网 SOCKS5 代理隧道（`127.0.0.1:1080`）。
helper 里已固定 `PROXIES = socks5h://127.0.0.1:1080`；若请求超时/连不通，先确认本机隧道已建立。

**建立隧道的唯一可靠方式**：运行 `D:\work\QDM559\连接九号内网.bat`（内容 = `ssh -N -D 127.0.0.1:1080 ninebot\jhdk@10.99.82.46`）。注意：
1. 它启动后**不会自动完成**——弹出的窗口会停在 `password:` 提示，**必须手动输入 SSH 密码**后隧道才开始监听 1080。
2. 判定隧道就绪：**`netstat -ano | findstr :1080` 出现 `LISTENING`**（不是 `SYN_SENT`）才算通；否则 `ninebot_ota.py` 会 `ConnectionRefusedError: 127.0.0.1:1080`。
3. 若 `ssh.exe` 进程在但 1080 无 `LISTENING` → 多半是密码还没输 / 认证没过，回去把密码补上即可，不用重跑 bat。
4. ⚠️ `D:\work\QDM559\脚本连接内网.bat` **不等于**建隧道：它只 `set` 代理环境变量 + `pip install`，末尾 `python your_script.py` 是占位。**真正让 1080 监听的是「连接九号内网.bat」那条 SSH 动态转发**，两条都跑、且 SSH 密码已输入，平台查询才通。

认证方式：平台是 **Spring OAuth2 + titan SSO**，最终用 **Cookie（SESSION / titan-test-tgc / auth-test）+ 自定义请求头 `url-request-code`** 调接口。

**已内置账号密码自动登录，不用再手动复制 Cookie**（参考 `D:\work\QDM559\脚本\升级脚本\QDM551平台IOT升级压力_V21.py` 里的 `login()`）：
- 账号密码写在 `scripts/ninebot_ota.py` 顶部 `ACCOUNT`（`dehao.zhang@ninebot.com`，登录用邮箱格式）/ `PASSWORD`。
- 登录流程：`GET /service/oauth2/authorization/iot`（拿前置 SESSION）→ `POST https://auth-test.ninebot.com/login`（提交 `username/password/isRemember`，**须跟随重定向**完成 OAuth code 交换，否则 SESSION 不完整会仍报 1010）→ 收割三个 Cookie。
- **自动鉴权**：`_session()` 每次调用先跑 `ensure_authenticated()`——缓存 30 分钟内直接放行；否则用轻量接口探测，失效就自动 `login()`。登录成功后把 Cookie **持久化到 `scripts/ninebot_cookies.json`**，跨进程复用，约 30 分钟过期后再自动重登。
- **1010 自动重登（v2.1 修）**：`api_get`/`api_post` 只要返回 `1010/not authenticated` 就**强制重登并重试一次**。
  以前只靠"本地 cookie 文件 30 分钟内直接信任"，cookie 一过期**第一次调用必然报 1010 且不会自动重登**（实测踩到过）。
- 手动刷新也行：`python ninebot_ota.py login`（只登录、刷新并持久化 Cookie，不查数据）。
- ⚠️ 改账号/密码：只改 `ACCOUNT`/`PASSWORD` 两行即可，所有命令自动重新登录；别去改顶部 `COOKIES` 硬编码初值（那只是兜底默认值，会被登录结果覆盖）。

**判据**：平台接口返回 `resultCode=1010` / `resultDesc='not authenticated'` 即会话失效——正常应自动重登；若仍失败，先确认：① 内网隧道是否在 `LISTENING`（隧道问题会直接 `ConnectionRefused 127.0.0.1:1080`，不会走到平台返回码）；② `ACCOUNT`/`PASSWORD` 是否过期（密码变了就更新 `PASSWORD`）。

---

## 1. 平台与环境

- 域名：`https://iot-test.ninebot.com`
- OTA 接口前缀：`/service/iot-ota-console-api`（`BASE`）
- Console 接口前缀：`/service/iot-console-api`（`CONSOLE_BASE`，设备查询在此）
- `url-request-code` 取值：新增/编辑/上传固件 → `firmware:add`；查询固件列表 → `firmwareList:info`。
- 成功响应统一格式：`{"resultCode":"1000","resultDesc":"成功","data":...}`。

---

## 2. ⚠️ 版本号与命名规则（新增固件包最关键）

1. 包名规范：`V<X1>.<X2>.<X3>.<X4>.bin`，如 `032E` → `V0.3.2.E.bin`。
2. **平台按【上传文件名】提取固件版本**：`V0.3.2.E.bin` → `032E`。裸名 `032e.bin` 会被提取为 `null` → `add-firmware-new` 报 `4025 固件版本(X)与文件版本(null)不一致`。
   → helper 的 `add` 会自动用 `V<x1>.<x2>.<x3>.<x4>.bin` 作为上传文件名，无需手改。
3. **MD5 必填**：32 位小写 MD5 填入 `md5_verify_code`（helper 自动算）。

> 🔴 重要坑：固件**包标签版本**（如 `032E`，来自文件名）≠ 设备**真实上报版本**（如本机 N3 刷完 `032E` 后设备报 `023e`）。
> `auto-group-send` 的 `otaCurrentVersion` 必须传**设备真实上报版本**（来自 `get-parts-version`），`otaTargetVersion` 传**包标签版本**。
> 校验时**不要**用"设备版本==包标签"做强相等；应以【平台任务状态=成功】为主，设备版本是否"发生变化"为辅助判据。

---

## 3. ⚠️ 真实二进制上传流程（新增固件包最容易踩的坑）

`s3-upload-by-path` **只注册元数据，不会真正上传二进制**。若只调它，`add-firmware-new` 读不到文件版本 → `4025`。
正确顺序（helper 的 `s3_upload` 已实现）：
1. `file-upload/upload/init` → 拿 `fileId`/`objectKey`
2. `file-upload-test.ninebot.com/upload/part`（GET 预检 + POST 二进制分片，multipart）
3. `file-upload/upload/complete`
4. `hardware/firmware/s3-upload-by-path` → 拿 `file_id`

---

## 4. 接口总览

| 操作 | 方法 | 路径（前缀见 §1） | url-request-code |
|---|---|---|---|
| 查询设备+零部件版本 | POST | `/service/iot-console-api/device/list` + `/api/iot/get-parts-version` | — |
| 必填属性/可用 part_code | POST | `/hardware/firmware/require-attribute` | `firmware:add` |
| 车型列表 | GET | `/basic/products-vehicle-models?partType=ECU` | `firmware:add` |
| 固件包列表 | GET | `/hardware/firmware/firmware-list?page=1&num=100&product_key[]=..&vehicle_model_code[]=..&firmware_type[]=ECU` | `firmwareList:info` |
| 固件包统计（测试/正式/工厂 数量与版本区间） | POST | `/hardware/firmware/firmware-data-statistic` | `firmwareList:info` |
| 产品码列表 | POST | `/api/iot/get-product-list` | `firmwareList:info` |
| 设备类型列表 | POST | `/api/iot/get-device-type-list` | `firmwareList:info` |
| 可关联版本（新增/对比用） | POST | `/hardware/firmware/firmware-relate-version-new` | `firmware:add` |
| 平台能力探测 | POST | `/basic/otaRateSupport`、`/product/contains/mower` | `firmware:add` |
| 真实上传 init/part/complete | POST/GET | `/service/file-upload/upload/*` + `file-upload-test.ninebot.com/upload/part` | `firmware:add` |
| S3 注册 | POST | `/hardware/firmware/s3-upload-by-path` | `firmware:add` |
| 权限/关联/提交 | POST | `/hardware/firmware/permission-new`、`firmware-relate-version-new`、`add-firmware-new` | `firmware:add` |
| 固件包详情（编辑页数据源） | GET | `/hardware/firmware/firmware-info?id=<id>` | `firmware:edit` |
| **替换/编辑固件包**（换二进制/改关联车型） | POST | `/hardware/firmware/edit-firmware-new` | `firmware:edit` |
| **下发升级/回滚任务** | POST | `/api/iot/auto-group-send` | — |
| **下发蓝牙升级指令** | POST | `/api/iot/send`（`cmdCode=c:ota` `actual_ota_type=2`） | `ble-upgrade` |
| 升级历史 | POST | `/api/iot/get-upgrade-history` | — |
| 设备当前版本 | POST | `/api/iot/get-parts-version` | — |
| 强制关闭任务 | POST | `/api/iot/fore-close-device-ota-task` | — |

> `get-upgrade-history` 偶发返回 `resultCode:1001 服务器异常`，属平台瞬态问题；helper 的轮询会在连续失败 3 次后转"设备版本回退校验"，不会卡死。

---

## 5. 操作流程（推荐：尽量走 `fota` 一站式命令）

### 5.1 固件包管理（查询 / 新增 / 替换）—— v2.2

> 接口全部来自 **2026-09-17 的真实 HAR**（`media/…iot-test.ninebot.com.txt`，当天成功新增 0242 的那次）
> + 同日平台实测。改代码前后都先跑离线自测：
> `python scripts/selftest_firmware.py --har "C:\Users\venus.li\.qwenpaw\workspaces\default\media\32f78dfea3014b9e80036de605e01f8c_iot-test.ninebot.com.txt"`
> （34 项断言全绿才动手；它 mock 掉全部网络，**不联网、不改平台数据**。）

#### 5.1.0 先解析设备（避免加错车型——这是最大的坑）
```bash
python scripts/ninebot_ota.py query-device 868105049574252
# 输出 productKey / vehicleModelCode / 各零部件当前版本与 pn / 推荐 part_code
```

#### 5.1.1 查询固件包

```bash
SK=scripts/ninebot_ota.py

# 最常用：按设备查（自动解析出 产品码+车型码 再过滤）
python $SK query --imei 868105049574252 --type ECU
python $SK query --product-key kBwCVBq4 --vehicle-model-code K21101 --type ECU,HEP
python $SK query --imei 868105049574252 --version 0242        # 版本(支持前缀: --version 02)
python $SK query --imei 868105049574252 --status 2,3          # 只看 正式/工厂 版本
python $SK query --product-key kBwCVBq4 --keyword steeldust   # 文件名/描述/创建者 关键字
python $SK query --product-key kBwCVBq4 --all --save fw.csv   # 翻页拉全 + 导出 CSV(Excel 直接开)
python $SK query --product-key kBwCVBq4 --json                # 平台原始 JSON(机器可读)
```

配套只读命令：
```bash
python $SK firmware-statistic --product-key kBwCVBq4 --vehicle-model-code K21101 --type ECU
python $SK firmware-products                                  # 产品码列表
python $SK firmware-device-types --product-key kBwCVBq4       # 设备类型列表
python $SK firmware-relate-versions kBwCVBq4,K21101 --version 0242   # 可关联版本
```

🔴 **四条平台语义（实测，别再踩）**

| 现象 | 真相 |
|---|---|
| 加了 `--vehicle-model-code` / `--type` 还返回全库 11000+ 条 | 过滤参数**必须数组写法** `product_key[]` / `vehicle_model_code[]` / `firmware_type[]`；写成 `product_key=x`（无 `[]`）会被平台**静默忽略**、不报错。helper 已按数组发。 |
| `--version` 传不存在的版本仍返回一堆 | `firmware_version` 参数平台**不生效**（传 `0242` 与传 `9999` 返回完全相同的结果）→ 版本过滤是**客户端**做的。 |
| 列表里的"测试/正式/工厂"从哪来 | 由 **`status`** 决定：**1=测试(TEST)、2=正式(ONLINE，`publish_time` 有值)、3=工厂(FACTORY)、0=内研(DEVELOP)**；`firmware_level` 实测恒为 1。`--status` 就按这个过滤。 |
| 同一版本出现多条 | 同版本可因 `part_code` / 状态不同存在多条 → 用 `id` / `firmware_id` / `file_id` 区分，**别按版本号去重**。 |

> 单页上限 `num=100`；**无条件查询会拉回全库 11000+ 条**（慢且无意义），务必带 `--product-key` 或 `--imei`。
> 表格列：版本/类型/状态/part_code/文件名/创建时间/创建者/id/file_id；`--json` 出原始结构；`--save` 出 UTF-8-BOM CSV。

#### 5.1.2 新增固件包

```bash
# 推荐：设备自动解析 + 版本从文件名推断（可以不写 --version）；--desc 必填！
python $SK add --imei 868105049574252 --file V0.2.4.2.bin \
  --desc "移远内部固件，请勿升级！！！" --desc-en "test"

# 先预演：只做解析/查重/命名校验 + 打印将要提交的 payload，**不产生任何上传和写操作**
python $SK add --imei 868105049574252 --file V0.2.4.2.bin --desc "xxx" --dry-run

# 显式指定车型/零部件
python $SK add --file V0.2.4.2.bin --model kBwCVBq4,K21101 --part-code Z0DK \
  --desc "移远内部固件，请勿升级！！！" --desc-en "test"

# 差分包（open_diff=1）：加 --open-diff 1。部分产品（如 电摩E系列-国内/KkbeAhMy）所有固件都开差分
python $SK add --imei N1DQH2546J0169 --file QDM562_diff_rollback.bin --version 0751 \
  --open-diff 1 --desc "移远测试固件，请勿升级！！！"
```

**实测通过的一条完整记录**（2026-09-17，本 skill 用这个流程给 Xaber 300 加了 ECU 0243）：
`file=SteelDustApp_ota.bin(260344B, md5 43555762ba762d1b7fb49dde6061067e)` →
上传名 `V0.2.4.3.bin` → `file_id=121501` → 平台记录 `id=38799 / ECU / 测试 / Z0DK / 0243`。

**QDM559 ECU 0244 / 0245（2026-12-02，做 ECU 互升级压力前上架的一对包）**：

| 设备侧包 | 上传名 | 结果 |
|---|---|---|
| `QDM559_STM32G0B0_APP_01.001.01.002_V01\SteelDustApp_ota.bin`（0x0244）265,504 B | `V0.2.4.4.bin` | `file_id=137351` md5 `ED55166A3AA59EDF0276DD26A51F285C` |
| `..._BETA261124\SteelDustApp_ota.bin`（0x0245）265,536 B | `V0.2.4.5.bin` | `file_id=137352` md5 `A19EC9F66A4A3E978D225BC0231D306A` |

字段照抄既有的 0242/0243 记录：`product_key=kBwCVBq4`(Xaber 300) / `firmware_type=ECU` / `status="1"`(测试) /
`part_code=["Z17H","Z0DK","Z17G"]` / `open_diff=0` / 车型先只挂 `K21101`。
上架后 `firmware-version-select?product_key=kBwCVBq4&firmware_type=ECU` 能选到 0244/0245 才算成功。

> **别自己搓上传脚本**：这条链路（`s3-upload` 表单字段、`relate_version:[]` 报 JSON parse error、
> 缺 `productVehicleModelStringList` 报 1001、object 数组 vs 字符串数组）本 skill 的 `add` 全都处理好了。
> 2026-12-02 用自写脚本多花了十几轮才通，最后发现 `add --file V0.2.4.4.bin --model kBwCVBq4,K21101 --part-code Z0DK --version 0244 --desc ...` 一条就够。


**QDM562 记录**（2026-11-02，设备 IMEI 864107081450429 / PK `Up2aItEp` / VMC `K25901` / part_code `Z0BQ`）：
平台上 `0764` 等版本已被占，改用 **`07F4`/`07F5` 作为平台标签**。**标签方向的读法是"升到哪个版本"**：
`0765->0764` 的差分包（回滚 bin）写 **07F4**、`0764->0765` 的差分包（升级 bin）写 **07F5**，
与 `device.yaml` 的 `path_a=07F4 / version_a=0764`、`path_b=07F5 / version_b=0765` 一一对应。
**平台包内容用 FBFMake 差分 bin，不是版本包 zip**（2026-11-02 用户明确纠正过一次：先看兄弟包 md5 相同
就断定"平台装的是内层装载 zip"是错的推断，那条只能说明有人传过全量包，不代表压力测试要的是它）。
- `add --version 07F4 --open-diff 1 --upload-name ECU_EG800AK_IMG_V0.7.F.4.zip` → `id=39782`；
  随后 `replace --id 39782 --file QDM562_diff_rollback_765_to_764.bin --upload-name ECU_EG800AK_IMG_V0.7.F.4.bin`
  → `file_id=128962 / md5 7c61d65046039c0e57d16d9becab977c / 106,496 B`
- 同理 `id=39783` → `QDM562_diff_upgrade_764_to_765.bin` → `file_id=128963 / md5 e3f9b208e69a87253d8dfaf4728d96b8 / 110,592 B`
- 换内容类型（zip→bin）时用 `replace --upload-name` 把扩展名一起改掉，**V 段必须仍等于版本号**
  （`V0.7.F.4` → `07F4`），否则平台提版本与 `firmware_version` 不符 → `4025`。
- **平台标签(07F4) ≠ 设备上报版本(0764)**：压力脚本 `device.yaml` 用 `path_a/path_b` 提平台标签、
  `version_a/version_b` 校验设备真实上报版本，`otaCurrentVersion` 必须填后者。

执行顺序（与 HAR 逐字对齐）：
`require-attribute`(自动选 part_code) → `otaRateSupport` / `contains/mower`(探测，仅打印) →
**真实上传** `upload/init → upload/part(GET 预检 + POST 分片) → upload/complete` →
`s3-upload-by-path`(拿 file_id) → `permission-new` → `firmware-relate-version-new`(取候选) →
`add-firmware-new`(提交) → **回查确认**。

##### 文件命名规范（**V 必须大写**，否则平台拒绝）

```
name V.x.x.x.bin              例: 0RV /VIrom V0.1.0.3.zip
name Vx.x.x.ext               例: 0RV_IVIrom_V0.1.0.3.bin
name_Vx.x.x_name.ext          例: Aura DIS V1.5.9 encrypted.bin / Aura DIS V159 encrypted.bin
```
- 平台**按上传文件名提取版本号**，`add` 默认把上传名改成 `V<x1>.<x2>.<x3>.<x4>.bin`
  （`display_name`），源文件叫什么无所谓。
- **要沿用项目惯例的名字（如 `ECU_EG800AK_IMG_V0.7.F.4.zip`、内容是 zip）就加 `--upload-name`**
  （2026-11-02 加的标志，默认行为不变）。名字里必须能被平台提出版本号，否则 `4025`。
  例：`add --version 07F4 --upload-name ECU_EG800AK_IMG_V0.7.F.4.zip` → 平台列表显示 `.zip`，
  与同车型兄弟包 `ECU_EG800AK_IMG_V7.6.4.zip` 一致。
- **裸名不允许**：`032e.bin` → 平台提取 `null` → `4025 固件版本(X)与文件版本(null)不一致`。
- 不足 4 段按平台规则**前面补 0**：`V4.4.4 → 0444`（实测 `ECU_IMG_V4.4.4.bin` 在平台上就是 `0444`），
  `V159 → 0159`；helper 生成的包名为 `V0.4.4.4.bin` / `V0.1.5.9.bin`。
- 版本号含 `V` 前缀也能吃：`--version V0.2.4.3` = `--version 0243`。

##### 五条硬规则（都是实测撞出来的）

1. **`description` 必填**：不传 → `add-firmware-new` 返回 **`1009 descriptionmust not be blank`**
   （2026-09-17 实测）。helper 现在**在上传二进制之前**就拦下来报错，不会白传一次包。
   中文放 `--desc`，英文放 `--desc-en`（`description` 取两者之一，都传则中文优先）。
2. **上传分片必须用「上传专用会话」**：`file-upload-test.ninebot.com` 的 GET/POST **不能带
   `content-type: application/json`，也不能带平台 cookie**。踩过的坑：复用 `_session()` 时它带着
   JSON content-type，而 requests **只在 header 缺失时才**补 multipart 的 Content-Type，
   于是发出「声明 JSON、实际 multipart」的请求 → 服务端直接
   **`HTTP 500 {"error":"Internal Server Error","path":"/upload/part"}`**。
   helper 用 `_upload_session()`（无 cookie、无 content-type）解决，别改回去。
3. **MD5 必填**：`md5_verify_code` 传 32 位小写 MD5（helper 自动算；必须与真实二进制 md5 一致）。
4. **二进制必须真上传**：只调 `s3-upload-by-path` 只注册元数据，`add-firmware-new` 拿不到文件版本 → `4025`。
   平台已有相同 md5+文件名时 `upload/init` 返回 `pass=true` → 自动**秒传**（跳过二进制，实测可用；
   第一次上传成功后重跑同一条命令就是秒传路径）。
5. **差分（差分包）要显式加 `--open-diff 1`**：平台新增页第 2 步有「是否支持差分升级」开关，payload 字段
   `open_diff`（默认 **0**）。加差分/差分升级包必须传 1，否则平台当普通全量包处理。
   **产品维度可能默认全开**：实测 `电摩E系列-国内(KkbeAhMy)` 全部 58 条 ECU 包 `open_diff` 均为 1；
   加包前先 `query --imei <SN> --type ECU --json` 看同车型兄弟包的 `open_diff`，跟着设即可。
   （`firmware_diff_data` 是每个历史版本单独上传的差分包数组，一般不填；平台 `open_diff=1` 时可自动生成差分。）

新增前保护（v2.1 新增）：
- **自动查重**：同 车型+类型+版本（有 part_code 时优先比对 part_code）已存在 → 直接拒绝并列出已有记录；
  确认要重复添加才加 `--force`。
- **`--dry-run`**：上传/权限/提交全部跳过，适合先确认"车型/版本/part_code/包名"对不对；
  缺 `--desc`、命中重复时都会在预览里给出显式警告。
- 提交成功后自动**回查**该 `file_id` 是否已出现在固件列表，给出证据。

✅ `>5MB` 的多分片上传**已于 2026-11-02 平台实测通过**（QDM562 ECU 07F5，8,503,216 B，2 分片）：
`totalBlock = ceil(size/5MB)`，每片的 `size` 字段固定传 `5242880`（与浏览器一致），
每片 `md5` 传该片自身的 md5（单片时等于整文件 md5，与 HAR 一致）。
**自证完整性的办法**：把本地按同样切法算出的分片 md5 与服务端返回的 `etag` 逐片比对——
实测两片 etag `5812f892fc3e03b945296a28676b512d` / `f4177e3872d649ec6279f3c66e41c1dc` 与本地算出的一致，
说明落地字节无失真。
（同日 07F4 走的是**秒传**：内容与平台已有 0764 包 md5 相同 `92cdb4b514e0d2cceae8887a64d19fbb`，
init 直接 `pass=true` 复用对象、`s3-upload-by-path` 另发一个新 `file_id`，两条记录互不影响。）

#### 5.1.3 cmd 里中文显示成乱码怎么办
本机 `PYTHONUTF8=1` → 脚本输出的是 UTF-8 字节，而 cmd 默认码页 936 会显示成 `鎴愬姛`。
**跑助手的命令前先加 `chcp 65001 >nul`**（脚本自身也把 stdout 固定为 UTF-8）。纯显示问题，不影响数据。

#### 5.1.4 替换 / 编辑已有固件包（`replace`，edit-firmware-new）—— v2.2 新增

> 接口来自 **2026-09-23 的真实 HAR**（`media/098044d5…iot-test.ninebot.com.txt`，人工在平台上把 0760 包的**二进制替换成新版**那次）。
> 「新增(add)」= **造一条新记录**；「替换(replace)」= **改一条已有记录**。两者端点 / 请求头 / 字段集都不同：

| | 新增 (`add`) | 替换/编辑 (`replace`) |
|---|---|---|
| 端点 | `POST /hardware/firmware/add-firmware-new` | 先 `GET /hardware/firmware/firmware-info?id=<id>`，再 `POST /hardware/firmware/edit-firmware-new` |
| `url-request-code` | `firmware:add` | **`firmware:edit`**（写错会被拒） |
| 请求体 | 22 字段 | **20 字段**（无 `firmware_type`/`firmware_level`/`skinName`/`big_file_url`/`file_use_type`） |
| 版本来源 | `--version` / 文件名推断 | **沿用原记录**；上传名也必须沿用原 `file_name`（平台按文件名提版本，改名=改版本） |
| `id` | 无 | **必填**（记录 id，不是 file_id） |

```bash
SK=scripts/ninebot_ota.py

# 1) 把已有包（id=38896 / 0751）的二进制换成新文件：
python $SK replace --id 38896 --file QDM562_diff_rollback_V03_to_751.bin --version 0751
# 2) 只改关联车型/part_code，不换二进制（省略 --file）：
python $SK replace --id 38896 --add-model cLlkhxD9,K05910 --part-code Z08A,Z0DB,XV
# 3) 照抄另一条包（id=38706）的 车型列表 + part_code（做配对包最省事）：
python $SK replace --id 38896 --like 38706 --file QDM562_diff_rollback_V03_to_751.bin
# 4) 先预演：只打印将提交的 payload，不上传、不写平台
python $SK replace --id 38896 --file xxx.bin --dry-run
```

**参数语义（除 `--id` 外都可选，缺省 = 沿用原记录）**

| 参数 | 说明 |
|---|---|
| `--id` | **必填**：固件记录 id（`query` 输出表格里的 `id` 列，**不是** file_id） |
| `--file` | 新二进制路径；省略 = 只改属性、不换文件 |
| `--version` | 默认沿用原记录 |
| `--part-code` / `--model` | **覆盖型**：直接替换（`--model` 多组用 `;` 分隔，每组 `pk,vmc`） |
| `--add-model pk,vmc` | **追加型**：保留原有关联再追加（多组用 `;` 分隔） |
| `--like <id>` | 从另一条记录照抄 车型列表 + part_code |
| `--desc` / `--desc-en` / `--open-diff` / `--status` | 不传则沿用原记录 |
| `--upload-name` | 覆盖上传文件名（默认**沿用原 `file_name`**）。只在「换了内容类型」时用（比如把 zip 内容换成差分 bin，顺手把 `.zip` 改成 `.bin`）；**名字里的 V 段必须仍等于版本号**，否则平台提出来的版本与 `firmware_version` 不符 → `4025` |

**为什么用替换而不是「删了重建」**：固件 `id`/`firmware_id` 保持不变，已存在的升级任务与设备端索引不会失效；重建会留下重复记录（本环境已出现过 0227、022F 各两条）。

**查重命中时怎么办**：`add` 报「同车型同版本已存在」**不是**加 `--force`，正确动作是 `replace --id <已有的 id>`。

> 改完固件相关代码先跑离线自测（已覆盖 edit 链路，**52 项断言**，不联网不写平台）：
> `python scripts/selftest_firmware.py --har "media/098044d5…iot-test.ninebot.com.txt" --file <任意 bin>`

### 5.2 升级 / 回滚 / 状态
```bash
python scripts/ninebot_ota.py upgrade  869004070113552 032E        # 升级到 032E（自动读当前版本作 otaCurrentVersion）
python scripts/ninebot_ota.py rollback  869004070113552 022f        # 回滚到 022f
python scripts/ninebot_ota.py status   869004070113552              # 当前版本+最近历史
```

### 5.2.1 🔵 蓝牙升级（平台下发 `c:ota` 指令 + APP 经 BLE 刷写）
普通 `upgrade`/`rollback` 走的是**静默 FOTA**（`auto-group-send`，平台经蜂窝/T-BOX 直接推给车机）。
**蓝牙升级是另一条接口**：平台先下发一条 `c:ota` 指令（`/api/iot/send`，`actual_ota_type=2`），之后**必须靠手机 APP 经蓝牙把固件真正传下去**（APP 侧「开始升级」）。两端职责不同：

```bash
# 1) 平台下发蓝牙升级指令（脚本会自动按 actual_ota_type=2 在 get-upgrade-history 核验）：
python scripts/ninebot_ota.py ble-upgrade 869004070113552 032E   # 目标版本 032E，部件默认 ECU

# 2) 手机 APP 经 BLE 开始刷写（device_control.py 那条线）：
C:/Users/venus.li/.workbuddy/binaries/python/versions/3.13.12/python.exe scripts/device_control.py ble_upgrade_app --wait-task 30
#    -> 自动：设备信息页→检查固件更新→固件升级页(NBReactActivity)
#    -> 点「下一步」→「确认升级」→「开始升级」经 BLE 把固件刷入 ECU
#    ⚠️ 前置：平台已 ble-upgrade 下发 + 车辆经蓝牙连上手机（否则升级页只显示"已经是最新固件"，无任务可点）
# 3) 手工查 BLE 任务进度：OTA管理 → 单元升级 → 升级详情；或接口 get-upgrade-history 筛 actual_ota_type=2
```

#### ⛔ BLE 升级核验的常见误区（务必区分两条指令日志通道）
- ❌ **不要用 `commands --watch` 核验 BLE**：它查的是「平台→车机(蜂窝)指令日志」(`/service/iot-console-api/device/command`)，
  BLE 的 `c:ota` 走「平台→手机 APP」蓝牙通道，**不会落进那条日志**，永远查不到。
- ✅ **核验路径是 `get-upgrade-history`**（OTA管理→单元升级→升级详情 背后的接口）：
  - 关键字段 `actual_ota_type`：**1** = 远程/静默 FOTA，**2** = 蓝牙升级
  - 关键字段 `upgrade_status`：**-1** 待升级(等APP开始)｜**0** 升级中｜**1** 升级成功｜**2** 升级失败
  - BLE 任务刚下发时 get-upgrade-history 有 ~1 分钟异步延迟才出现；`status=-1` 即"已下发成功、等 APP 经蓝牙开始"
- ✅ `ble-upgrade` 命令内部已自动按 (actual_ota_type=2 + part_type + 最近创建) 轮询核验并打印结果

> 与静默 FOTA 关键差异：① 端点不同（`/api/iot/send` vs `auto-group-send`）；② 单部件、带 `cmdCode:c:ota`+`actual_ota_type:2`；
> ③ 平台只下发指令，**固件传输靠 APP 蓝牙**，故 BLE 任务初始 `status=-1`(待升级)，直到 APP 经蓝牙开始后才流转到 0/1/2。
> 参考实现：`D:\work\QDM559\脚本\升级脚本\QDM551平台IOT升级压力_V21.py` 的 `fota_bluetooth_download_api` / `fota_update(ota_type="app")`。

#### ⛔ 远程 FOTA 红线：升级中别重复下发、别杀上报进程（2026-12-02 实测两次翻车）

| 动作 | 平台表现 | 任务号 |
|---|---|---|
| 升级途中把跑脚本的进程杀掉 | `数据流上报，任务被终止` → `upgrade_status=2` | 45407968 |
| 紧接着重新下发（上一个还没被判结束） | `处理中，请勿重发` / `OTA远程失败` | 45407978 |

正确顺序：**先查 `get-upgrade-history`（`upgrade_status=0`）确认为空** → 再下发；确实要停旧任务，
用 `POST /api/iot/fore-close-device-ota-task`（body `{"sn":"<SN>","ota_task_result_id":<id>}`）显式收掉，
**收掉之后不要立刻重发**，等平台把它判成终态（`upgrade_status` 不再为 0）再发。

### 5.3 🚀 一站式 `fota`（把"加包+升级+回滚"一次跑完，最少对话轮次）
```bash
python scripts/ninebot_ota.py fota 869004070113552 \
  --files 032e.bin,032f.bin \
  --versions 032E,032F \
  --rollback-to 022f
```
该命令内部依次：① 解析设备车型/零部件 → ② 注册缺失的包（已存在则跳过） → ③ 升级链路 `当前→032E→032F` → ④ 回滚到 `022f` → ⑤ 每步轮询+校验并打印结果。**一次调用 = 之前 5+ 轮对话 + 多个临时脚本**。

### 5.4 设备实时数据查询（v1.7.1 新增，来自 iot-console-api）
基于 `resolve_device` 解析的 `deviceId/deviceName/productId/productKey` 自动调用平台实时/历史数据接口，无需关心参数拼装。接口清单从浏览器 HAR 导出（`/service/iot-console-api/realTimeData/*`、`historyData/*`、`ai/vehicle/*`）提取：
```bash
# 一键聚合：整车实时 + 车辆状态 + 报警 + 故障告警 + 事件 + 电池 + 电池日志 + 字段 + 天气 + 最近24h在线历史
python scripts/ninebot_ota.py device-data <SN或IMEI>

# 各数据独立查询（返回单接口原始 data 段）：
python scripts/ninebot_ota.py device-alarm  <SN>   # 报警列表（faultCode/level/remark/经纬度）
python scripts/ninebot_ota.py device-warning <SN>   # 故障/告警（ai/vehicle/warning，分页）
python scripts/ninebot_ota.py device-event  <SN>   # 事件列表（开关机/骑行等 eventCode/eventValue）
python scripts/ninebot_ota.py device-bms    <SN>   # 电池(BMS)实时数据
python scripts/ninebot_ota.py device-bmslog <SN>   # 电池日志
python scripts/ninebot_ota.py device-status <SN>   # 车辆状态（soc/速度/电压/电流/档位/在线）
python scripts/ninebot_ota.py device-dataflow <SN>  # 数据流（默认 SOC/车速/总电流/总电压，--fields '{"k":"v"}' 覆盖）
python scripts/ninebot_ota.py device-online-history <SN>  # 在线状态历史（--hours N，默认24h）
python scripts/ninebot_ota.py download-tasks          # 固件下载任务列表（与设备无关）
```
> 注意：`device-warning` 返回 `total:0` 表示当前无故障告警（正常现象）；`alarm`/`event` 才是设备实际产生的报警与事件记录。

### 5.5 轨迹查看与导出（v2.4.0 新增，客户口径：以车联网轨迹为准）

**判定口径**：测试 APP 的车辆轨迹异常不算问题，**以车联网（平台）轨迹为准**。这是 2026-11-02 与客户、研发在群里确认的口径，轨迹类问题作为单独测试项走，先看车辆 GPS → 车联网这一段平台上有没有正确上报，APP 显示只作参考。

**平台现状**：九号车联网平台本身**没有轨迹页面、也没有一键「导出轨迹文件」的入口**。看轨迹靠客户提供的一个 Chrome 扩展，把 `/service/iot-console-api` 里「车辆运行数据 → 原始数据」的 GPS 点画到地图上。

查轨迹（人工，最省事）：

1. Chrome 地址栏进 `chrome://extensions/`，确认右上角「开发者模式」已开；
2. 把「车联网可视化工具」文件夹直接拖进扩展页，装好后出现「九号车联网可视化 1.0」；
3. 登录 `iot-test.ninebot.com`，进 **车辆运行数据 → 原始数据**，点左侧绿色「点击可视化」；
4. 等地图加载：**粉点 = GPS 轨迹点，红点 = 当前定位**，底图 Mapbox Streets 可切图层。

两个前提：扩展只在「原始数据」页生效；地图加载要等一会，不是卡死。

要落成文件（kml / Excel，进路测报告）：

1. 「原始数据」页按时间段筛该车辆记录，导出或复制含经纬度的数据行到 Excel；
2. 有 NMEA 原始语句的，用 QGNSS 把 NMEA 转 kml；
3. kml 导入图新地球设坐标颜色；
4. 与 RTK 高精度轨迹、APP 轨迹拼图对比截图，作为路测附件。

接口取数：`device-data` / `device-alarm` / `device-event` 返回的记录里带经纬度字段，批量取点时直接走这些子命令，别开浏览器爬页面（见 §5.4）。若平台以后放出轨迹/历史位置接口，按 `realTimeData`、`historyData` 两个前缀去找。

材料：客户《车联网可视化工具使用_v1.0》https://quectel.feishu.cn/wiki/FyVzwYJjFiZF3Gk4wTIc5W1WnAd ；项目内沉淀见《【项目知识】九号项目》https://quectel.feishu.cn/docx/KJt1dNjfboUQkixf1I0cnS2unXe

---

## 6. 安全与注意

- Cookie 是会话凭据，不要外泄；过期后从浏览器刷新 `COOKIES`。
- 升级/回滚是真实 OTA 任务，会写设备；下发前确认 IMEI/版本无误。
- 升级前确认设备**不在升级中**（`get-parts-version` 的 `part_in_upgrade` 应为 0），否则新任务可能冲突。
- 固件包“标签版本”与设备“真实版本”可能不一致（见 §2），不要以标签相等作为唯一成功判据。
- `get-upgrade-history` 偶发“服务器异常”，属正常瞬态，helper 已做容错。

---

## 7. 本次提速/避坑总结（给后续会话）

之前踩过的弯路，现已固化进 skill，避免重蹈：
1. **加错车型**：之前把 032E/032F 加到了 Xaber(K21101) 而非设备实际的 N3(K15804)，导致升级报错。→ 现在 `add --imei` 自动按设备解析车型/零部件，杜绝手填错误。
2. **二进制未真上传** → `4025`。→ `s3_upload` 已含 init/part/complete 完整流程。
3. **文件名决定版本**：裸名 `032e.bin` → null。→ `add` 自动用 `V0.3.2.E.bin` 命名。
4. **没有 FOTA 命令**：之前现写 `fota_upgrade.py` 反复调试（JSON 解析错、partTypes 格式错）。→ 现已内置 `upgrade`/`rollback`/`status`/`fota`。
5. **校验逻辑错**：用"设备版本==包标签"判等，而两者本就不同（032E→023e）。→ 改为"平台任务状态为主 + 设备版本变化为辅"。
6. **历史接口瞬态报错**卡死轮询。→ 连续失败转版本回退校验。
7. **散落多个临时脚本 + 多轮对话**。→ 全部收敛进一个 `ninebot_ota.py`，`fota` 一条命令完成全链路。
8. **4G Only 测试集混入“4G 连接但期望不可控”用例**：如精准续航-01-010（4G 下开启期望“无法同步到车辆仪表”）、彩蛋功能-01-009（4G 下开启期望“提示连接蓝牙”）。当前大部分设置项已可通过 4G 云通道控制，此类用例已失效。→ 清理原则：**测试集名含 “4G Only” 时，只保留 4G 通道可执行的用例；凡前置写“4G 连接”但期望写“不能同步 / 提示连蓝牙 / 无法到仪表”的行，直接删除**。
9. **执行方法要“读取导航→页面导航→滚动识别→执行/取数”四步 + 每页截图作证**：曾因车辆关机态在首页来回瞎点、没有用页面树导航（`go_to_page`）而原地打转。正确做法：先 `texts`/`dump` 看入口 → `go_to_page`/`cmd --path` 导航 → `swipe`+`texts` 滚动找元素 → 点按/读属性；**截图是平台要的测试证据，每到一个页面必截**。需要蓝牙的「车辆详情/基本数据、超级仪表、用车人管理、感应解锁、NFC」当前无蓝牙环境一律跳过、整行留空不标。

10. **车辆详情 sheet 大量用例被误判"不能执行"而整批留空（2026-08-10 纠正）**：之前把"开关机/座筒/闪灯鸣笛"错判成"要物理按键/蓝牙、不能执行" → 整批留空，但这是 **4G Only** 测试集，这些操作本就走 4G 云通道、APP 侧可执行。正确分类见 §8.5.5：✅ 4G 可执行（开关机/闪灯鸣笛/车辆4G连接状态/车辆图片/更多功能卡片）、⛔ 标记 N/A（座筒=整车无座桶）、⏭️ 留空跳过（BLE=感应解锁/仪表/基本数据/用车人管理/骑行记录；物理=充电；GPS=车辆定位）。**执行任意用例前先看 §8.5.5 判定表，拿不准就问用户，不要默认"不能执行"。**
11. **固件包查询"过滤不生效"其实是参数写法错（2026-09-17）**：`vehicle_model_code=K21101` 这类**不带 `[]`** 的过滤参数会被平台**静默忽略**，返回全库 11000+ 条却不报错，极易误判成"平台不支持过滤"。必须用 `product_key[]` / `vehicle_model_code[]` / `firmware_type[]`（可重复出现多个值）。详见 §5.1.1。
12. **`firmware_version` 参数平台不生效**：传 `0242` 与传 `9999` 返回完全相同的全量结果 → 版本过滤改在**客户端**做（`--version`，支持前缀）。同一版本可能有多条记录（不同 part_code/状态），用 `id`/`file_id` 区分。
13. **列表里的"测试/正式/工厂"不是 `firmware_level`，而是 `status`**：`1=测试 2=正式(有 publish_time) 3=工厂 0=内研`；`firmware_level` 实测恒为 1。按类型统计/筛选走 `status` 或 `firmware-statistic`。
14. **版本号不足 4 段要前面补 0**：平台上 `ECU_IMG_V4.4.4.bin` 提取出的版本是 `0444` 而不是 `444`；helper 的 `normalize_version('4.4.4')` 会生成 `0444` + 包名 `V0.4.4.4.bin`。另外从文件名推断版本时要**先去掉扩展名**——`.bin` 的 `b` 是 hex 字符，会被误当成第 4 段。
15. **新增固件包必须先 `--dry-run` / 查重**：同车型同版本重复加包会污染平台（本环境已出现 0227、022F 各两条的重复记录）。helper 现在默认查重拦截，`--force` 才允许重复提交。
16. **`PYTHONUTF8=1` + cmd 码页 936 = 中文乱码**（显示成 `鎴愬姛` 而不是 `成功`）：跑助手命令前先 `chcp 65001 >nul`，或直接看 `--save` 导出的 CSV（UTF-8-BOM，Excel 打开正常）。
17. **新增固件的分片上传曾全部 500（2026-09-17 定位并修复）**：`POST file-upload-test.ninebot.com/upload/part` 返回
    `HTTP 500 Internal Server Error`。根因是**复用了带 `content-type: application/json` 的 API 会话**——
    requests 只在 header **缺失**时才补 multipart 的 Content-Type，于是发出去的是"声明 JSON、实际 multipart"的请求。
    修复：改用 `_upload_session()`（无 cookie、无 content-type，与 HAR 一致）。**别把上传请求改回 `_session()`。**
    注意旧版脚本也带着这个 bug，只是它**不检查响应**，所以错误被静默吞掉（`s3-upload-by-path` 仍可能拿到 file_id，
    最后在 `add-firmware-new` 才炸）。现在每一步都校验 `resultCode`，失败立刻抛错。
18. **`description` 是必填字段**：不传 → `add-firmware-new` 返回 **`1009 descriptionmust not be blank`**（实测）。
    必须在**上传二进制之前**就拦下来（helper 已这么做），否则白传一次包。中文用 `--desc`，英文用 `--desc-en`。
19. **「替换固件包」是独立接口，不等于重新 add（2026-09-23 固化）**：平台改一条已有固件包（换二进制 / 改关联车型）走
    `GET /hardware/firmware/firmware-info?id=<id>` + `POST /hardware/firmware/edit-firmware-new`
    （**`url-request-code = firmware:edit`**），请求体 **20 个字段**（比 add 少 `firmware_type`/`firmware_level`/
    `skinName`/`big_file_url`/`file_use_type`）。用 `add --force` 重建会留下重复记录，并让已有升级任务/设备端索引失效。
    helper 已内置 `replace` 子命令（§5.1.4），上传名必须沿用原 `file_name`，否则平台会改掉版本号。
20. **包能否被某台车匹配到由 `part_code` 决定，而 `part_code` 就是该零部件 pn 的前 4 位**（实测）：
    设备 ECU pn=`Z08AVBN26HRD0015` → `part_code=Z08A`；E300P MK2 的 pn=`XVBVN26HRD0009` → `XV`。
    **给包追加关联车型时，必须同时确认 `part_code` 覆盖目标设备硬件的 pn 前缀**，否则平台上"看着关联了车型"、
    实际设备 FOTA 时匹配不到这个包（表现为找不到升级包 / 无可用版本）。
21. **同一对差分/回滚包要配成同一套 车型 + part_code（2026-09-21/23 实测）**：升级包与回滚包是配对产物
    （如描述里的"0751--->0760"），只把升级包关联到某车型、回滚包漏掉，就会出现"能升不能回"。
    取配对范围最省事的做法是 `replace --like <另一条配对包的 id>`。

---

## 8. 设备端 APP UI 控制（手机上九号出行 App 自动化）

当用户要「控制设备 APP / 点击某个按钮（如闪灯鸣笛、鸣笛、闪灯）/ 查看 APP 是否已启动 / 截屏看效果 / 列出界面文字」时，**走本机已连接的 Android 设备**，用 `scripts/device_control.py`（uiautomator2，相对定位）。

⚠️ **优先用 `device_control.py` 的 helper 命令（一条指令完成、坐标由框架动态算）。只有当某功能没有现成 helper 能一条指令完成时，才走兜底方案 `adb shell uiautomator dump` → 解析 XML → 算中心 → `input tap`（详见 §8.13）。** helper 已覆盖的功能（tap/swipe/screenshot/go_to_page/get_*/retry/run/组合指令）一律走 helper，不要手敲 adb 重走老路——除非真的没有对应 helper。

### 8.1 环境（一次性，已配好可跳过）
- Python 用隔离 venv：`C:\Users\venus.li\.workbuddy\binaries\python\envs\default\Scripts\python.exe`
- 已装 `uiautomator2`；已对设备执行 `python -m uiautomator2 init`（atx-agent 跑在 9008 端口）
- 已连设备序列号：`A2TBVB2C27014459`（已写死在脚本 `DEFAULT_SERIAL`）
- 九号出行 APP 包名：`com.ninebot.segway`

若报 `uiautomator2 未安装` 或连接失败，先重跑上面两条安装/初始化命令。

### 8.0 ⭐ 通用测试执行工作流（最简原则，所有用例执行都走这套）

**不要为每条用例写新脚本、也不要在首页瞎点乱走。** 统一用下面 4 步，越简单越好；全程用 XML 文字（`texts`/`dump`）当眼睛、用截图当证据：

1. **读取页面导航**：当前页先 `texts`（或 `dump`）看有哪些可点入口/控件，用 XML 文字判断「能去哪、要点的字叫什么」。**不靠猜、不靠记忆、不乱点**。
2. **页面导航**：到目标页用页面树导航 `go_to_page --page <id>`（BFS 最稳，见 §8.10）；需逐级下钻用 `cmd --path "更多功能,xxx"`。**不要自己手写坐标点按**。
3. **页面滚动识别元素**：目标页上 `swipe` 滚动 + `texts`/`dump` 收集文字，定位要操作或读取的元素（长列表/折叠区尤其要滚到底）。
4. **执行操作 / 获取数据**：点按控件（`cmd`/`tap`/`retry`）或读元素属性与文字（数据获取）。判定一律以**元素属性（`checked`/`text`）** 为准。

> **截图是测试证据（平台要靠它证明你做了测试）**：每到达一个页面、每做一次关键操作，都必须 `screenshot` 存图；回填 Excel 时贴到 P/Q/R 列（按 §8.2.5 尺寸锁行内）。**没截图 ≈ 没做测试**。纯读取类页面也要截图存档。

> **简单优先**：能一条 helper 完成就一条（`cmd`/`tap`/`screenshot`/`go_to_page`/`texts`）；多步才用 `run --json` 串；脚本没有的兜底走 §8.13。**不要在脚本里为每个按钮新写 Python**。

> **需要蓝牙(BLE)的功能 —— 当前测试环境不连蓝牙，一律跳过、不执行、不标 Blocked（留空即可）**：详见 §8.5.1。遇到这些模块直接跳过，不写 PASS/FAIL、不写 Blocked 原因、整行留空。

#### 8.0.1 ⭐ 测试用例执行循环（读→执行→回填→下一条，同用例合并）

把上面 4 步套进一个**机械循环**，用配套脚本 `scripts/execute_testcases.py` 管 Excel 的读/写/分组/贴图，Agent 只负责「按步骤在真机执行 + 截图」这一件需要判断的事。

**循环（每个用例组走一遍）：**
1. `next` → 脚本找出**第一条 J 列仍为空**的用例组（按「用例编号」分组），打印它的 模块/测试项/步骤/期望。**同一条用例被拆成多行（相同用例编号）时，归为一组，只执行一次。**
2. **执行**：Agent 按该用例的「前置/步骤」翻译成 `device_control.py` 指令——先 `go_to_page --page <id>` 或 `cmd --path` 导航到功能所在页（功能位置见 §8.5.6，例如「精准续航」在 `more_functions` 中层），再 `cmd --target "功能名" --action on/off/toggle/state` 操作并 `--evidence` 出分步截图；要看主页面的用 `precise_range_status`（见 §8.5.4）。**严格按 §8.5.6 的页面位置导航，不要在首页瞎点乱搜。**
   - **取证三张图（P/Q/R）必须覆盖「下发前状态 + 下发动作 + 接收结果」，但「平台图」是否要截取决于功能类型（详见 §8.0.2）**：
     - **云端受控指令类**（闪灯鸣笛、离车自动上锁、驻车感应、BLE 升级 `c:ota` 等）：① 平台原始页面 = 下发前功能所在页（如 more_functions 关闭态）；② 下发 = 点击/触发那一下（tap 截图）；③ 接收 = 执行后结果页（开关翻到开启态、home 图标出现）。「平台下发记录页」真实截图走 §9.7 的 web-access 流程，回填到 **S 列**。
     - **APP 本地配置类**（精准续航、低电量延长续航等纯 APP 偏好）：平台**不下发任何指令**，无需截平台图、**S 列填 N/A**；三张图只截 APP 侧（关闭态 home / 点击动作 / 开启态 home），用首页图标或开关 checked 判据证明状态切换。
3. `record` → 把该用例组的 **J 实测结果 / L 实测记录 / M 备注** 写回，并把取证截图（最多 3 张，即上面的 平台原页面/下发/接收）嵌入 **P/Q/R** 列。**图片处理铁律：整图【等比缩放(拉伸)】到能塞进一行、内容不裁剪**；脚本把图缩放到 ≤240×530px（对应行高 ≈ 图高×0.75pt ≈ 398pt，适配 Excel 409pt 行高上限），每张正落在所在行内、不溢出到下一行；home 等需要标注位置的图用 `prepare_evidence.py fit_mark` 在原图整图上画红框再整体缩放。**禁止用裁剪(band/crop)把内容切掉**。同编号的多行**一起**填同样的结果与截图。脚本同时把该编号记入 state，下次 `next` 自动跳过。
4. 回到 1，直到 `status` 显示 `done==total`。

**列约定**（脚本自动探测表头；P/Q/R 缺则补「截图1/2/3」表头）：`J=实测结果`、`K=Blocked-NoRun原因`、`L=实测记录`、`M=备注`、`P/Q/R=3张取证截图`。

**命令：**
```bash
SK=scripts/device_control.py
PY=python
XLSX=IK-QP-012-07_ODM_QDM522_TestCase_整车_V4_4G_Only_1_执行化.xlsx

# 1) 取第一条未执行用例组
$PY scripts/execute_testcases.py next   --xlsx $XLSX --sheet 精准续航
# 2) (Agent 按步骤用 $SK 在真机执行、截图取证，例如)
$PY $SK cmd --target "精准续航" --action toggle --evidence ./ev/pr_toggle
$PY $SK precise_range_status --out ./ev/pr_home.png
# 3) 回填：同编号多行一起写，3 张图贴 P/Q/R
$PY scripts/execute_testcases.py record --xlsx $XLSX --sheet 精准续航 \
     --id 精准续航-01-002 --verdict PASS \
     --record "APP侧开启/关闭成功，首页图标切换，APP首页续航同步" \
     --remark "骑行>5km/充电需实车环境，本次未验证" \
     --imgs ./ev/pr_before.png ./ev/pr_toggle.png ./ev/pr_after.png
# 4) 进度 / 重测
$PY scripts/execute_testcases.py status --xlsx $XLSX --sheet 精准续航
$PY scripts/execute_testcases.py reset  --xlsx $XLSX --sheet 精准续航 --id 精准续航-01-002   # 清空重测
```

> **铁律（v1.9.6）**：只有**真正执行过**的用例才填 J/L/M/P/Q/R；未执行（Blocked/缺环境）的整行 J/K/L/M/P/Q/R **全部留空**，不得预填 PASS、不得贴图。判定：某行 J 有值但 L/K 全空 → 视为「未执行被预填」，必须 `reset` 清空后重测。
> **同用例合并执行**：多条用例若「用例编号」相同（被拆行），视为同一条——只跑一次、截图一次、结果/图片写回所有同行，避免重复劳动与结论不一致。

#### 8.0.2 ⭐⭐ 测试用例回填铁律（截图 / 平台 / 本地配置 —— 2026-08-10 十轮迭代血泪总结）

把用例跑完只是半截，**回填得让任何人一眼看懂"你确实测了、且图与步骤对得上"**才是交付。下面四条是硬约束，违反任意一条都打回重做：

**① "平台"是什么（先对齐术语，否则会截错图）**
- **"平台" = `iot-test.ninebot.com` 网页控制台**，具体是「车辆运行数据 → 原始数据 → **指令下发** Tab」（接口 `GET /service/iot-console-api/device/command`）。**平台 ≠ 手机九号出行 APP**，APP 是 `device_control.py` 控制的设备端 UI。
- 用户说"截平台的图 / 看平台有没有下发" → 指网页控制台截图，**不是**手机 APP 截图。早期好几轮把手机 APP 图当平台图交，全部被打回。

**② 功能分两类，决定要不要截平台图 / S 列怎么填**
| 类型 | 例子 | 平台是否下发指令 | 取证图 | S 列（平台指令下发日志） |
|---|---|---|---|---|
| **云端受控指令** | 闪灯鸣笛、离车自动上锁、驻车感应、**BLE 升级 `c:ota`** | ✅ 是 | 截 APP 三张（下发前/下发动作/接收结果）+ **平台下发记录页截图** | 嵌平台真实截图（见 §9.7） |
| **APP 本地配置** | **精准续航、低电量延长续航** 等纯 APP 偏好 | ❌ 否（平台无任何记录） | 只截 APP 三张（关闭态 home / 点击 / 开启态 home） | 填 **N/A**，绝不嵌平台图 |
- ⚠️ 判定不确定时，先在真机点一下 + `ninebot_ota.py commands <SN> --watch 30` 验证有没有落库，**确认无下发再标 N/A**。精准续航就是这么被误判成"平台下发"浪费了数小时的。

**③ 截图铁律（图必须"真截、不裁、可辨"）**
- **真机现场重截**：P/Q/R 必须是**本回合真机执行时现截**的图，严禁复用历史残留图 / 用户贴的旧图（除非是用户明确给的真实平台截图按需 crop）。图不是现场截的 = 没做测试。
- **绝不裁剪内容**：整图**等比缩放（拉伸）**到能塞进一行；用 `im.resize((w,h))` 按宽 240 等比算高（高≤530），**禁止用裁剪(band/crop)把内容切掉**，也**禁止 `thumbnail((150,230))`**（会把 1080×2400 压成 ~104×230 马赛克，看不清）。
- **视觉差异肉眼可辨**：P/Q/R 三张必须能一眼看出状态变化（如续航 73.1km 有图标 ↔ 99.8km 无图标），并在 L 列文字写明每张对应的步骤/状态。三张图看不出差异 = 没截到关键动作（典型翻车：只截了"开启"方向、漏了"关闭"动作）。
- **三张图与步骤一一对应**：开关类最简写法 = 「关闭→打开」最小用例（确认开启 → 点关闭 → 验证回落 → 点开启 → 验证切换），P=关闭前基线、Q=执行关闭、R=执行打开，缺一张都不算完整。

**④ 开关类用例去冗余（"关闭→打开"最小用例）**
- 若同时有"全流程用例"和"单点反向用例"且二者重叠（如同测"开启"），**合并为一条最小开关用例（关闭→打开）**，删掉重复的单向用例，避免重复执行、结论打架。

**openpyxl 四个实战坑（回填脚本必须避开）**
1. `ws.cell(r, c, None)` 是空操作，清空前必须写 `ws.cell(r, c).value = None`。
2. **正在被腾讯文档/在线预览打开的 xlsx，openpyxl 写入会被预览编辑器覆盖回去** → 往未被占用的副本（另存新文件名）写，或先关预览。
3. 图片被强缩成马赛克的根因是 `thumbnail` 小框 → 用 `resize` 按宽 240 等比。
4. `add_image` 直接传 cell 得到的是 `OneCellAnchor`，**没有 `.ref` 属性**，按 `ref.startswith(...)` 删图会全部漏掉 → 用 `anchor._from.col` + `anchor._from.row`（0-based）判别。

### 8.2 直接发指令（最少步骤）

```bash
PY=C:/Users/venus.li/.workbuddy/binaries/python/envs/default/Scripts/python.exe
SK=C:/Users/venus.li/.qwenpaw/workspaces/default/skills/ninebot-project/scripts/device_control.py

$PY $SK status                              # 设备是否连上 + 当前前台 APP
$PY $SK tap --text "闪灯鸣笛"               # 相对定位点击（自动上溯可点击祖先）
$PY $SK screenshot --out shot.png          # 截图看效果
$PY $SK launch --package com.ninebot.segway  # APP 已运行则不重启，直接调前台
$PY $SK texts                               # 列出当前界面所有文字（定位前先探一下）
$PY $SK swipe --direction up --distance 0.8 --times 3   # 向上滑动3次（页面向下滚）
$PY $SK get_device_info                     # 一键进「设备信息」页并提取型号/车架号/各固件版本号
$PY $SK get_battery_info                    # 一键进「电池信息」页并提取 主电池/电压/温度/应急电池 等数据
$PY $SK go_to_page --page battery           # 导航到指定设备页(见 §8.8 页面树)：home/more_functions/device_info/battery/safety/throttle/lab/fota_page
$PY $SK ble_upgrade_app --wait-task 30      # APP侧蓝牙升级刷写(需 ninebot_ota.py ble-upgrade 先下发+车辆蓝牙已连手机)
$PY $SK setting --name "灯光设置"           # 一键打开「更多功能」里任意设置项(19项均可，见 §8.12)
$PY $SK toggle_setting --name "驻车感应" --expect checked:true   # 行内开关：自动定位并 retry 到期望状态(关闭类确认框自动点确定)
$PY $SK cmd --target "驻车感应" --action toggle --evidence ./ev   # ⭐ v1.9.1 主推：通用执行（dump XML+截图），不写死任何指令，新任务一律用这个
# 批量一步到位（JSON 指令列表，每条=[命令,{选项}]）：
$PY $SK run --json '[["status",{}],["tap",{"text":"闪灯鸣笛"}],["screenshot",{"out":"shot.png"}]]'
```

### 8.2.5 ⭐ 通用指令执行 `cmd`（v1.9.1 主推：dump XML + 截图，一套方法执行所有指令）

**为什么要有它**：之前每条指令都写死成独立命令（`toggle_setting` / `setting` + 页面树 `PAGE_TREE`），一旦 APP 元素变化、或新增指令没录入，执行就失败。本命令改用**通用方法**——`dump UI 层级 XML` 按文字通用定位 + `截图取证`，**所有指令（开关 / 按钮 / 进子页 / 弹窗确认）都走这一条路径**，脚本里**不再存任何"指令清单"**。

**核心原则（v1.9.1 铁律）**：脚本只保留【不怎么变】的稳定基元（dump / 截图标注 / 按文字点按或翻转 / 导航到 hub / 平台核验）；"执行哪条指令、点哪个文字"在**运行时由调用方（Agent 读屏）以参数传入**。这样 APP 元素怎么变、新增多少指令都**无需改脚本**。

```bash
PY=C:/Users/venus.li/.workbuddy/binaries/python/envs/default/Scripts/python.exe
SK=C:/Users/venus.li/.qwenpaw/workspaces/default/skills/ninebot-project/scripts/device_control.py

# 通用开关：自动 dump XML 找「驻车感应」行内开关并翻转，同时存 3 张分步截图到 ./ev
$PY $SK cmd --target "驻车感应" --action toggle --evidence ./ev
# 想开/想关明确指定（不写则自动翻到相反态）
$PY $SK cmd --target "自动驻车" --action on  --evidence ./ev
$PY $SK cmd --target "自动驻车" --action off --evidence ./ev

# 进入子页再操作其中开关（--path 逗号分隔，最后一个是操作目标）
$PY $SK cmd --path "更多功能,音效设置,提示音" --action on --evidence ./ev

# 首页控件（起点 hub 用 --start home）
$PY $SK cmd --target "闪灯鸣笛" --action tap --start home

# 只读当前状态（不点击），同样出取证截图
$PY $SK cmd --target "驻车感应" --action state --evidence ./ev

# 精准续航：回首页整图截图(不裁剪)，翻转开关，再回首页整图截图对比（见 §8.5.4）
$PY $SK precise_range_status --out ./ev/pr_before.png
$PY $SK cmd --target "精准续航" --action toggle --evidence ./ev/pr_toggle
$PY $SK precise_range_status --out ./ev/pr_after.png
```

**工作机制（`do_cmd`，脚本内单一实现）**：
1. **确保 APP 在前台**并进入起点 hub（`--start`：默认 `more_functions`；首页控件用 `home`；`current` 不导航）。
2. **逐级下钻**：`--path` 的中间层级按文字 `tap` 进入子页（通用，无需预录页面结构）。
3. **dump XML 通用定位**：`d.dump_hierarchy()` 解析全部 `text/content-desc`，按「包含」匹配目标文字；找不到就自动滚动重找。再据控件类型自动判定：行内开关（可勾选后代）→ 翻转；可点按钮/整行 → 点击（导航或激活）。
4. **截图取证（3 张）**：操作前 / 点击后 / 结果，自动加**橙色标题条（用例+步骤+时间）+ 红框标控件**，存入 `--evidence` 目录。**图即证据，文字仅辅助**。
5. **失败不重试、先归因**：开关未达期望 → 自动 `_diagnose_toggle` 输出 `diagnosis` + 诊断截图（`dialog_pending` / 确认框文案 / 过渡态 / APP 报错 / 开关禁用 …），按 §8.5.3 处置；确认框按钮按词库或 `--confirm-text` 指定点击。
6. 返回 JSON：`{ok, target, action, before_state, after_state, evidence[], diagnosis?}`，可直接贴回测试用例 Excel 的 P/Q/R 列。

> **Excel 取证截图尺寸铁律（v2.0.0 修正）**：回填到 P/Q/R/S 列时，截图必须**完整落在用例所在行内、不得溢出相邻行**。统一做法：**整图等比缩放（绝不裁剪内容）到 ≤240×530px**——按宽 240 等比算高（高不超过 530；530×0.75≈398pt，行高设 `530×0.75+14≈408pt` 稳稳落在一行）。用 `im.resize((w,h))`，**禁止 `thumbnail((150,230))`** 把整屏大图塞进小框（1080×2400 会被压成 ~104×230，文字挤成马赛克）。需标注位置用 `prepare_evidence.py fit_mark` 在原整图画红框**再整体缩放**。回填脚本已内置此尺寸，新用例一律复用。

> **未执行用例一律不填数据（v1.9.6 更新，v1.9.7 全表清理）**：`Blocked-NoRun` / `Blocked-NonSupport` 等**没有真正执行**的用例，在 Excel 中**J/K/L/M/P/Q/R 全部留空**，不得填写 verdict、Blocked 原因、实测记录，也不得嵌入任何截图。只有**确实执行过**的用例（PASS / FAIL）才填写 J verdict，并在 K/L/M/P/Q/R 回填记录、备注与执行过程截图。判定方法：某行实测结果列已有内容，但**实测记录为空且 Blocked 原因为空**，即视为“未执行却被预填了结果”（常见为模板默认 PASS），**必须清空**。全表清理脚本见工作区 `purge_unexecuted_pass.py`。这样能在 Excel 里一眼区分「有数据=执行过」与「全空白=未执行」，避免把佐证图、说明文字或模板默认 PASS 误当成某用例的执行证据。**教训**：早期 `fill_precise_range.py` 对所有用例统一填了 3 张图，还在 K 列写原因，导致 Blocked 行与 PASS/FAIL 行混淆；后续又发现原始模板大量行被预填 PASS——已全表修正。

> **4G Only 测试集清理铁律（v1.9.5 新增）**：测试集文件名含 `4G_Only` 时，只保留**可通过 4G 云通道执行/验证**的用例。凡前置条件写“4G 连接”但预期结果写“无法同步到车辆仪表 / 提示连接蓝牙 / 无法连接蓝牙 / 不同步”等“4G 不可控”假设的行，**直接删除**。已删除实例：精准续航-01-010、彩蛋功能-01-009。后续新增用例前先判断：该功能在 4G 连接下是否真的无法控制；若现在已能控制，则不应出现在 4G Only 测试集中。

> 与 §9 联动：开关类失败先跑 `ninebot_ota.py commands <SN> --watch 30` 用平台下发页定责（无下发=脚本问题 / 有下发无响应=设备无响应 / 有下发有响应但 APP 不变=APP 问题），再写用例结论。

⚠️ **`setting` / `toggle_setting` 自 v1.9.1 起降为兼容兜底**：它们是按指令写死的旧实现，仅在没有 `cmd` 覆盖的极端场景使用；**新任务一律用 `cmd`**。

### 8.3 关键设计（为何更快/更稳）
- **相对定位**：用 `text` / `content-desc` / `resource-id` / `xpath` 做锚点，对元素对象 `.click()`，坐标由框架动态算，**绝不要写死像素坐标**。
- 文字控件本身常 `clickable=false` → 自动用 `//*[@text="..."]/ancestor-or-self::*[@clickable="true"][1]` 上溯到最近可点击祖先。
- `--up N` 可显式点第 N 层祖先（0=自身）。
- APP 已运行时**不重启**：`launch` 用 `app_start(..., stop=False)` 直接调前台。

### 8.4 ⚠️ 踩坑（已固化，勿重蹈）
- **uiautomator2 v3.7.0 的 `UiObject.parent()` 会抛异常** → 一律改用 xpath 相对轴（`ancestor::*`）做层级定位，禁止调用 `d(text=...).parent()`。
- 不要再用 `adb shell uiautomator dump` + 解析 + `input tap` 那套。
- 若 `tap` 没反应：先 `status` 确认 APP 在前台且屏幕亮，再用 `screenshot` 看按钮是否有高亮反馈，或 `texts` 确认按钮文字没变。
- 设备「已连接」但 `app_start` 失败：确认包名正确、APP 已安装；非 exported 的 Activity 不要用 `am start`（会 SecurityException）。
- **uiautomator2 选择器返回的 `Iter` 对象只能用 `for` 循环遍历**：`[e.info for e in d(className=...)]` 这种 list comprehension 会报 `'Iter' object is not iterable`，必须用 `for e in d(...): ...` 逐条 append。
- **`d.swipe()` 的 `duration` 参数是「秒」不是毫秒**：传 `500` 会卡 500 秒被超时杀掉；CLI 层的 `--duration` 按毫秒语义，脚本内部已 `÷1000` 转换。
- **判定"当前在哪个页面"= activity 名 + uiautomator2 完整 XML dump 双重判别**：先按 `d.app_current()` 的 activity 名粗判（九号各页 activity 不同且稳定：首页=`MainOversea`、更多功能根页=其二级子页=`DynamicListActivity`/`DynamicList2Activity`、设备信息=`DynamicDeviceInfoActivity`、电池/安心守护/固件=`NBReactActivity`）。遇到「一个 activity 承载多个页面」的情况（见下条），再用 `d.dump_hierarchy()`（等价于 `adb shell uiautomator dump`，但由 uiautomator2 直接取）解析出**全部 `text`/`content-desc`**（含标题栏、自定义控件，比只看 TextView 稳），按页面特征文字区分。长列表页（如更多功能）的"设备信息"入口在折叠区、当前屏文字看不到，光靠当前屏文字会误判 → 所以 activity 优先、完整 XML 文字兜底。统一走 `detect_current_page`，**不要自己手写判定**。
- **设备信息页的「固件详情」只是区块标题、不可点击**：`tap --text "固件详情"` 会报 `target element not found (nearest clickable ancestor-or-self)`——它没有任何可点击祖先。各模块固件版本（仪表控制器/中控/彩屏仪表/电池/电机控制器/充电器）**直接显示在设备信息页内、"固件详情"标题下方滚动可见**，提取固件版本时**只需滚动页面收集文字，不要去 tap「固件详情」**。

### 8.5 读开关/勾选状态以元素为准（判定闭环）
- 验证「是否开启」**必须读元素属性，不要看截图**：开关是 `android.widget.CompoundButton`（`resourceId=com.ninebot.segway:id/switch_view`，通用），用 `d(resourceId=SW).info['checked']` 取布尔值；开启后 `checked=True` 并可能多出配置行（如"自动上锁时间"）。
- **⚠️ 点开关会进入"正在设置..."进度态，`switch_view` 被隐藏（`exists=false`）**：读 `checked` 前必须先轮询等它重新出现并稳定，否则会误判成失败。时长因操作而异：**开启(ON)约 5 秒；关闭(OFF)约 26 秒**（实测）。OFF 远长于 APP 自身短超时 → 这就是"APP 显示超时/失败但实际已生效"的根因。
- 「自动锁车设置」是导航行（`tv_title`，不可点），点开子页"离车自动上锁"才是真正开关。
- 元素级判定模板见工作区 `test_autolock_v2.py`（读 checked + 轮询等"正在设置..."结束 + 平台链路核验）。

#### 8.5.1 ⚠️ 蓝牙不是设置类功能的前置条件（勿再写错）
首页横幅「请先连接蓝牙」**只针对感应解锁 / NFC / APP侧BLE刷写**这类必须 BLE 直连的功能。
**更多功能里的绝大部分设置（灯光设置、音效设置、驻车感应、低电量延长续航、电子刹车、安防设置、自动锁车设置…）走 4G 云通道，不需要蓝牙**——已实机验证：首页持续显示「请先连接蓝牙」时，`go_to_page --page more_functions` 仍 `verified:true`，`toggle_setting` 照常翻转成功。
- 不要因为看到该横幅就判 BLOCKED，也不要把它写成设置类的前置条件。
- 真正需要 BLE 的只有：感应解锁、仪表盘显示剩余里程调节（仪表需蓝牙）、基本数据检查（车辆基础数据需蓝牙读取）、用车人管理卡片（需蓝牙/账号）、骑行记录卡片（记录存本地/需蓝牙）、NFC 钥匙、`ble_upgrade_app`（APP 侧固件刷写）。整车_4G_Only 测试集各模块「是否需 BLE」的完整判定表见 §8.5.5。
- 若导航失败，先怀疑 **uiautomator2 服务端残态**（报 `AccessibilityService already registered` / `Remote end closed connection`），而不是蓝牙。恢复方式：
  ```bash
  adb shell am force-stop com.github.uiautomator
  adb shell am force-stop com.github.uiautomator.test
  # 切勿 pm clear com.github.uiautomator（会把服务端彻底清掉，更难恢复）
  ```

#### 8.5.2 开关操作失败的四段归因（必须用平台指令下发页定责）
**开关点了没生效 ≠ 脚本 bug。** 九号这类设置有大概率出现「开启后设备无响应」。判定顺序固定为：

| 现象（APP 侧） | 平台侧（`commands`） | 结论 | 该记的用例结果 |
|---|---|---|---|
| 点击后**页面毫无反应** | **无下发记录** | 脚本没点到 → 定位/坐标问题 | 修脚本，不算缺陷 |
| 点击后 APP 停在**「正在设置…」** | **无下发记录** | APP 收到点击但**指令没发出平台** → APP 侧缺陷 | FAIL（APP 未下发） |
| 点击后 APP 转圈/超时 | **有下发、无响应** | **设备无响应**（设备侧问题，非脚本） | FAIL（设备无响应） |
| 点击后 APP 无变化 | **有下发、有响应** | 指令链路正常 → **APP 显示问题** | FAIL（APP 未刷新） |
| APP 状态正确翻转 | 有下发、有响应 | 正常 | PASS |

> 第 2 行为 2026-08-08 新增实证分支：驻车感应「开启」点击后 APP 停在「正在设置…」，
> 但平台 8 分钟窗口内**零下发**（最后一条 `1786174505` 早于点击时刻 `1786174535`）。
> 说明「APP 有反应」≠「指令已发出」，必须查平台才能区分脚本问题与 APP 问题。

操作方法（对应平台「原始数据 → 指令下发」页，接口 `GET /service/iot-console-api/device/command`）：
```bash
# 在 APP 点开关的同时/紧随其后执行，实时等平台下发与设备回应
python scripts/ninebot_ota.py commands <IMEI或SN> --watch 30
# 事后复盘拉长时间窗
python scripts/ninebot_ota.py commands <IMEI或SN> --minutes 30
```
> **规则**：`toggle_setting` 报 `switch-gone-after-toggle` / 未达期望状态时，**不要直接下"脚本失败"结论**，必须先跑一次 `commands --watch` 按上表定责，再写用例结果与缺陷归属。

**当前测试设备（默认，勿用旧值）**
- IMEI：`868105049574252`
- SN：`48DGZ2602J0022`
- deviceId：`1001232`，productKey：`kBwCVBq4`
- ⚠️ 旧设备 `869004070113552 / 2HDEZ2447J0001` 已作废，不要再用。

**实证记录（2026-08-07）**：连续 6 条下发中 4 条设备已回应（时延 1.0s~3.7s，波动大）、2 条超时无响应；开关指令为 `g:cmd`，`data=00010001` 开 / `00010000` 关。据此确认 `switch-gone-after-toggle` 属**设备侧无响应**（FAIL-设备侧），非脚本 bug；`--settle` 建议给 25~30s。

#### 8.5.3 ⛔ 铁律：开关失败**不许重试**，必须先归因
> 反复点同一个开关是**有害**的：会叠加重复指令、把弹窗越堆越多、污染平台下发记录，
> 而且掩盖真实原因。`toggle_setting` 自 **v1.8.0** 起默认 `--max 1`（只点一次）。

失败时命令会自动输出 `diagnosis` 字段 + 诊断截图（`diag_<名称>_<ts>.png`），**先读它再决定下一步**：

| `reason` | 含义 | 正确处置（禁止盲目重试） |
|---|---|---|
| `dialog_pending` | 弹了确认框但没点中确认按钮 | 看 `confirm_candidates`，用 `--confirm-text "<按钮文字>"` 重跑一次 |
| `dialog_unknown_buttons` | 有弹窗但按钮文案不在词库 | 从 `all_clickable_labels` 挑出确认按钮，用 `--confirm-text` 指定，并把新文案补进词库 |
| `still_pending` | 页面停在「正在设置…」 | **禁止再点**。查平台下发：无下发=APP未发出(FAIL-APP侧)；有下发无回应=FAIL(设备侧) |
| `app_error_hint` | APP 已明确报错/提前置条件 | 先满足前置条件（开机/在线），重试无意义 |
| `switch_disabled` | 开关 `enabled=false` | 前置条件不满足，重试无意义 |
| `switch_missing` | 开关从页面消失 | 检查 activity 是否被推到子页，页面稳定后再单次重试 |
| `confirmed_but_unchanged` | 确认框点了但状态没变 | 按 §8.5.2 查平台定责 |
| `state_unchanged_no_dialog` | 无弹窗无报错但状态没变 | 按 §8.5.2 查平台定责 |

**确认框按钮文案不统一（v1.8.0 关键修复）**
之前 `toggle_setting` 只认「确定」+「取消」组合，而九号 APP 的确认框按钮实际是
**「关闭」/「开启」** 这类语义化文案 → 永远点不中确认 → 弹窗挂着 → 脚本无脑重试到失败。
现已内置词库并按【可点击节点】匹配（只匹配页面文字会把普通文案误判成按钮）：

```
确认类：确定 确认 继续 同意 我知道了 知道了 好的 是 开启 关闭 OK Confirm Yes
取消类：取消 再想想 暂不 不了 否 Cancel No
```

实证（2026-08-08，设备 48DGZ2602J0022）：
- `自动驻车 → OFF`：确认框按钮为**「关闭」**，命中词库，**1 次成功**（旧版重试 3 次全败）
- `自动驻车 → ON`：无确认框，**1 次成功**
- `驻车感应 → ON`：`reason=still_pending`，平台零下发 → 判 **FAIL（APP 未下发）**

```bash
# 标准用法：单次执行，失败自动归因
$PY $SK toggle_setting --name "自动驻车" --expect checked:false --settle 25
# 诊断报 dialog_pending 后，指定确认按钮再跑一次
$PY $SK toggle_setting --name "自动驻车" --expect checked:false --confirm-text "关闭"
```

#### 8.5.4 精准续航状态判定：两层判据（v1.9.2 修订）

> ⚠️ **重大前提（2026-08-10 纠正）**：精准续航是 **APP 本地配置**，平台**不下发任何指令**（区别于闪灯鸣笛等云端受控指令）。因此它的用例**不需要截平台下发页、S 列填 N/A**；判定只看 APP 侧（首页图标 / 开关 checked）。历史上曾误以为它走平台下发、死等一笔不存在的 g:cmd，白白浪费数小时——务必记住（详见 §8.0.2 ②）。

精准续航是否开启有**两层判据**，按测试用例要求选用：

| 判据 | 适用场景 | 方法 |
|---|---|---|
| **① 首页图标**（主判据，测试用例明确要求看主页面时必用） | 用例步骤含「查看主页面 / 首页 / 仪表」 | 回首页看「续航 XXX km」右侧是否有精准续航小图标 |
| **② 开关 `checked`**（一般情况首选，只看开关即可） | 用例只要求验证开关翻转/状态 | 读「更多功能 → 精准续航」行内 `CompoundButton.checked` |

**① 首页图标判据**（测试用例要求看主页面时用）：
- **已开启**：首页左上角显示「续航 74.0 km」，且数字右侧出现精准续航图标（小圆圈/叶片状标记）。
- **未开启**：首页左上角显示「续航 101.1 km」，数字右侧**没有**该图标。
- ⚠️ 开启/关闭后 APP 会重新计算续航数值（开启后通常变短、关闭后通常变长），**不能仅凭数值大小判定**，必须看图标。
  - 操作命令（脚本只做不变的三件事：回首页、整图截图（不裁剪）、读图标；最终判定交给人眼）：
  ```bash
  $PY $SK precise_range_status --out ./ev/pr_home.png
  ```
  返回：`{"ok": true, "full_shot": "...", "hint": "有图标=开启，无图标=未开启"}`。

**② 开关 `checked` 判据**（一般情况首选）：
- 直接进入「更多功能 → 精准续航」行，读行内 `CompoundButton.checked`（`resourceId=com.ninebot.segway:id/switch_view`）：`true`=开启、`false`=关闭。
- 用通用 `cmd` 读状态（不点击，只取证）：
  ```bash
  $PY $SK cmd --target "精准续航" --action state --evidence ./ev/pr_state
  ```
  返回里含 `before_state`/`after_state`，即开关 `checked` 布尔值。

> **选择原则**：用例步骤明确写「查看主页面 / 首页」→ 用判据①（图标截图）作为结论证据；用例只要求「开启/关闭某功能」→ 用判据②（开关 checked）即可，更快更稳，无需回首页截图。两层结论应一致；若不一致，以判据①为准（首页是用户最终可见的真实状态），并按 §8.5.2 查平台定责。

执行流程示例：

```bash
# 用例要看主页面：操作前后都用首页图标判据（整图不裁剪）
$PY $SK precise_range_status --out ./ev/pr_before.png
$PY $SK cmd --target "精准续航" --action toggle --evidence ./ev/pr_toggle
$PY $SK precise_range_status --out ./ev/pr_after.png

# 用例只验证开关：直接读 checked
$PY $SK cmd --target "精准续航" --action state --evidence ./ev/pr_state
```

若出现「APP 内开关已翻但首页图标未变」：先等待 5~10 秒让 APP 刷新；仍不变则**不要去查平台指令页**（精准续航是 APP 本地配置，平台无下发记录，见 §8.0.2），直接以 APP 侧 `checked` / 首页图标为判据，并在 M 列备注「APP 本地配置，平台无下发日志」。若某功能确属云端受控指令、有下发却 APP 未刷新，才按 §8.5.2 查平台定责。

### 8.5.5 ⭐ 整车_4G_Only 测试集：车辆详情 sheet 各模块执行判定（2026-08-10 固化，纠正误判）

测试集 `IK-QP-012-07_ODM_QDM522_TestCase_整车_V4_4G_Only` 的「车辆详情」sheet 共 198 条用例。

> **核心认知（纠正 2026-08-09 误判）**：这是 **4G Only** 测试集，名字就说明——**绝大多数操作走 4G 云通道、在 APP 侧就能执行**，不要误判成"要物理按键 / 要蓝牙"而整批留空。开关机、闪灯鸣笛、车辆4G连接状态、车辆图片、更多功能卡片都可直接在 APP 执行 + 截图取证。只有明确需要「蓝牙直连 / 物理按键动作 / 实际骑行 GPS / 接充电器 / 整车无此硬件」的才留空或标 N/A。

**各模块判定表（执行前先看这张表）：**

| 模块 | 条数 | 判定 | 导航 / 执行方式 |
|---|---|---|---|
| 开关机检查 | 22 | ✅ 4G 可执行 | **首页**（电源滑块/滑动开机，回顶可见）；点 SOC 进电源页查看电量。`device_control.py power_on`/`power_off`（§8.11）。验证 APP 状态切换 + 必要时 `commands --watch` 链路核验 |
| 闪灯鸣笛检查 | 3 | ✅ 4G 可执行 | **在主页面**（控件名"闪灯鸣笛"）。`cmd --target "闪灯鸣笛" --action tap --start home` |
| 车辆4G连接状态 | 3 | ✅ 4G 可执行 | 读首页 / 设置页 4G 状态文字 |
| 车辆图片 | 7 | ✅ 4G 可执行 | 设备信息页（`go_to_page device_info`）读 车型/车架号/总里程；车辆图片本身在主页查看 |
| 更多功能卡片 | 2 | ✅ 4G 可执行 | 首页→更多功能（`go_to_page more_functions`） |
| 座筒开关检查 | 10 | ⛔ 标记 N/A | **该整车无座桶**，此功能不适用。**J 列填 `N/A`**、备注"该整车无座桶，此功能不适用"，整行其余留空，**不标 PASS/FAIL、不标 Blocked** |
| 基本数据检查 | 51 | ⏭️ BLE 跳过 | 需蓝牙读车辆基础数据 → 留空 |
| 感应解锁 | 19+1 | ⏭️ BLE 跳过 | 蓝牙近场感应 → 留空 |
| 用车人管理卡片 | 23 | ⏭️ BLE 跳过 | 需蓝牙 / 账号 → 留空 |
| 仪表盘显示剩余里程调节 | 7 | ⏭️ BLE 跳过 | 仪表需蓝牙 → 留空 |
| 骑行记录卡片 | 5 | ⏭️ BLE 跳过 | 记录需 BLE / 本地 → 留空 |
| 充电 | 27 | ⏭️ 物理跳过 | 需物理接充电器 → 留空 |
| 车辆定位卡片 | 12 | ⏭️ GPS 跳过 | 需实际 GPS 骑行 → 留空 |
| 车辆定位 | 3 | ⏭️ GPS 跳过 | 同上 → 留空 |
| 功能卡片 | 2 | 含 感应解锁(BLE)→留空 | 同感应解锁 |

**⭐ 可观测性边界（云指令类用例的判定依据，2026-08-10 用户明确）**
走 4G 云通道的指令类功能（开关机、闪灯鸣笛等），完整链路为：

```
APP 点击 → 平台下发指令 → 平台接收设备返回 → 整车执行物理动作
```

- **APP 侧可见**：点击后的下发提示 / 状态变化（toast、按钮态、状态文字）。`device_control.py` 的 `tap`/`cmd` + `screenshot` 取证。
- **平台侧可见**：`commands --watch`（§9）能看到该指令的下发记录与设备 `resp_code`/`status` 回应。
- **整车物理动作不可见**：闪灯、鸣笛、实际开关机等物理效果在测试环境**无法直接观察**。**绝不能**因为"没看到整车动作"就判 FAIL 或留空。
- **判定 PASS 的依据**：APP 侧出现正常下发反馈 **且** 平台侧有该指令的下发与成功回应（`resp_code=01`/`status=3`）。物理动作不可见属正常，不作为判据，也不要脑补"应该有倒计时/进度条"之类不存在的 UI。
- **范例（闪灯鸣笛）**：APP 点击「闪灯鸣笛」→ 平台下发指令 → 设备返回成功即判 PASS；整车是否真响铃闪灯不在可观测范围内，截图证明 APP 已下发 + 平台有成功回应即可。

**判定优先级（执行任意用例前按此判断）：**
1. 看用例「前置/步骤」是否含"APP 点击 / 4G 连接 / 查看主页" → 基本都 **✅ 可执行**，直接导航 + 操作 + 截图。
2. 只有明确需「蓝牙直连（仪表/基本数据/用车人管理/感应解锁）」「物理接充电器（充电）」「实际骑行 GPS（车辆定位）」或「整车无此硬件（座筒→N/A）」才留空 / 标 N/A。
3. 拿不准就**直接问用户**，不要默认"不能执行"。

### 8.5.6 ⭐ APP 页面结构与功能位置标准（2026-08-10 用户纠正：以页面为主导）

找元素顺序：**先定页面 → 再看该页面内 顶层/中层/底层 → 按滑动策略定位 → 按操作描述执行**。位置与数据以九号 APP **实机逐页遍历（2026-08-10，脚本 traverse_pages.py / scan_more.py 抓屏+dump）**为准，**不能靠记忆或口头纠正补全**——新增/变化的功能必须连设备重新遍历。

**滑动策略铁律**：顶层=滑动到顶部即可见；底层=滑动到页面底部；中层=先滑动到顶部再逐渐往下滑寻找。**⚠️ 不能从底部往上滑**——已在底部时往上滑永远定位不到目标（2026-08-09 实测教训）。

**⭐ 兜底搜索（不同机型/APP 版本功能层级会偏移，2026-08-10 用户纠正）**：某功能按本表标注的「标准层」找不到时，**不要直接断定没有 / 留空跳过**，而应先把整页从顶到底完整滑一遍逐屏核对——尤其是**中间层**（很多功能在部分机型上会从顶层/底层偏移进中层）。只有「回顶 → 逐屏下滑 → 滑到底」全流程都无该文字，才能确认该功能不在本页 / 需对应环境（BLE/物理/GPS）。

**① 页面清单与跳转**
| 页面 | 入口 / 进入方式 | 返回方式 |
|---|---|---|
| 首页 home（MainOversea） | 启动 APP | — |
| 更多功能 more_functions | 首页点「更多功能」 | back 回首页 |
| 设备信息 device_info | 首页 / 更多功能 点「设备信息」 | back |
| 电源页 | 首页点 SOC（电量 %） | back |

**② 各页面内分层（顶层 / 中层 / 底层）+ 操作描述**

**▸ 首页 home**（实机值：电量 84%/84.0、续航 99.8 km、总里程 28.3 km、最近骑行 0.2 km、定位「三山科创中心B区」、拥有爱车第110天、车型 赛格威越野电摩Xaber 300美洲版）
| 层级 | 功能 / 数据 | 操作描述 | 说明（实机值） |
|---|---|---|---|
| 顶层 | 电量 / SOC（顶部大数字） | 查看；**点击该数字区域**进入电源页 | 84% / 84.0 |
| 顶层 | 续航 | 直接查看 | 99.8 km |
| 顶层 | 开关机（电源滑块 / 滑动开机） | 在电源滑块处**滑动**以开机；开机后电源页点「关机」 | ✅ 4G；当前为「滑动开机」关机态 |
| 顶层 | 闪灯鸣笛 | 点击→下发 4G 指令 | ✅ 4G；平台返回成功即 PASS（整车响铃闪灯不可见、无倒计时） |
| 顶层 | 定位卡片（大概位置） | 直接查看 | 三山科创中心B区（仅大概位置，非精确 GPS） |
| 顶层 | 总里程 | 直接查看 | 28.3 km |
| 顶层 | 最近骑行 | 直接查看 | 0.2 km |
| 顶层 | 车型 | 直接查看 | 赛格威越野电摩Xaber 300美洲版 |
| 顶层 | 仪表盘（剩余里程等） | （需蓝牙，暂不操作） | ⏭️ BLE 跳过 |
| 顶层 | 感应解锁 | （需蓝牙，暂不操作） | ⏭️ BLE 跳过 |
| 顶层 | 未绑定电池提示 | 直接查看 | 「发现未绑定电池 / 绑定后可提供更好的电池服务 / 请先连接蓝牙」（BLE 相关） |
| 顶层 | 新手任务 / 了解车辆 / 新手教学 | 点击进入 | 引导类 |
| 顶层 | 服务与帮助 | 点击进入 | 「点击查看设备服务与帮助功能」 |
| 顶层 | 拥有爱车第 N 天 | 直接查看 | 实机：第110天 |
| 顶层 | 更多功能（入口） | 点击「更多功能」 | 跳转 |

**▸ 更多功能 more_functions**（实机扫描 2026-08-10，**共 25 项**，按首次出现屏次分层；部分项带 APP 内说明文字）
| 层级 | 功能 / 数据 | 操作描述 | APP 内说明（实机抓到） |
|---|---|---|---|
| 顶层（滑到顶部） | 安防设置 | 点击进入 | — |
| 顶层 | 灯光设置 | 点击进入 | — |
| 顶层 | 音效设置 | 点击进入 | — |
| 顶层 | NFC 和密码设置 | 点击进入 | — |
| 顶层 | 快捷功能定义 | 点击进入 | — |
| 顶层 | 驻车感应 | 开关切换 / 点击进入 | 开启后，车辆可感应监测边撑是否收起。关闭后仍可正常骑行。 |
| 顶层 | 自动锁车设置 | 开关 / 点击进入 | — |
| 顶层 | 低电量延长续航 | 开关切换 | 开启后，当电量低于20%时会自动调整车速上限以提升续航里程。 |
| 顶层 | 电子刹车 | 开关切换 | 开启后，机械刹车时会切断动力并伴随电子刹车。关闭后只依赖机械刹车。 |
| 中层（先回顶再下滑） | 自动驻车 | 开关切换 | 开启时，停车后捏住刹车3秒即可自动驻车。 |
| 中层 | 速度安全锁 | 开关 / 设置 | 当前「关」 |
| 中层 | 精准续航 | 开关 / 了解 | 根据您的骑行习惯计算剩余里程，里程预估更准确（附「了解精准续航」） |
| 中层 | 牵引力控制系统（TCS） | 开关切换 | 关闭后，湿滑路面下大动力输出可能导致打滑等危险。 |
| 中层 | 氮气模式 | 开关切换 | 开启后，在高挡位下快速拧动油门会触发氮气模式。 |
| 中层 | 彩蛋功能 | 开关切换 | 开启后，某些特殊日期可能会有开关机彩蛋音效。*彩屏仪表车型可能会有惊喜彩蛋皮肤。 |
| 中层 | 能量回收强度 | 设置 | 当前「关闭」 |
| 底层（滑到页面底部） | 骑行模式设置 | 点击进入 | 可根据个人习惯自定义档位模式。 |
| 底层 | 公英制切换 | 切换 | 当前「公制」 |
| 底层 | 转把设置 | 点击进入 | 支持油门与转把相关设置 |
| 底层 | 倒车断电 | 开关切换 | 车辆侧翻时自动切断动力；进行飞跳等专业动作时请关闭此功能 |
| 底层 | 安心守护 | 点击进入 | 设置安全区域，车辆驶出后收到提醒 |
| 底层 | 实验室 | 点击进入 | 实验功能 |
| 底层 | 电池信息与设置 | 点击进入 | 跳转电池页 |
| 底层 | 设备信息 | 点击进入 | 跳转 device_info 页 |
| 底层 | 解绑车辆 | 点击进入 | ⚠️ 危险操作，一般测试不执行 |

**▸ 设备信息 device_info**（实机扫描 2026-08-10）
| 层级 | 功能 / 数据 | 操作描述 | 说明 |
|---|---|---|---|
| 顶层 | 车辆型号 / 激活日期 | 直接查看 | 如 赛格威越野电摩Xaber 300美洲版 / 2026.01.21 激活 |
| 顶层 | 车架号 | 直接查看 | LTUY26WL7T1000114 |
| 顶层 | 设备序列号 | 直接查看 | 48DGZ2602J0022 |
| 顶层 | 车辆总里程 | 直接查看 | 28.3KM |
| 顶层 | 固件详情（标题） | 直接查看 | 各模块版本汇总入口 |
| 中层（回顶后下滑） | 版本号（仪表控制器 / 中控 / 彩屏仪表 / 电池 / 电机控制器 / 充电器） | 直接查看 | 仪表控制器 v1.1.5、中控 v2.3.14、彩屏仪表 v3.1.7、电池 v2.0.0.8、〈电机控制器 版本未捕获，待复核〉、充电器 v5.0.13 |
| 中层 | 固件更新日志 | 点击查看 | — |
| 中层 | 固件智能升级 | 开关切换 | 开启后，车辆会在您不使用的时段静默更新到最新稳定版固件（电机控制器等固件目前仅支持开机升级，因此仍需点击「检查固件更新」手动完成升级）。 |
| 中层 | 检查固件更新 | 点击执行 | 手动检查升级 |

**▸ 电源页 / 电池页（点首页 SOC 数字进入，activity=NBReactActivity）**（实机扫描 2026-08-10，含真实 SOC 数据）
| 层级 | 功能 / 数据 | 操作描述 | 说明（实机值） |
|---|---|---|---|
| 顶层 | 主电池电量 | 直接查看 | 84% |
| 顶层 | 剩余电量 / 电压 / 温度 | 直接查看 | 剩余电量 81.0 V、电压 33℃（⚠️ 单位实录如此，温度/电压字段同屏） |
| 顶层 | 应急通信电池 | 直接查看 | 100% |
| 顶层 | 充电上限调节 | 设置充电上限百分比 | 降低电池充电上限有助于提高电池的使用寿命。 |
| 顶层 | 电池管理 | 点击进入 | 可查看电池序列号，以及对电池进行绑定或解绑。 |
| 顶层 | 公共充电桩适配 | 开关 / 设置 | 配合官方高功率充电器使用，当公共充电桩因限制充电功率而无法充电时，可以尝试调整充电功率。 |
| 中层（回顶后下滑） | 电池详情 | 点击进入 | — |
| 中层 | 低电量智能提醒 | 开关 | 车辆电量过低时，智能提醒充电。 |
| 中层 | 电池保养指南 | 点击进入 | — |

> 蓝牙类（感应解锁 / 仪表盘）位置在**首页**，不要因跳过就不标位置；其余 BLE / 物理 / GPS 类（基本数据、用车人管理、充电、车辆定位、骑行记录）需相应环境，留空或标 N/A（座桶→N/A）。各页面具体功能是否纳入某条用例、是否 BLE/物理，按具体用例步骤判定；**本表只负责「在哪个页面、页面内第几层、怎么滑、怎么操作、真实显示什么数据」**。更多功能页功能以实机扫描为准，新增功能直接补进本表对应层级。

### 8.6 retry 指令：应对 APP 短超时（自动重试直到响应，最多 5 次）
针对「APP 设置的超时时间太短 → 显示超时/失败，但实际已生效」这类问题：用 `retry` 指令反复下发同一操作，直到 APP 在超时(`settle`)内达到期望状态，最多 `max` 次（默认 5），最后只统计结果（`summary` / `final_state`）。

```bash
PY=C:/Users/venus.li/.workbuddy/binaries/python/envs/default/Scripts/python.exe
SK=C:/Users/venus.li/.qwenpaw/workspaces/default/skills/ninebot-project/scripts/device_control.py

# 把『离车自动上锁』开关切到关闭态（关闭操作约26s，故 settle 给 30）
$PY $SK retry --id "com.ninebot.segway:id/switch_view" --expect "checked:false" --max 5 --settle 30
# 切到开启态（开启约5s）
$PY $SK retry --id "com.ninebot.segway:id/switch_view" --expect "checked:true"  --max 5 --settle 12
```

参数：
- `--text/--desc/--id/--xpath`：点按目标（相对定位，同 tap）
- `--expect`（必填）：`checked:true` | `checked:false` | `exists` | `gone` | `text:<值>`
- `--check-id/--check-text/--check-desc/--check-xpath`：校验元素（默认=被点元素本身；点开关即校验开关）
- `--max`：最多重试次数（默认 **5**）
- `--settle`：每次操作后**轮询期望状态**的秒数（默认 12）

返回 JSON：`{ok, expect, attempts, max_retries, final_state, summary, history[]}`。看 `summary` 与 `final_state` 即可。

⚠️ **`settle` 必须大于真实操作耗时**，否则会在长操作途中误重Tap、指令互相打架永远卡在"正在设置..."。机制：发出一次点击后，在 `settle` 时长内**持续轮询期望状态**（不是等完再点），命中即成功；只有整段 `settle` 都没命中才进入下一次重试。

组合执行（导航+重试一步到位，**不用写脚本**）：
```bash
$PY $SK run --json '[["tap",{"text":"更多功能"}],["wait",{"text":"自动锁车设置"}],["tap",{"text":"自动锁车设置"}],["wait",{"id":"com.ninebot.segway:id/switch_view"}],["retry",{"id":"com.ninebot.segway:id/switch_view","expect":"checked:false","max":5,"settle":30}]]'
```
`wait`（等某元素出现，或 `--gone` 等消失）用于组合指令里的页面跳转同步。

### 8.7 设计原则：脚本通用、只发指令；导航与操作严格分离
- `device_control.py` 是**通用指令集**：底层稳定基元（status / launch / tap / tap_xy / swipe / screenshot / dump / texts / wait / retry / go_to_page / get_device_info / get_battery_info / ble_upgrade_app / power_on / power_off）+ 通用执行器 `cmd` + `run` 组合。**所有业务指令统一走 `cmd`**（dump XML 通用定位 + 截图取证，见 §8.2.5），不要在脚本里为每个按钮新写 Python、也不要依赖写死的指令清单。
- 旧写法 `setting` / `toggle_setting` 是按指令写死的兼容兜底，仅在没有 `cmd` 覆盖的极端场景使用；**新任务一律用 `cmd`**，避免"指令没录入就执行不了"的问题。
- **导航与操作分离（v1.6.0 核心）**：
  - **去哪个页面**统一由「页面导航引擎」负责——`go_to_page --page <id>` 或业务命令内部调用 `navigate_to(d, target)`。它先看当前在哪（`detect_current_page`，按 activity 名优先判定，文字兜底），再在 `PAGE_TREE` 上 BFS 求最短路径并逐边执行（tap / scroll_tap / back / launch），与目标页无关、与具体操作无关。
  - **到了页面干什么**由各业务的 `extract_*` 负责（如 `extract_device_info`），假设"已在目标页"，只做提取/点击，不负责怎么过去。
  - 这条边界是所有九号 APP 自动化命令的硬性约定：**任何"查/点"类功能，都先 `navigate_to` 到位，再在页面上操作**。新增目标页只需在 `PAGE_TREE` 加边，业务代码零改动。
- 单步不够就 `run --json` 把多步串起来；需要"等 APP 响应"就包一层 `retry`。
- 判定一律以元素属性（`checked` 等）为准，截图仅供调试。

### 8.8 APP 页面导航树（已实探 v1.7.4，仅设备相关页）

> ⚠️ **2026-11-20 现网口径（v6.10.12，机型 26D17 九号电摩）**：
> - 包名 = **`cn.ninebot.ninebot`**；老的 `com.ninebot.segway` 已不存在（`device_control.py` 已改成多包名兼容，
>   可用环境变量 `NINEBOT_PKG` 覆盖，详见 `NINEBOT_PKGS`）。
> - 首页 activity = **`.mainshell.MainActivity`**（不再是 `MainOversea`）；`detect_current_page` 已兼容。
> - 首页电源词：**开机态显示「车辆关机」（点它关机）**，关机态显示「滑动开机」——判开关机看这两个词翻转。
> - 实测：`get_device_info` 可正常取到 型号/激活日期/车架号/序列号/总里程/仪表 v8.0.2 / 中控 v7.6.5 / 电机 v10.15.14 / 铅酸计量板 v4.2.0。

本 skill 只纳入「设备相关」页面（控车 / 查看数据）。**已显式排除**「发现 / 服务器 / 我的」等无关页。各页均经真机遍历确认，`go_to_page --page <id>` 或业务命令内部 `navigate_to` 即可到达。

**页面树（PAGE_TREE）与真实 activity 对照：**

| 页面 id | 入口 / 路径 | 真实 activity | 关键内容 |
|---|---|---|---|
| `outside` | 桌面/其他APP | （非九号包） | — |
| `home` | 启动APP | `MainOversea` | 控车：闪灯鸣笛/感应解锁/安防设置/仪表盘；数据：电量/续航/最近骑行/总里程 |
| `more_functions` | home→「更多功能」 | `DynamicListActivity` | 设备设置列表（2026-08-07 实机全量 **19 项**）：安防设置/灯光设置/音效设置/NFC和密码设置/快捷功能定义/驻车感应/自动锁车设置/低电量延长续航/电子刹车/能量回收强度/骑行模式设置/公英制切换/转把设置/安心守护/实验室/电池信息与设置/设备信息/解绑车辆（含二级子页，见 §8.12） |
| `device_info` | more_functions→「设备信息」(底部) | `DynamicDeviceInfoActivity` | 型号/车架号/总里程 + 各固件版本 + 「检查固件更新」入口 |
| `battery` | more_functions→「电池信息与设置」 | `NBReactActivity` | 主电池/应急电池电量、电压、温度、充电上限（数据提取见 `get_battery_info`） |
| `safety` | more_functions→「安心守护」 | `NBReactActivity` | 电子围栏（添加电子围栏） |
| `throttle` | more_functions→「转把设置」 | `DynamicList2Activity` | 转把校准 |
| `lab` | more_functions→「实验室」 | `DynamicList2Activity` | 智能后仰抑制等实验功能 |
| `fota_page` | device_info→「检查固件更新」(底部) | `NBReactActivity` | 固件升级：检测更新/下一步/确认升级/开始升级（蓝牙升级刷写页） |

⚠️ **activity 同名必须按文字区分**：`NBReactActivity` 同时承载 `battery`/`safety`/`fota_page`，`DynamicList2Activity` 同时承载 `throttle`/`lab` 根页 + 多个「更多功能」二级子页（灯光设置/音效设置/NFC和密码设置/快捷功能定义/安防设置/骑行模式设置 等也都是 `DynamicList2Activity`）。`detect_current_page` 已用 `d.dump_hierarchy()` 取完整 XML 文字做二次判定：`_detect_nbreact` / `_detect_list2` 命中根页特征词才返回对应根页 id，**任何不匹配的子页统一返回 `more_functions_sub`**（见 §8.8 下方），**不要只看 activity**。

⚠️ **`more_functions` 根页与全部二级子页共用 `DynamicListActivity`/`DynamicList2Activity`**：但 `detect_current_page` 现在能区分——根页含「更多功能」标题或命中的已知设置项 ≥5 个 → `more_functions`；否则 → `more_functions_sub`。`navigate_to` 在起始页为 `more_functions_sub`（或任何非页面树节点）时会**自动先按返回退回根页再导航**，所以 `setting`/`toggle_setting` 即使从某子设置页发起也能正确工作，**无需手动回退**。（旧版曾踩坑：子页被误判为根页导致不回退、点到错误控件，已修复。）

**更多功能里的「对话框/原地开关」（非独立页）：**
- `能量回收强度`：底部弹窗，选项「标准/弱/关闭」
- `骑行模式设置`：进入二级设置（自定义档位）
- `驻车感应` / `低电量延长续航` / `电子刹车` / `倒车断电`：行内开关（用 `toggle_setting --name` 直达，关闭类弹确认框自动点确定）
- `公英制切换`：公制/英制切换
- 其余（`安防设置`/`灯光设置`/`音效设置`/`NFC和密码设置`/`快捷功能定义`/`安心守护`/`实验室`/`电池信息与设置`/`设备信息`）：打开即进入二级页
- 完整 19 项清单与直达方式见 **§8.12**。

**新增命令：**
```bash
$PY $SK get_battery_info        # 导航到电池信息页并提取 主电池/电压/温度/应急电池 等数据
$PY $SK ble_upgrade_app --wait-task 30   # APP侧蓝牙升级刷写（需平台先 ble-upgrade 下发 + 车辆蓝牙已连手机）
$PY $SK go_to_page --page battery|safety|throttle|lab|fota_page|device_info|more_functions|home
$PY $SK power_on                          # 滑动开机：adb input swipe 把首页「滑动开机」滑块滑过去→「开机中」(真正通电需按整车电源按钮)
$PY $SK power_off                         # 点击关机：点击首页「点击关机」红色按钮→「滑动开机」关机态
```

### 8.9 swipe 滑动屏幕（v1.5.0 新增）
用于长页面滚动（如「更多功能」页到底部找「设备信息」）。**优先用本命令**（坐标由框架按屏幕比例动态算，且已修正 `duration` 单位坑：uiautomator2 的 `swipe` 的 `duration` 是**秒**，早期一度误传毫秒导致卡死）；只有 helper 滚动不够用时，才回退到 `adb shell input swipe`（属 §8.13 兜底原则）。

```bash
PY=C:/Users/venus.li/.workbuddy/binaries/python/envs/default/Scripts/python.exe
SK=C:/Users/venus.li/.qwenpaw/workspaces/default/skills/ninebot-project/scripts/device_control.py

$PY $SK swipe --direction up   --distance 0.8 --times 3   # 上滑3次（页面向下滚）
$PY $SK swipe --direction down --distance 0.8 --times 2   # 下滑2次（页面向上滚）
$PY $SK swipe --direction left --times 1                  # 左滑（页面右滚）
```
参数：
- `--direction`：`up`(上滑/页下滚) / `down`(下滑/页上滚) / `left` / `right`，默认 `up`
- `--distance`：滑动距离占屏比例 0~1，默认 0.8
- `--times`：滑动次数，默认 1
- `--duration`：滑动时长（毫秒，CLI 语义；脚本内部已 ÷1000 转秒），默认 500
- 与 `run` 组合：`run --json '[["swipe",{"direction":"up","times":3}],["texts",{}]]'`

### 8.9 get_device_info 一键查设备版本信息（v1.6.2 含 APP↔平台双向映射）
**九号 APP 专用**：内部 = `navigate_to("device_info")` 走到页面 + `extract_device_info()` 在页面上提取，返回结构化 JSON，**无需人工逐步点击、无需关心当前在哪**。

```bash
$PY $SK get_device_info
```
- 自适应所有入口（已在设备信息页 / 在更多功能页 / 在首页 / APP 未前台会自动拉起），全靠页面导航引擎统一处理。
- 到达后**滚回顶部再向下完整收集**所有文字（合并去重），避免滚动位置导致字段漏抓；固件版本仅当下一字段形如 `vX.Y.Z` 才赋值（电机控制器本行后无独立版本号，标记为 `null`）。
- ⚠️ **「固件详情」是区块标题、不可点击**（无 clickable 祖先，`tap` 会失败）：各模块固件版本直接显示在设备信息页内、"固件详情"下方，提取时**只滚动页面收集文字，绝不要 tap「固件详情」**。

#### APP ↔ 平台（iot-test.ninebot.com）模块名对照表（v1.6.2 新增）
排查固件问题时不必猜测，直接用此表对照（截图验证，2026-08-05）：

| APP 设备信息页模块名 | 平台零部件代码 | 用途 |
|---|---|---|
| 仪表控制器 | `DIS` | 主仪表 |
| 中控 | `ECU` | **T-BOX**（车载通信/中控一体模块） |
| 彩屏仪表 | `TFT` | TFT 彩屏显示器 |
| 电池 | `BMS` | 电池管理系统 |
| 电机控制器 | `MCU` | 电机控制器（APP 不显示独立版本号） |
| 充电器 | `CHG` | 充电器 |

→ T-BOX = `中控` = `ECU`；APP 设备信息页**没有独立的"T-BOX"条目**，但 T-BOX 就是中控模块。

#### APP 版本号 ↔ 平台 hex 编码 转换（v1.6.2 新增）
平台版本号是 4 位小写 hex 编码（截图"零部件名称"右侧"固件版本"列），与 APP 的 `vX.Y[.Z][.W]` 互转：

| APP 版本 | 平台 hex | 对应模块 |
|---|---|---|
| `v3.1.7` | `0317` | TFT |
| `v2.3.14` | `023e` | ECU |
| `v2.0.0.8` | `2008` | BMS |
| `v5.0.13` | `050d` | CHG |
| `v1.1.5` | `0115` | DIS |

转换规则（脚本内 `_format_platform_version()` 实现）：
- APP 3 段 `vX.Y.Z`     → 平台 `"0" + X + Y + Z`（hex；10-15 → a-f）
- APP 4 段 `vX.Y.Z.W`   → 平台 `X + Y + Z + W`（hex）
- 单段必须 ≤ 15（hex 一位），否则原样返回（防御性）

#### 返回示例（含 APP 视角 + 平台视角双版本）
```json
{
  "ok": true,
  "device_info": {
    "model": "赛格威越野电摩Xaber 300美洲版",
    "activate_time": "2026.01.21",
    "vin": "LTUY26WL7T1000114",
    "sn": "48DGZ2602J0022",
    "total_mileage": "28.3KM",
    "firmware_versions": {                       // APP 视角（内部英文 key）
      "instrument_controller": "v1.1.5",
      "central_control":       "v2.3.14",
      "display":               "v3.1.7",
      "battery":               "v2.0.0.8",
      "motor_controller":      "未单独显示",
      "charger":               "v5.0.13"
    },
    "platform_versions": {                       // 平台视角（v1.6.2 新增，按平台"零部件"列顺序）
      "DIS": { "app_label": "仪表控制器", "app_version": "v1.1.5",   "platform_tag": "0115" },
      "ECU": { "app_label": "中控",       "app_version": "v2.3.14",  "platform_tag": "023e" },
      "TFT": { "app_label": "彩屏仪表",   "app_version": "v3.1.7",   "platform_tag": "0317" },
      "CHG": { "app_label": "充电器",     "app_version": "v5.0.13",  "platform_tag": "050d" },
      "MCU": { "app_label": "电机控制器", "app_version": null,       "platform_tag": null },
      "BMS": { "app_label": "电池",       "app_version": "v2.0.0.8", "platform_tag": "2008" }
    },
    "module_map_app_to_platform": {              // v1.6.2 新增：APP 模块名 → 平台代码速查表
      "仪表控制器": "DIS", "彩屏仪表": "TFT", "中控": "ECU",
      "电池": "BMS", "电机控制器": "MCU", "充电器": "CHG"
    },
    "tbox_equivalent": "中控 (ECU) — 九号电摩 T-BOX 即中控模块"
  }
}
```

> 完整定义在 `device_control.py` 模块顶部：`APP_TO_PLATFORM` / `PLATFORM_TO_APP` / `FIRMWARE_KEY_TO_APP` 常量 + `_format_platform_version()` 版本转换函数，可直接 import 复用。

### 8.11 车辆电源控制：滑动开机 / 点击关机（v1.7.5 新增）

```bash
$PY $SK power_on     # 滑动开机：把首页「滑动开机」滑块从最左滑到最右(thumb转右)，界面进入「开机中」
$PY $SK power_off    # 点击关机：点击首页「点击关机」红色电源按钮，回到「滑动开机」关机态
```

⚠️ **这两个动作的底层机制完全不同，且都踩过坑，已固化进 `device_control.py`，不要手敲 `adb`/`input` 重走老路：**

#### 滑动开机（`power_on`）— 必须用 `adb input swipe`，`uiautomator2` 通道无效
- 首页「滑动开机」滑块是自定义 `svgaView` 控件，**uiautomator2 的 `d.touch`/`d.swipe` 被它完全忽略**（pill 红色中心死死不动，0 反应）；
- 只有系统 `adb shell input swipe` 通道（带真实手指类型）能驱动它。命令内部已自动用 `adb -s <serial> shell input swipe` 执行。
- 这正是「helper 通道无效、无现成一条指令可用 → 必须走 adb 兜底」的真实案例：脚本已把 adb 调用封装进 `power_on`，对外仍是一条指令（与 §8.13 兜底原则一致）。
- 滑过去只到 **「开机中」过渡态**；**真正通电还需物理按整车电源按钮**（按后界面才显示「点击关机」）。自动化只能完成"滑过去"这一步 —— 这是设计如此，不是失败。
- 成功判据：`滑动开机` 文字消失、`开机中` 出现（命令返回 `ok:true` 即代表滑块已滑过去）。
- 坐标用**屏幕比例换算**（基准 1080×2400 实测）：起点 = 红色按钮(thumb)中心(最左) ≈ `w*0.4343, h*0.4783`；终点 = 拖到滑块右界之外使 thumb 被 clamp 到底 ≈ `w*0.7037`。不要改成像素写死。

#### 点击关机（`power_off`）— 用 `uiautomator2` click 即可
- 开机态下「点击关机」是常规可点 tile，`d.click` 在 dump XML 中 `svgaView` 视觉中心（≈ `w*0.5, h*0.4783`）即可触发，无需 `adb`。

#### 完整开机链路（自动化 + 人工）
1. `power_on` → 滑块滑过去，APP 显示「开机中」（自动化完成）；
2. 人工按**整车物理电源按钮** → 通电，APP 显示「点击关机」（真正开机）；
3. 需要关机时 `power_off` → 回到「滑动开机」。

> ⚠️ 历史坑回顾（已写入记忆，勿重蹈）：曾误以为"滑块滑不动、必须手动"——根因是①错用 `u2.bounds()` 拿坐标（该控件报的是错误坐标系，偏左 236px）、②错把"出现点击关机"当成功标准（那要等整车按钮）、③用了 `d.swipe` 通道（被忽略）。正确路径就是 `adb input swipe` + 以「开机中」为滑过去判据。

---

### 8.12 APP 功能速查（按功能直达，优先用 helper）

下表覆盖九号出行 APP **已实机核实**的全部主要功能（首页 + 更多功能 19 项）。**新任务一律用通用执行器 `cmd`（见 §8.2.5）**，不再逐条写死指令；表中 `setting`/`toggle_setting` 仅作兼容参考：
- `setting --name "<设置项名>"`：自动 `go_to_page more_functions` + 点开任意设置项（打开二级列表/对话框/开关行）。
- `toggle_setting --name "<开关名>" --expect checked:true|false`：自动定位该行内 `CompoundButton` 并 retry 到期望状态，**关闭类开关弹出的确认框（确定/取消）会自动点「确定」**（如 驻车感应关闭时弹"关闭后，会禁用自动锁车功能"）。

任何"去页面"动作都先 `go_to_page`/`navigate_to`（见 §8.10），到了页面再操作；helper 匹配不到的控件才走兜底（§8.13）。

#### 一、首页（home / `MainOversea`）
| 功能 | 直达方式 |
|---|---|
| 闪灯鸣笛 / 鸣笛 / 闪灯 | `$PY $SK tap --text "闪灯鸣笛"` |
| 感应解锁（开关） | `go_to_page home` → `retry --text "感应解锁" --expect checked:true/false` |
| 安防设置 | `setting --name "安防设置"` |
| 仪表盘数据（电量% / 续航 km / 最近骑行 / 总里程） | `texts` 或 `screenshot` 读文字；结构化整车数据走平台 `device-status`（§5.4） |
| 精准续航（开启/关闭/判定） | `precise_range_status`（首页**整图**截图，不裁剪）+ `cmd --target "精准续航" --action on/off/toggle`；判定标准见 §8.5.4（注意：精准续航是 APP 本地配置，平台不下发指令，S 列填 N/A） |
| 滑动开机 / 点击关机 | `power_on` / `power_off`（见 §8.11） |

#### 二、更多功能（more_functions）— 共 19 项（2026-08-07 实机全量抓取）

**① 打开即进入二级页/列表（用 `setting --name` 直达）：**
| 设置项 | 备注 / 二级页内容 |
|---|---|
| 安防设置 | 二级安全设置页 |
| 灯光设置 | 含「延迟关闭大灯（关闭/开启）」等 |
| 音效设置 | 音效/彩蛋皮肤开关 |
| NFC和密码设置 | NFC 卡 / 密码管理 |
| 快捷功能定义 | 自定义快捷按键 |
| 骑行模式设置 | 自定义档位模式 |
| 转把设置 | 油门与转把相关（同 `go_to_page throttle`） |
| 安心守护 | 安全区域/电子围栏（同 `go_to_page safety`） |
| 实验室 | 智能后仰抑制等实验功能（同 `go_to_page lab`） |
| 电池信息与设置 | 主/应急电池电量、电压、温度、充电上限（同 `get_battery_info`） |
| 设备信息 | 型号/车架号/各固件版本（同 `get_device_info`） |
| 解绑车辆 | ⚠️ **危险操作**，仅确认需要时执行 |

**② 行内开关（用 `toggle_setting --name` 直达，自动处理确认框）：**
| 开关 | 说明 |
|---|---|
| 驻车感应 | 监测边撑是否收起；**关闭会弹确认框"关闭后，会禁用自动锁车功能"**（命令已自动点确定） |
| 自动锁车设置 | 进入子页后有「离车自动上锁」开关，见 §8.5 / §8.6（`retry --id switch_view --expect`） |
| 低电量延长续航 | 电量<20% 时自动调低车速上限 |
| 电子刹车 | 行内开关 |

**③ 弹窗/选项类（先 `setting --name` 打开，再 `tap` 选项）：**
| 设置项 | 说明 |
|---|---|
| 能量回收强度 | 标准 / 弱 / 关闭（打开后弹窗选「标准」等） |
| 公英制切换 | 公制 / 英制 |

> 说明：②/③ 里的开关与选项名（如「延迟关闭大灯」「能量回收强度」）同样可用 `setting --name` 或 `toggle_setting --name` 直达；`toggle_setting` 专用于行内 `CompoundButton` 且需判定 `checked` 状态。凡"直达方式"是 `tap --text/--id` 的都可包进 `run --json` 组合；涉及开关状态判定的包一层 `retry`（§8.6）。

#### 三、组合与判定
- 多步串联：`run --json '[["setting",{"name":"灯光设置"}],["tap",{"text":"延迟关闭大灯"}],["retry",{"name":"延迟关闭大灯","expect":"checked:true"}]]'`（先打开设置页，再操作其中开关）。
- 读开关状态一律以元素属性（`checked`）为准，截图仅供调试；APP 偶发"假超时/未刷新"时以平台下发指令（`commands --watch`，§9）为权威判据，按 §8.5.2 三段归因定责（无下发=脚本问题 / 有下发无响应=设备无响应 / 有下发有响应但APP无变化=APP问题）。
- helper 选择器（`--text/--id/--xpath`）匹配不到目标控件时，走 §8.13 兜底。

### 8.13 兜底方案（三级，逐级降级）

**使用原则**：helper 已覆盖的功能一律走 helper（`tap --text/--id/--xpath`、`setting`、`toggle_setting`）；**只有某功能没有现成 helper 能一条指令完成时**，才按下面三级顺序降级。dump/图像兜底都慢、依赖界面不变、坐标易错，仅作兜底、**不能作为首选**。

**Tier 1 — 相对定位（首选兜底）**：`device_control.py` 的 `tap --text/--id/--xpath`（自动上溯可点击祖先），不受列表滚动位移影响。

**Tier 2 — `uiautomator dump` → 解析 XML → 算中心 → `input tap`**：
```bash
SERIAL=A2TBV2C27014459
# 1) 抓当前布局 XML 到设备，再拉回本机
adb -s $SERIAL shell uiautomator dump /sdcard/ui.xml
adb -s $SERIAL pull /sdcard/ui.xml ./ui.xml
# 2) 解析目标节点 bounds（示例：找 text="某按钮" 的节点）
#    bounds="[x1,y1][x2,y2]" → 中心 cx=((x1+x2)//2), cy=((y1+y2)//2)
# 3) 用设备像素坐标点击
adb -s $SERIAL shell input tap <cx> <cy>
```
- 坐标来自**设备真实像素**（`input tap` 吃设备像素，与 density 无关）；界面位移/列表滚动会使坐标失效，故用完即弃。
- 优先用 `device_control.py` 的 `dump`/`texts` 看元素，`tap --text/--id/--xpath` 相对定位（不受位移影响）；只有相对定位也匹配不到时，才手算坐标兜底。
- 典型真实案例：首页「滑动开机」`svgaView` 控件 uiautomator2 完全忽略，必须用 `adb shell input swipe`（已封装进 `power_on`），见 §8.11。

**Tier 3 — 图像兜底：截图 → 图像理解 → 像素点击（dump 抓不到控件时）**：
当目标控件是 **canvas / SVGA / 游戏化视图 / 自定义绘制**（uiautomator2 的 dump 里根本没有对应节点，Tier 2 无从解析）时，改用图像方式：
1. 截图：`$PY $SK screenshot --out shot.png`（输出**设备像素**图）。
2. **用图像理解在截图里定位目标元素，得到它在图像上的像素坐标 (px, py)**（即「屏幕像素坐标」）。
3. 像素点击（两条等价路径，坐标系一致）：
   - helper：`$PY $SK tap_xy --x <px> --y <py>`（u2 `d.click`，吃设备像素）
   - 原生：`adb -s $SERIAL shell input tap <px> <py>`
- ⚠️ **分辨率映射**：`screenshot` 输出的是**设备像素**（与 `input tap` / `tap_xy` 同坐标系，1:1 直接可用）；若截图被缩放查看或用了非 1:1 的采样，需先把图像理解得到的坐标按「原图宽高 ÷ 显示宽高」缩放回设备像素再点。
- ⚠️ 与 Tier 2 同样：坐标依赖界面不变，列表滚动/动画会改变位置，用完即弃；能回到 Tier 1/2 相对定位时优先回去。

---

### 8.10 统一页面导航引擎（v1.6.0 新增）⭐ 所有"去目标页面"的唯一入口
把"去页面"从各业务里抽出来集中管理，彻底与"在页面操作"解耦。任何九号 APP 命令要换页，都只走这一层。

**页面树 `PAGE_TREE`（脚本内常量，单一事实来源）**：
```python
PAGE_TREE = {
    "outside":        { "edges": { "home": {"action": "launch", "package": NINEBOT_PKG} } },
    "home":           { "edges": { "more_functions": {"action": "tap_text", "text": "更多功能"} } },
    "more_functions": { "edges": { "home": {"action": "back"},
                                   "device_info": {"action": "scroll_tap_text", "text": "设备信息", "max_scroll": 6} } },
    "device_info":    { "edges": { "more_functions": {"action": "back"} } },
}
```
- 每个节点 = 一个 APP 页面；`edges` = 从本页到邻居页的**导航边**（一条动作描述）。
- 新增目标页（如 `固件详情`、`安防设置`）：只在 `PAGE_TREE` 加节点和边即可，业务代码零改。

**导航四件套（脚本内函数）**：
| 函数 | 作用 |
|---|---|
| `detect_current_page(d)` | **查询当前页面**：先按 `d.app_current()` 的 activity 名粗判；遇到「一个 activity 承载多页」时，用 `d.dump_hierarchy()`（完整 XML，等价于 adb uiautomator dump）解析全部 text/content-desc 做二次区分。根页返回 `home/more_functions/device_info/battery/safety/throttle/lab/fota_page`；「更多功能」的任意二级子页（灯光/音效/NFC/安防…）返回 `more_functions_sub`；不在九号APP返回 `outside`；前台但无法识别返回 `unknown` |
| `_bfs_path(start, target)` | 在 `PAGE_TREE` 上 BFS 求"当前页→目标页"最短路径（含两端） |
| `_exec_nav_action(d, action)` | 执行单条导航边（launch / tap_text / scroll_tap_text / back） |
| `navigate_to(d, target)` | **统一导航**：查当前页→求路径→逐边执行并校验到达（tap 类失败自动重试）→返回 `{ok, from, path, steps, final_page}` |

**直接调用（只去不操作）**：
```bash
$PY $SK go_to_page --page device_info     # 直接走到设备信息页（不提取）
$PY $SK go_to_page --page home           # 一路 back 回到首页
$PY $SK go_to_page --page more_functions
```
`--page` 取值即 `PAGE_TREE` 的节点：`outside / home / more_functions / device_info`（传其它值会报"未知目标页面"并列出可用页）。

**业务命令的正确写法（导航与操作分离）**：
```python
def do_xxx(d, opts):
    nav = navigate_to(d, "device_info")      # 1) 先统一去目标页（与具体操作无关）
    if not nav["ok"]:
        return {"ok": False, "navigation": nav}
    return extract_xxx(d)                    # 2) 到了页面再做具体操作（假设已在页上）
```
> 实测覆盖的入口场景：已在设备信息页 / 在更多功能页 / 在首页 / APP 未前台（自动 `launch`）。全部走同一条 `navigate_to`，判定以 activity 为准（之前用"可见文字"判定会因长列表"设备信息"被折叠而误判为 unknown，已改为 activity 优先）。

---

### 8.14 高级功能封装 `ninebot_features.py`（v2.3 新增）⭐ APP 功能一键操作

`scripts/ninebot_features.py` 把 `device_control.py` 的底层能力封装成**语义化的 Python 函数**，
每个功能都有 `set/status` 两种操作，调用者无需关心 UI 定位细节。

**设计原则**：
1. 每个功能一个函数，参数语义化（action="on"/"off"）
2. 自动检测灰色（不可用）功能，返回明确错误信息（如"可能需要蓝牙连接"）
3. 自动滚动查找功能入口
4. 返回值统一为 dict，含 ok / state / message

**用法（CLI）**：
```bash
PY=C:/Users/venus.li/.workbuddy/binaries/python/envs/default/Scripts/python.exe
SK=C:/Users/venus.li/.qwenpaw/workspaces/default/skills/ninebot-project/scripts/ninebot_features.py

# 列出所有已封装功能
$PY $SK list

# 安防设置
$PY $SK lock_alarm_set on                    # 锁车后移动报警：开启
$PY $SK lock_alarm_status                    # 查询状态
$PY $SK lock_alarm_sensitivity_set 标准       # 报警灵敏度
$PY $SK lock_alarm_volume_set 80             # 报警音音量（0-100）
$PY $SK transport_mode_set on 3小时           # 运输模式：开启+设时间
$PY $SK transport_mode_status                # 查询运输模式状态

# 音效设置
$PY $SK sound_volume_set 80                  # 提示音音量（0-100）
$PY $SK sound_effect_set 音效2               # 提示音音效

# 更多功能根页开关
$PY $SK parking_sensor_set on               # 驻车感应
$PY $SK auto_park_set on                    # 自动驻车
$PY $SK electronic_brake_set on             # 电子刹车
$PY $SK tcs_set off                         # 牵引力控制系统
$PY $SK nitro_mode_set on                   # 氮气模式
$PY $SK easter_egg_set on                   # 彩蛋功能
$PY $SK reverse_power_set off               # 倒车断电

# 更多功能根页选择类
$PY $SK speed_lock_set 20km/h               # 速度安全锁
$PY $SK energy_recovery_set 弱               # 能量回收强度
$PY $SK unit_switch_set 公制                 # 公英制切换

# 子页面功能
$PY $SK delayed_light_off_set 10秒           # 灯光设置-延迟关闭大灯
$PY $SK auto_lock_switch_set on             # 自动锁车设置-离车自动上锁
$PY $SK auto_lock_time_set 5秒              # 自动锁车设置-自动上锁时间
$PY $SK nfc_physical_card_set off           # NFC实体卡开关

# 公共充电桩适配（特殊交互：开关是 ImageView，不是标准 switch_view）
$PY $SK public_charger_power_limit_set on    # 开启充电功率限制
$PY $SK public_charger_power_limit_status    # 查询状态
$PY $SK public_charger_power_limit_value_set 1200W  # 设置功率上限

# 设备信息（只读）
$PY $SK get_device_info                      # 获取车型/车架号/序列号/里程等
```

**用法（Python 导入）**：
```python
from ninebot_features import NinebotFeatures
nf = NinebotFeatures()

nf.parking_sensor_status()         # → {"ok": True, "state": "on", ...}
nf.parking_sensor_set("off")       # → {"ok": True, "message": "「驻车感应」关闭成功"}
nf.delayed_light_off_set("10秒")   # → {"ok": True, "target": "10秒", ...}
nf.get_device_info()               # → {"ok": True, "info": {"model": ..., "vin": ..., ...}}
```

**已封装功能清单**：

| 分类 | 功能 | 类型 | 方法 |
|---|---|---|---|
| 安防设置 | 锁车后移动报警 | 开关 | `lock_alarm_set/status` |
| 安防设置 | 报警灵敏度 | 选择 | `lock_alarm_sensitivity_set/status` |
| 安防设置 | 报警音音量 | 滑块 | `lock_alarm_volume_set/status` |
| 安防设置 | 运输模式 | 开关+选择 | `transport_mode_set/status` |
| 音效设置 | 提示音音量 | 滑块 | `sound_volume_set/status` |
| 音效设置 | 提示音音效 | 选择 | `sound_effect_set/status` |
| 根页开关 | 驻车感应/低电量延长续航/电子刹车/自动驻车/精准续航/TCS/氮气模式/彩蛋功能/倒车断电 | 开关 | `xxx_set/status` |
| 根页选择 | 速度安全锁/能量回收强度/公英制切换 | 选择 | `xxx_set/status` |
| 灯光设置 | 延迟关闭大灯 | 选择(5秒/10秒/15秒/关闭) | `delayed_light_off_set/status` |
| 自动锁车 | 离车自动上锁/自动上锁时间 | 开关+选择 | `auto_lock_switch_set/status`, `auto_lock_time_set/status` |
| NFC设置 | NFC实体卡 | 开关 | `nfc_physical_card_set/status` |
| 电池信息 | 公共充电桩适配 | 特殊开关+选择 | `public_charger_power_limit_set/status/value_set` |
| 设备信息 | 车型/车架号/序列号/里程 | 只读 | `get_device_info` |

**灰色功能检测**：当功能不可用（灰色，通常需要蓝牙连接）时，返回：
```json
{"ok": false, "error": "「某功能」功能不可用（灰色），可能需要蓝牙连接或车辆状态不支持", "available": false}
```

**代码架构**：
- `_ToggleFeature` — more_functions 根页行内开关基类
- `_SubPageSwitchFeature` — 子页面开关基类（含错误弹窗检测）
- `_SliderFeature` — 滑块类基类（按住→拖→看值→调→到位才松手）
- `_SelectorFeature` — 选择类基类
- `_RootPageSelectorFeature` — 根页选择类基类
- `_SubPageFeature` — 子页面通用基类（open/list）
- `PublicChargerAdapter` — 公共充电桩适配（特殊交互：ImageView 开关 + 功率选择）

---

## 9. 查看平台下发指令（设备链路核验）⭐ APP 假超时的权威判据

### 9.1 背景与链路
设备控制的真实链路是：
**APP 设置 → 平台下发指令到设备 → 设备接收并执行 → 返回结果到平台 → APP 的值才改变**。

已知问题：APP 偶发「假超时」——设备其实已控制、平台也下发了指令且有设备回应（`resp_code=01`、`status=3`），但 APP 仍显示超时、数据也没刷新（实际已改变）。此时**不能只信 APP 显示**，要以平台的下发/回应记录为权威判据。

### 9.2 接口（来自抓包验证可用）
- `GET /service/iot-console-api/device/command`
- 参数：`productKey`、`sn`、`deviceId`、`startTime`、`endTime`（epoch 秒）
- 返回 `data[]`，每条即一条平台下发指令，关键字段：
  - `req_time` 平台下发时间；`resp_time` 设备回应时间（空=未回应/超时）
  - `resp_code` 设备回应码（`01`=已回应；空=未回应）；`status` 状态字符串（`3`=设备已回应完成）
  - `cmd_body` 平台下发的指令体（sourceId/tragetId/cmdId/data/index…）；`resp_data` 设备回执体
- 已在 `ninebot_ota.py` 实现为 `commands` 子命令（含字段兼容：设备列表返回 camelCase，脚本内部归一化为 snake_case）。

### 9.3 用法
```bash
# 列表模式：查看近 N 分钟平台下发的指令，并给出链路核验结论
python ninebot_ota.py commands <IMEI或SN> --minutes 10

# watch 模式：APP 在手机上点完设置后，立刻在本机跑这条，
# 它会轮询等待平台下发的新指令并跟踪到设备回应，直接判定"下发+回应"是否成功
python ninebot_ota.py commands <IMEI或SN> --watch 30
```
输出结论：
- `✅ 设备已回应` + `status=3` + `resp_code=01` → 平台已下发且设备已执行 → **即便 APP 显示超时，实际链路成功**。
- `⏳ 未回应/超时`（status=2 已送达但无 resp）→ 可能真超时/设备离线，需结合 APP 判断。

### 9.4 标准工作流（APP 设置 → 平台核验）
1. 用 §8 的 `device_control.py` 在手机 APP 上点设置（如"闪灯鸣笛""离车自动上锁"）。
2. **立刻**在本机跑 `commands <SN> --watch 30`：等待平台下发该指令并确认设备回应。
3. 以命令记录的 `status`/`resp_code` 为最终判定，**不依赖 APP 的超时提示**。
   - 若 `resp_code=01` 但 APP 仍显示旧值 → 报告"平台链路成功，APP 显示异常（已知假超时）"。
4. 历史排查：`commands <SN> --minutes 120` 拉长时间窗看完整下发记录。

### 9.5 会话 Cookie / 鉴权
- **自动登录已内置**：`ninebot_ota.py` 顶部 `ACCOUNT`/`PASSWORD`（`dehao.zhang@ninebot.com` / 当前密码）即登录凭据；`_session()` 每次自动 `ensure_authenticated()`，失效即自动 `login()`，登录结果持久化到 `scripts/ninebot_cookies.json` 跨进程复用（约 30min 过期）。
- 手动：`python ninebot_ota.py login` 刷新 Cookie；改密码只改 `PASSWORD` 一行。
- 别再手动从浏览器复制 Cookie 覆盖顶部 `COOKIES` 初值——那是兜底默认值，登录会覆盖它。

### 9.6 ⚠️ 实测踩坑（已固化）
- **`status` / `req_time` 在 JSON 里是字符串**：比对/排序前必须 `int()` 转换（如 `int(c.get("req_time") or 0) >= t`），否则会 `TypeError` 或漏判。
- **APP 显示与平台结论冲突的真实案例（离车自动上锁 / 自动锁车设置）**：
  - APP 元素 `checked` 稳定显示 `True`（ON），即使退出页面重进也保持不变；
  - 但平台记录该「关闭」指令 `cmd_body.data="04000000"`、`status=3`、`resp_code=01` → **平台已下发且设备已回应成功**。
  - 结论：这就是 §9.1 的「APP 假超时」变体——**APP 开关显示未随指令更新，但指令在平台/设备侧已成功**。此时一律以平台指令为准，并提示「APP 显示异常，实际已生效」。
- **协议特征（离车自动上锁）**：`cmd_body.data` `04000400`≈开启、`04000000`≈关闭；`resp_data "7D"`=设备 ACK。可按 `cmd_body` 含 `"04000000"` 过滤关闭类指令。
- 车辆 SN 与当前手机 APP 配对：`48DGZ2602J0022`（deviceId `1001232`，productKey `kBwCVBq4`）；脚本 `test_autolock_v2.py` 为元素级+平台级双判定模板。

---

## 10. 感应解锁三件套（2026-12-11 实测固化：取消配对 / 开启 / 关闭）

一键脚本：`scripts/induction_unlock.py`（单文件，`uiautomator2` + adb dumpsys）。四个子命令：

```bash
PY=C:/Users/venus.li/.workbuddy/binaries/python/envs/default/Scripts/python.exe
$PY scripts/induction_unlock.py --serial <手机SN> status    # APP按钮状态 + 系统配对表
$PY scripts/induction_unlock.py --serial <手机SN> disable   # 关闭感应解锁
$PY scripts/induction_unlock.py --serial <手机SN> enable    # 开启感应解锁（兼容已/未取消配对）
$PY scripts/induction_unlock.py --serial <手机SN> unpair    # 取消配对（前置校验：on 且已配对）
# 可选 --bt-name 九号电动0011 --bt-addr 3C:CB:01:50:FE:30 --max-retry 3
```

**操作语义（用户口径）**：① 取消配对：前置必须「感应解锁已开启且配对成功」，否则直接拒绝；
② 开启感应解锁：兼容「已取消配对」与「未取消配对」两种前置；③ 关闭感应解锁。

### 10.1 三条链路（实测验证通过）

| 链路 | 路径 |
|---|---|
| 关闭 | 首页「感应解锁」/「感应解锁3.0」入口 → 功能页下拉到底「关闭感应解锁」→ 确认框「立即关闭」 |
| 开启（已配对） | 开启 → 权限引导页「下一步」→ 直接弹「感应解锁已开启」→「完成」 |
| 开启（未配对/配对丢失） | 开启 → 下一步 → **「开始配对」中转页**（按钮变「重新配对 56s」倒计时）→ 系统配对确认 → 点「配对」→「感应解锁已开启」→「完成」 |

### 10.2 ⚠️ 配对弹窗有两种形态（第二次配对开始常走通知栏）

- **形态A 系统对话框**：`要与“🛵九号电动0011”配对吗？`＋【配对】【取消】。
- **形态B 通知栏**：无对话框，只发通知「配对请求 · 点按即可与“…九号电动0011”配对」（APP 页面会提示
  「若弹框无法弹出，请打开通知栏点击配对通知」）。脚本处理：`adb shell cmd statusbar expand-notifications`
  → dump 找 `textContains=<蓝牙名>` 的通知 → 点它 → 等 1.5s → 点「配对」。
- **弹窗存活时间很短**（实测几秒内消失），跨 shell 命令的 RPC 延迟根本点不到——必须**单进程内**
  「发现→点击」连续完成（脚本就是这么写的）。手动操作时也一样：开始配对后立刻拉通知栏点通知。

### 10.3 车辆识别与首页布局

- **蓝牙名 ↔ 序列号规则（用户口径）**：设备信息里的「设备序列号」**后 4 位 = 经典蓝牙名后 4 位**
  （实测 Xaber 300 序列号 `48DJZ2646J0011` ↔ 蓝牙名「九号电动0011」）。多车环境先查序列号认车，别猜。
- 蓝牙地址从 设备信息/蓝牙设置页 读，或 `dumpsys bluetooth_manager` 的 Bonded devices 段。
- 首页有两种布局：**蓝牙已连接时**显示卡片布局（「感应解锁3.0」卡片 tvCardTitle，副标题「功能已开启/已关闭」
  可当状态判据）；**未配对时**回退旧布局（仪表盘/滑动开机/感应解锁/安防设置/闪灯鸣笛 卡片）。
  旧布局点「感应解锁」卡片**文字区域**（非图标）直接进功能页；点图标区会进「使用指南」（别踩）。
- APP 重启/断配对后会自动切回默认车页——`go_induction()` 已处理（ensure_app → back → 首页卡片）。

### 10.4 实现层踩坑（改脚本前必读）

1. **元素匹配必须精确 `text=`**：页面描述文案「**开启感应解锁**后，携带手机靠近车辆…」会被
   `textContains('开启感应解锁')` 误命中，导致状态/页面判定全错、不滚动——`exists()/state()` 一律精确匹配。
2. **蓝牙栈异步**：unpair/pair 后 `dumpsys bluetooth_manager` 的 Bonded devices 有 1~6s 同步延迟，
   校验必须轮询（脚本已内置 6-8 次 × 1s），单次读会误报"仍在配对列表/未配对"。
3. **解析 bonded 只认设备行**：`^ADDR \[ DUAL \] 名称`，段后面的 metadata 日志行也含地址，整段抓会误判。
4. **`cmd`/`tap_xy` 的 CLI 参数坑**：`device_control.py` 的 `opts_from_args` 漏了 `x/y` 键，
   `tap_xy` 命令行传参必失败 → 用 `run --json '[["tap_xy",{"x":..,"y":..}]]'` 绕过。
5. 首页卡片（tvCardTitle/tvDesc）`clickable=false`，要点**中心坐标**（`d.click(*el.center())`）。
6. enable 失败重试的口径（用户确认）：**失败不回退**，原地再点「开始配对」（或「下一步」）重新触发配对，最多 3 次。
7. 状态判定优先级：APP 底部按钮文字（关闭感应解锁=on）> 首页卡片副标题 > 系统配对表。
### 10.5 循环压测脚本（取消配对→重配对 + 录像取证）

一键生成器：`scripts/make_induction_pressure.py`——按 pressure-test 标准产物一键生成循环压测项目
（`device.yaml` 全中文注释 + 单文件压力脚本），输出目录默认 `D:/work/九号/感应解锁循环压力/`。

```bash
python scripts/make_induction_pressure.py          # 生成/刷新项目（重新生成 device.yaml 与压力脚本）
cd D:/work/九号/感应解锁循环压力
python 感应解锁取消配对重配对压力.py --sim --once 1   # 无硬件自检
python 感应解锁取消配对重配对压力.py --once 1        # 真机冒烟 1 轮
python 感应解锁取消配对重配对压力.py                 # 正式跑（rounds=0 无限，Ctrl+C 退出打最终报告）
```

流程：每轮 = 分段录像 → 蓝牙设置页取消配对 → APP 重配对开启 → 停止录像并 pull 回电脑 → 删手机端文件（防存储积压）。
产物：每次运行一个时间戳目录（log/ + video/），录像文件名 `感应解锁循环_轮次_起止时间_segNN.mp4`。

device.yaml 关键字段（文件内全有注释）：rounds(0=无限)/fail_stop_flag(true=失败即停保留现场)/
max_retry(配对重试)/rec_time_limit(单段录像秒数)/bt_name、bt_addr(留空自动解析)/wait_time。

实测踩坑（都已修进生成器，改代码时别回退）：
1. screenrecord `--time-limit` 上限 180，传 183 直接拒绝启动 → 手机上无录像文件；分段轮转由后台线程在 limit 秒控制。
2. `am start BLUETOOTH_SETTINGS` 前必须 `am force-stop com.android.settings`，否则只把设置应用残留任务栈
   （如 WLAN 页）带到前台，蓝牙页根本没打开。
3. 「更多功能」页顶部快捷功能定义区有同名拖拽项（设备信息/感应解锁/更多功能），点击无效——必须逐个候选
   点+验证；误入解绑确认页立即 back（脚本有守卫）。
4. 配对/取消配对后 dumpsys Bonded 有 1~6s 异步延迟，判定必须轮询；`text=True` 子进程必须显式
   `encoding=utf-8`（蓝牙名含 emoji，系统 GBK 默认解码会炸）。
5. 配对弹窗两形态（系统对话框/通知栏「配对请求」通知），存活期极短——必须单进程内"发现→点击"。
6. enable 成功判定三层：成功弹窗 → 兜底状态校验（APP按钮+配对表）→ go_induction 回读；日志明确打印
   「开启方式」与「配对方式」。
7. uiautomator2 RPC 在系统配对弹窗期间可能掉线（RemoteDisconnected），重新 `u2.init` 或重试即可。
8. 长跑整轮验证：agent 沙箱会回收后台子进程，用计划任务 `schtasks /run`（独立窗口）或让用户双击 bat。
