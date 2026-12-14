# WDA on Windows 部署指南

目标：不拥有 Mac、不装 Xcode，在 Windows 上完成「获取 WDA → 重签名 → 安装 → 启动 → 接入 Appium」全流程。

适用：iOS 17 及以上真机（本指南按 iOS 26 编写），Windows 10/11。

配套文件（放在同一个目录，路径按 `config.bat` 里的约定摆放）：

| 文件 | 作用 |
|---|---|
| `config.bat` | **唯一需要修改的文件**，所有路径、UDID、bundle id、证书路径都在这里 |
| `preflight.bat` | 环境体检：工具、设备、包结构、bundle id、证书是否就位 |
| `sign_wda.bat` | 删框架、改 bundle id、签名、打包 ipa |
| `pack_unsigned.bat` | 无证书时用：删框架 + 打成规范 ipa，交给 Sideloadly |
| `start_wda.bat` | 挂开发者映像、启动 WDA、自动 curl 验收 |

---

## 0. 先理解三个概念，否则一定会走弯路

**WDA 不是普通 App。** 它是一个 XCTest 测试包（test runner）。装到手机上点图标，一定会秒退，这不代表签名失败。它只有在 testmanagerd 注入测试会话时才会真正跑起来，才会监听 8100 端口。

**签名只解决「能装」。** 装完不会自动出端口，必须用启动器（tidevice / go-ios / Appium）拉起。

**判断成功的唯一标准**：`curl http://127.0.0.1:8100/status` 返回 JSON。不是看图标能不能点开。

---

## 1. 环境准备

按顺序装，缺一个后面都会卡。

| 组件 | 用途 | 获取方式 |
|---|---|---|
| Apple 移动设备驱动 | Windows 识别 iPhone | 苹果官网的 **独立版 iTunes**（不要用 Microsoft Store 版）<br>https://www.apple.com/itunes/download/win64 |
| Python 3.9+ | 跑 tidevice / pymobiledevice3 | https://www.python.org/downloads/ ，安装时勾选 Add to PATH |
| Node.js（可选） | 用 npm 拉 WDA 包 | https://nodejs.org/ |
| zsign | Windows 上重签名 | https://github.com/zhlynn/zsign/releases ，下 `zsign-windows` 压缩包，解压出 `zsign.exe` |
| tidevice | 安装、启动 WDA | `pip install tidevice` |
| pymobiledevice3 | 挂开发者映像、装包、看日志 | `pip install -U pymobiledevice3` |

装完先做一次连通性自检，插上手机、解锁、点「信任」：

```bat
pymobiledevice3 usbmux list
```

能列出 UDID 才算环境通了。列不出来，先解决驱动问题，别往下走。

---

## 2. 获取 WDA 包

WDA 官方只发布**未签名**的构建产物，拿到后必须自己签。

### 方式 A：GitHub Releases（唯一可用的预编译来源）

https://github.com/appium/WebDriverAgent/releases

下载 **真机** 包 `WebDriverAgentRunner-Runner.app.zip`。名字里带 `Sim` 的是模拟器包，Windows 场景用不上。

> 实测记录（2026-12）：公司网络下 `api.github.com` 会因共享出口 IP 返回 403 限流，但 release 文件的直连下载完全正常，不受影响。不要用 API 拉资产清单去判断"能不能下"，直接开 release 页面。

### 方式 B：npm 包（只带源码，不含预编译产物）

`npm i appium-webdriveragent` 从 16.x 起只发布源码工程（`.xcodeproj`、`WebDriverAgentLib/` 等），**包里已经没有 `WebDriverAgentRunner-Runner.app.zip`**。

如果你机器上正好是更早的版本，可能还带着那个 zip；否则不要走这条路，它只能配合 Mac 上的 Xcode 使用。

### 方式 C：机器上已经装过 Appium

同样只有源码，没有可安装的构建产物。可以跳过。

### 拿到包后先检查两件事

