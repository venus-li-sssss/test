# 给 WebDriverAgent 签名部署（Windows，无 Mac，双路线）

这是拿到 T2 能力（点击/输入/滑动）的**唯一门槛**。两条路线都通向同一个目标：
装上一个能被 `tidevice xctest` 拉起的 WDA。免费和付费签出来的 WDA **功能没有区别**，
区别只在有效期和能不能自动化续签。

## 一键工具包 `scripts/wda-kit/`

| 文件 | 作用 |
|---|---|
| `config.bat` | **唯一要改的配置**：UDID / 路径 / bundle id / 端口 / PMD3 启动方式 |
| `preflight.bat` | 环境体检：工具、设备、包结构、签名路线判断 |
| `pack_unsigned.bat` / `.py` | 无证书打包未签名 ipa（免费路线用） |
| `sign_wda.bat` | 有证书时 zsign 一键签名出 `WDA.ipa`（付费路线用） |
| `start_wda.bat` | 挂 DDI + 启动 WDA + `curl /status` 验收 |

`config.bat` 本机已适配的值：
- `UDID=00008150-000205A4367B401C`
- `PMD3=C:\Users\venus.li\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe -m pymobiledevice3`
  （本机裸跑 `pymobiledevice3` CLI 会因缺 `resource.getrusage` 崩，必须经 venv 启动）

标准动作：进 kit 目录改好 `config.bat` → 跑 `preflight.bat` → 按路线走 → `start_wda.bat` 验收。

> ⚠️ skill 目录里的 kit 是**模板**（脚本自会 `cd /d "%~dp0"`，相对路径以 kit 所在目录为基准）。
> 实际部署时把整个 `wda-kit\` 复制到工作目录（与 `wda\`、`zsign\` 同级，如
> `...\wda_deploy\`），或在 `config.bat` 里把 `APP_DIR` / `ZSIGN` 改成绝对路径。
> 本机现成的资源在 `C:\Users\venus.li\.qwenpaw\workspaces\default\wda_deploy\`
> （含 v16.15.3 预编译 WDA 包，已验无 XC\* 框架；npm 包 16.x 只有源码，别从 node_modules 找）。

详细原理与故障对照表见 [WDA-Windows部署指南.md](WDA-Windows部署指南.md)。

## 路线判断（preflight 已内置）

```
certs\dev.p12 + certs\dev.mobileprovision 都在   → 付费路线：sign_wda.bat
缺任一（免费账号永远不会有这两个文件）            → 免费路线：pack_unsigned.bat + Sideloadly
```

**证书项是路线判断，不是失败项。** 免费账号导不出 p12，本来就不需要——Sideloadly 用
Apple ID 现场签。

## 免费路线的三条硬约束（会影响测试方案，必须写进前置条件）

1. **测试机必须联网。** iOS 16 起签名需要在线校验，设备在隔离网段就无法启动 WDA。
2. **7 天有效期。** Sideloadly v0.60+ 有后台自动重签，前提是这台 PC 常开且设备插着 USB
  （或同 Wi-Fi）。到期症状：`wda-check` 报 profile expired，手机弹「不再可用」。
   到期后重新打开 Sideloadly 签一次即可。
3. **每台设备最多 3 个自签 App。** WDA 占一个名额，测试机上其他自签工具要留意。

Sideloadly 是 exe → 公司机器要 IT 放行一次。**拖给 Sideloadly 的必须是预构建包或
`pack_unsigned.bat` 的产物，并勾选修改 bundle id**；不要手工 zip 官方源码包（见下方故障①）。

## 路线 A：免费 Apple ID

1. `pack_unsigned.bat` → 得到 `wda\WDA-unsigned.ipa`
2. Sideloadly 打开该 ipa，登录 Apple ID，bundle id 改成 config 里的目标值
   （必须以 `.xctrunner` 结尾）
3. 手机上信任证书（设置 → 通用 → VPN 与设备管理）
4. `start_wda.bat` 挂 DDI + 启动 + 验收

## 路线 B：付费账号（$99/年，1 年免续）

### B1. zsign 签名（kit 内置）

需要 `certs\dev.p12`（附密码）+ `certs\dev.mobileprovision`（含本机 UDID），
然后 `sign_wda.bat` 一步出 `wda\WDA.ipa`，再 `start_wda.bat`。
预编译 WDA 包来源：GitHub Releases `appium/WebDriverAgent` 的 **真机** 包
（`WebDriverAgentRunner-Runner.zip`，v16.15.3 实测可下）；npm 包 16.x **只带源码不带
预编译产物**，别从 node_modules 找。

### B2. go-ios 签名（本机已放行的备选）

```bash
ios ui download wda --output=<dir>          # 官方预构建包
ios ui install wda --p12file=<cert.p12> --profile=<profile.mobileprovision> --install
ios sign app --path=<wda.ipa> --p12file=<cert.p12> --profile=<profile.mobileprovision> --install
```

go-ios 会把整条嵌套链（.xctest、framework）签全。也可用 App Store Connect API Key
全自动生成 p12 + 描述文件（见 git 历史；不装新 exe、1 年有效）。

## 启动与验收（两条路线相同）

```bat
:: start_wda.bat 等价于：
pymobiledevice3 mounter auto-mount          :: iOS 17+ 必须挂 DDI
tidevice --udid <UDID> xctest -B <bundleid> -e USB_PORT:8100
curl http://127.0.0.1:8100/status           :: 返回 "state":"success" 即通
```

启动成功输出 `WebDriverAgent start successfully`，那个窗口不能关。
启动后 `iosauto.py wda-check` / `tap` / `type` / `swipe` 全部可用（T2 解锁）。

## 已知故障（别浪费时间重试）

1. **嵌套 bundle 没签名** → WDA 起不了测试会话。用 `check_signature.py <ipa>` 一跑便知；
   go-ios 签名或让 zsign `-f -m` 全量重签可避免，手工 zip + 只签外层的工具必踩。
2. **免费描述文件 7 天过期** → 设备上 App 还在但启动失败
   `Error code: 2, Domain: com.apple.dt.deviceprocesscontrolservice`，手机弹「不再可用」。
   重签即可，或换付费路线。
3. **iOS 17+ 启动即崩** → 包里有内嵌 `XC*.framework`。kit 打包/签名前会自动删；
   手动操作时 `dir /b <app>\Frameworks` 确认没有 `XC*`。
4. **bundle id 找不到** → 启动命令里的 id 少了 `.xctrunner`，或和签出来的真实 id 不一致；
   `pymobiledevice3 apps list` 查实际 id。
5. **xctest 卡住超时报 testmanagerd** → DDI 未挂载，或手机上「开发者 → 启用 UI 自动化」没开。
6. 拿不到报错原文时：`pymobiledevice3 syslog live`，点一下图标，过滤 `amfid` /
   `CodeSign` / `testmanagerd`。

## 续签/维护日常

```bat
python <skill>\scripts\check_signature.py <签名产物.ipa>   # 看 ExpirationDate / days left
python <skill>\scripts\iosauto.py wda-check                 # 直接测能不能跑
```