1. **版本 ≥ 5.10.0**（iOS 17+ 的硬性下限）。当前最新是 17.2.x；16.x 是 2025 年的版本，在 iOS 26 上大概率能用，但如果出现"启动成功、查询元素异常"这类怪现象，优先怀疑版本落后，升级到 17.x 再试。
2. **看 `Frameworks` 目录里有没有 `XC*.framework`**。有就删掉，这是 iOS 17+ 启动即崩的头号原因；新版构建大多已经不带（v16.15.3 实测就没有），但仍要确认。

```bat
dir /b WebDriverAgentRunner-Runner.app\Frameworks
```

看到 `XCTest.framework`、`XCTAutomationSupport.framework` 之类的，全部删除（`sign_wda.bat` 会自动处理）。

---

## 3. 准备签名材料

这一步决定后面能不能用，务必逐项核对。

### 3.0 可行性：这条路上有公开案例吗

**结论：可行，但只对「个人开发者证书」成立，企业证书不行。**

四条依据：

1. Appium 官方文档明确写：免费 Apple 账号（Personal Team）同样可以给 WDA 签名并绑定设备使用
2. tidevice 官方文档写明**不支持运行企业证书签名的 WDA**——这正是爱思助手那条路走不通的原因之一，不是操作问题
3. B 站有完整的 Windows 实操记录：爱思装驱动 → Sideloadly 用免费 Apple ID 重签 WDA → `tidevice xctest -B com.wdx.WebDriverAgentRunner.xctrunner` 启动成功，7 天重装一次
4. 开源项目 phone-mcp 把这条链路固化成了标准流程：预编译 WDA → Sideloadly 免费 ID → go-ios 启动 → 到期重装

**没有被验证的部分**：iOS 26 + WDA 16.15.3 + 免费证书这个具体组合，目前没有公开案例。机制上成立，但必须在你这台机器上实跑一次才算数，预计 30 分钟。

**验收判据**：`tidevice` 日志里同时出现这两行，再配合 `/status` 返回 JSON，才算真的通。

```
SignIdentity: 'Apple Development: 你的邮箱'
WebDriverAgent start successfully
```

`SignIdentity` 显示 `Apple Development` 就是个人证书在起作用；如果显示企业证书或签名报错，说明包签错了。

免费账号的四个硬约束，先看清楚再决定要不要走这条路：

| 约束 | 影响 |
|---|---|
| 设备必须联网 | iOS 16 起签名要在线校验，离线设备启动会失败——测试机不联网就别选了 |
| 每台设备最多 3 个自签 App | 装 WDA 会占掉一个名额 |
| 7 天有效期 | 到期重装，或靠工具自动刷新 |
| 企业证书不支持 | 只能用个人/开发证书 |

### 3.1 付费开发者账号（推荐，一年签一次）

需要 Apple Developer Program（688 元/年）。

**第一步，在 Windows 上生成证书请求：**

```bat
openssl req -new -newkey rsa:2048 -nodes -keyout key.pem -out cert.csr -subj "/CN=WDA/O=你的名字/C=CN"
```

**第二步，去开发者后台** https://developer.apple.com/account ：

1. Certificates → 新建 **Apple Development** 证书，上传 `cert.csr`，下载 `.cer`
2. Devices → 添加你的手机 UDID（`pymobiledevice3 usbmux list` 里那串）
3. Identifiers → 新建 App ID，建议直接用通配 `com.你的标识.*`
4. Profiles → 新建 **Development** 描述文件，选上面的 App ID 和设备，下载 `.mobileprovision`

**第三步，合成 p12：**

```bat
openssl x509 -inform DER -in development.cer -out cert.pem
openssl pkcs12 -export -inkey key.pem -in cert.pem -out dev.p12
```

记住输入的密码，签名时要用。

> 为什么用通配 App ID：之后 bundle id 怎么改都在描述文件覆盖范围内，省掉一整套「id 不匹配」的坑。

### 3.2 只有免费 Apple ID（没有证书）

**先把话说死：没有 p12，zsign 这条路走不通。** zsign 要的是「私钥文件 + 描述文件」两样东西，而免费账号的证书只能由 Xcode / Sideloadly / AltServer 这类客户端在登录苹果接口时现场申请，苹果不提供导出。这不是配置问题，是机制限制，不用在这上面花时间。

免费账号唯一可行的是「客户端直签」：工具拿你的 Apple ID 登录，自动建证书、注册设备 UDID、生成描述文件、签名、安装，全程你不接触任何证书文件。

| 工具 | 续签方式 | 适用 |
|---|---|---|
| Sideloadly | 后台 daemon 自动重签，也可手动 7 天一次 | 首选，Windows 上最稳 |
| AltStore + AltServer | 同一 Wi-Fi 下自动刷新 | 备选，需要额外维护一个 App |

Sideloadly 新版本自带 auto-refresh daemon，只要 PC 和手机在同一网络（或插着 USB），它会在到期前自动重签，不用记着每周一重装。

**操作步骤**

1. 打包成规范 ipa。Windows 自带的「压缩文件夹」和 `Compress-Archive` 写进去的是反斜杠路径，iOS 装不上，必须用脚本：

```bat
pack_unsigned.bat
```

输出 `wda\WDA-unsigned.ipa`，XC 框架已删除。

2. Sideloadly 选这个 ipa，填 Apple ID，Bundle ID 改成 `com.随便什么.WebDriverAgentRunner.xctrunner`
3. 点 Start，过程中要 Apple ID 密码和双重认证码
4. 手机上 `设置 → 通用 → VPN 与设备管理` 信任 Apple ID 证书
5. `config.bat` 填好 UDID 和同一个 bundle id，跑 `start_wda.bat`

**7 天到期是什么表现**：App 打不开，提示「无法验证 App」，WDA 直接停。不是签名签错，是证书过期，重装一次即可。

**对长稳测试的影响**：需要连续跑 7 天以上不中断的用例，免费账号做不到。AltStore 能在到期前自动续，但要 PC 常开 + 同一 Wi-Fi，跑自动化时不一定满足。

**什么时候该买**：688 元/年 ≈ 1.9 元/天。只要 iOS 测试是常态化的，这笔钱买的是「不用每周手动重装」和「整条流程可脚本化」。

### 3.3 换成付费证书后要改什么

只有两处：把 `dev.p12` 和 `dev.mobileprovision` 放进 `certs\`，然后从 `pack_unsigned.bat` + Sideloadly 换成 `sign_wda.bat`。bundle id 保持不变，其余脚本一行都不用改。

---

## 4. 签名

### 4.1 一键脚本

编辑 `config.bat`（只有这一个文件需要改），然后按顺序运行：

```bat
preflight.bat
sign_wda.bat
```

脚本会依次做：复制成 Payload 结构 → 删除 XC 框架 → 用 zsign 递归签所有子框架 → 改 bundle id → 输出 `WDA.ipa`。

成功时会打印 `OK: WDA.ipa`。

> 手上没有 p12 就跳过本节，直接走第 3.2 节的 `pack_unsigned.bat` + Sideloadly，那条路不需要证书文件。

### 4.2 手动命令（理解原理用）

```bat
:: 1. 摆成 Payload 结构
mkdir Payload
xcopy /E /I WebDriverAgentRunner-Runner.app Payload\WebDriverAgentRunner-Runner.app

:: 2. 删内嵌 XCTest 框架（iOS 17+ 必做）
rd /s /q "Payload\WebDriverAgentRunner-Runner.app\Frameworks\XCTest.framework"
rd /s /q "Payload\WebDriverAgentRunner-Runner.app\Frameworks\XCTAutomationSupport.framework"
rd /s /q "Payload\WebDriverAgentRunner-Runner.app\Frameworks\XCTestCore.framework"
rd /s /q "Payload\WebDriverAgentRunner-Runner.app\Frameworks\XCUIAutomation.framework"
rd /s /q "Payload\WebDriverAgentRunner-Runner.app\Frameworks\XCUnit.framework"

:: 3. 签名（-m 让 zsign 从描述文件读 entitlements，含 get-task-allow）
zsign -f -k dev.p12 -p 你的密码 -m dev.mobileprovision ^
      -b com.你的标识.WebDriverAgentRunner.xctrunner ^
      -o WDA.ipa Payload
```

三个参数的作用：

- `-m`：把描述文件的 entitlements 写进签名。WDA 能启动全靠这里的 `get-task-allow=true`，手写 entitlements 没用。
- `-b`：同时改 Info.plist 里的 bundle id，保证和描述文件匹配。
- `-f`：强制全量重签，清掉缓存，避免改了包还签出旧结果。

### 4.3 为什么不能用爱思助手

爱思的「IPA 签名」只做签名和安装，不删内嵌框架，对 test runner 这种特殊结构的处理也不完整。结果就是：装得上，启动即崩，且没有任何报错提示。它适合签普通 App，不适合签 WDA。

---

## 5. 安装

```bat
:: 挂开发者磁盘映像（iOS 17+ 必须，否则 XCTest 服务不存在）
pymobiledevice3 mounter auto-mount

:: 安装
pymobiledevice3 install WDA.ipa
```

如果之前装过同 bundle id 的旧包，先卸掉，避免描述文件冲突：

```bat
pymobiledevice3 uninstall com.你的标识.WebDriverAgentRunner.xctrunner
```

装完在手机上确认三件事：

1. `设置 → 隐私与安全性 → 开发者模式` 已打开（改完要重启）
2. `设置 → 开发者 → 启用 UI 自动化` 已打开
3. `设置 → 通用 → VPN 与设备管理` 里已信任你的开发者证书

---

## 6. 启动与验收

### 6.1 一键启动

`config.bat` 里的 UDID 和 bundle id 填好，双击运行。它会挂 DDI、启动 WDA，10 秒后自动 curl 一次状态。

### 6.2 手动命令

```bat
tidevice --udid <你的UDID> xctest -B com.你的标识.WebDriverAgentRunner.xctrunner -e USB_PORT:8100
```

正常输出里会出现：

```
WebDriverAgent start successfully
```

**这个窗口不要关**，关掉 WDA 就停了。

### 6.3 验收

另开一个窗口：

```bat
curl http://127.0.0.1:8100/status
```

返回一段 JSON，`state` 为 `success`，说明整条链路通了。到此为止，签名部分就算彻底跑通。

---

## 7. 接入 Appium

WDA 已经在跑的情况下，capability 这样写（不需要每次让 Appium 重新编译）：

```json
{
  "platformName": "ios",
  "appium:automationName": "xcuitest",
  "appium:udid": "<你的UDID>",
  "appium:platformVersion": "26.0",
  "appium:usePreinstalledWDA": true,
  "appium:updatedWDABundleId": "com.你的标识.WebDriverAgentRunner",
  "appium:bundleId": "com.被测App的bundleId"
}
```

两个细节：

- `updatedWDABundleId` **不要带** `.xctrunner`，驱动会自动补。
- 想让 Appium 自己启动 WDA（不用 tidevice 常驻），就只保留 `usePreinstalledWDA`，去掉 `webDriverAgentUrl`；如果你已经用 tidevice 起了 WDA，可以加 `"appium:webDriverAgentUrl": "http://127.0.0.1:8100"` 直接复用。

---

## 8. 故障对照表

按现象查，不要靠猜。

| 现象 | 根因 | 处理 |
|---|---|---|
| 安装时报 `ApplicationVerificationFailed` | 描述文件不含这台设备 UDID，或已过期 | 后台重新生成 Development 描述文件 |
| 装好点图标秒退 | 正常现象，WDA 不能这样启动 | 用 `tidevice xctest` 启动 |
| `xctest` 报 `invalid code signature` | 子框架未重签，或证书未在设备上信任 | 用 zsign `-f` 重签；信任证书 |
| `xctest` 报 `inadequate entitlements` | 描述文件不是 Development，`get-task-allow=false` | 换 Development 描述文件 |
| `xctest` 卡住后超时，报 testmanagerd | DDI 未挂载，或「启用 UI 自动化」没开 | `pymobiledevice3 mounter auto-mount` + 开开关 |
| 报 bundle id 找不到 | 启动命令里的 id 少了 `.xctrunner` | 用 `pymobiledevice3 apps list` 查实际 id |
| 启动成功但 curl 连不上 | 端口没映射 | 加 `-e USB_PORT:8100` |
| 启动时报 XCTest 相关崩溃 | 包内 `XC*.framework` 没删 | 删掉重新签名 |
| 昨天能用今天不行 | 免费证书 7 天过期 | 重签，或换付费账号 |

拿不到报错时，先看日志：

```bat
pymobiledevice3 syslog live
```

点一下图标，过滤 `amfid`、`CodeSign`、`testmanagerd` 这几个关键词，报错原文会直接写出来。

---

## 9. 日常维护

| 项目 | 频率 | 操作 |
|---|---|---|
| 证书/描述文件续签 | 付费：1 年；免费：7 天 | 更新 p12 和 provisioning，重跑 `sign_wda.bat` |
| WDA 升级 | 跟随 Appium 大版本 | 重新下载 npm 包，重跑签名 |
| 换测试机 | 每台一次 | 后台加 UDID，重新生成描述文件，重签 |
| 换 iOS 大版本 | 每年一次 | 确认 WDA 版本已支持，必要时升级后再签 |

把「删框架 + 签名 + 安装 + 启动」写成一个 bat，续签时双击即可，不用重新理解原理。

---

## 10. 版本与来源速查

| 资源 | 地址 |
|---|---|
| WDA 预编译包（唯一来源） | https://github.com/appium/WebDriverAgent/releases |
| WDA 源码工程（仅 Mac 可用） | `npm i appium-webdriveragent` |
| zsign | https://github.com/zhlynn/zsign/releases |
| tidevice | `pip install tidevice` |
| pymobiledevice3 | `pip install -U pymobiledevice3` |
| iTunes 独立版 | https://www.apple.com/itunes/download/win64 |
| 开发者后台 | https://developer.apple.com/account |

---

## 附录 A：实测记录（2026-12，Windows 11 + 公司网络）

给后来人省时间，这些都是实际跑过的结果。

| 项目 | 实测结果 |
|---|---|
| 独立版 iTunes 驱动 | 机器已有，`Apple Mobile Device Service` 在跑，免装 |
| Python 3.10.6 / Node 22.16 / npm 10.9 | 已有 |
| tidevice 0.12.9 / go-ios 1.3.2 | 已有 |
| WDA 预编译包 v16.15.3 | GitHub Releases 直接下载成功，**包内无 `XC*.framework`**，iOS 17+ 的首要坑天然不存在 |
| zsign v1.1.3 (Windows) | GitHub Releases 下载成功，`zsign.exe --version` 正常 |
| `api.github.com` | 403 限流（共享出口 IP），**但不影响 release 文件下载** |
| `npm i appium-webdriveragent` | 16.x 起只带源码，不含预编译 zip |
| 公司防火墙 | 对 GitHub 与 npm 镜像均放行，无需安全审批 |

唯一缺口是 p12 与 mobileprovision，属于账号问题，不是网络问题。

---

## 附：如果预编译包在你的 iOS 版本上不可用

极少数情况下（比如系统大版本刚发布、官方包还没跟上），需要自己从源码构建。这时可以借用 GitHub Actions 的 macOS 机器，不需要拥有 Mac：

1. 新建 GitHub 仓库，放入 workflow（用 `xcodebuild build-for-testing` + `CODE_SIGNING_ALLOWED=NO`）
2. 点 Run，下载未签名的 `WebDriverAgentRunner-Runner.app`
3. 回到本文第 4 节，正常签名

这条路只在预编译包失效时才需要，日常用不上。