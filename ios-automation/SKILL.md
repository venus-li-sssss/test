---
description: 'Use this skill when automating a real iPhone/iPad from Windows without
  a Mac: iOS App 自动化、元素识别/找元素/断言、点击、输入文字、滑动、截图、读取无障碍元素树、WebDriverAgent/WDA 签名安装、go-ios、pymobiledevice3、iOS
  17+ RemoteXPC 隧道、uiautomator2 的 iOS 等价物。'
name: ios-automation
---

# iOS 自动化（Windows，无 Mac）

在**没有 Mac** 的 Windows 上自动化真实 iPhone。核心事实：**元素识别不需要任何签名**，
点击/输入才需要一份签过名的 WebDriverAgent（WDA）。

> 设备：iPhone18,3（A19）／iOS 26.6（23G71）／USB
> UDID（默认写死在脚本里，可用 `--udid` 覆盖）：`00008150-000205A4367B401C`

## 能力分层（先看这个，决定能不能干活）

| 层 | 能力 | 前提 | 验证状态 |
|---|---|---|---|
| **T1** | 元素树 / 找元素 / 等元素 / 截图 / 应用列表 / 启动 App / 硬件按键 / 设备信息 | 无 —— 免签名、免管理员、免装新 exe | ✅ 2026-09-24 现场实测 |
| **T2** | 点击 / 输入文字 / 滑动 / WDA 元素源 XML / 屏幕尺寸 | 手机上有一个**能跑起来的已签名 WDA** | ⚠️ 命令与参数已从 CLI help 确认，但**未端到端跑通**（WDA 尚未重签成功） |

**T2 为什么非得走 WDA**：iOS 26.6 上 CoreDevice 的触摸注入被系统版本门控 ——
`com.apple.coredevice.feature.startmediastream` 返回
`Remote control requires iOS 27.0 or later on this device.`（code 9021）。
原因是鉴权：`list-connected` 里 `CoreDevice touchscreen`（ServiceID 257）**没有** `Authenticated: true`，
而 `CoreDevice mainScreenButtons`（1026）**有** —— 所以**硬件按键能用、触摸不能用**（键盘同理，同一道闸门）。

推论：**如果以后换了 iOS 27+ 的测试机，CoreDevice HID 的 tap/type/swipe 会直接可用，T2 就不再需要 WDA。**

## 快速路由

| 用户想干什么 | 走哪条 |
|---|---|
| 看屏幕上有什么 / 找元素 / 断言文案 / 等某元素出现 | `scripts/iosauto.py` 的 `tree` / `find` / `wait` |
| 截图留证（可自动缩图给 `view_image` 看） | `scripts/iosauto.py shot out.jpg` |
| 打开某个 App | `scripts/iosauto.py launch <bundleId>` |
| 列已装应用、找 bundleId | `scripts/iosauto.py apps [关键字]` |
| 一次抓全（隧道 + 截图 + 元素树落盘） | 跑批处理 `scripts/snapshot.json` |
| 点 / 输入 / 滑动 | 先 `wda-check`；不可用 → 去 [references/wda-signing.md](references/wda-signing.md)，跑 `scripts/wda-kit/preflight.bat` 后按路线（付费 sign_wda / 免费 pack_unsigned+Sideloadly）部署；可用 → `tap` / `type` / `swipe` |
| 部署/重签 WDA（双路线） | `scripts/wda-kit/`：改 `config.bat` → `preflight.bat` → 按路线签 → `start_wda.bat` 验收 |
| 诊断「签名为什么坏」 | `scripts/check_signature.py <xxx.ipa 或 xxx.app>` |
| 封存/排查环境问题 | [references/environment.md](references/environment.md) |

## 环境前置

- **go-ios**：`ios` CLI（真实位置 `%APPDATA%\npm\ios.exe`）。
  注意 `C:\Windows\System32\ios` 是个 **0 字节空文件**，会干扰 `where ios`。
- **pymobiledevice3**：纯 Python，已装在 hermes-agent 的 venv 里；**必须经 `scripts/pmd3.py` 启动**
  （直接跑 CLI 会因 Windows 缺 `resource.getrusage` 而崩）。
- **隧道**：`iosauto.py tunnel up` —— 内部是 `ios tunnel start --userspace`，**免管理员**。
  不加 `--userspace` 会要求提权（`this program needs elevated privileges`）。
  清理用 `iosauto.py tunnel down`。
- **不要**用 `taskkill`（本机安全策略会拦）；停隧道用 `ios tunnel stopagent`。

## Execution

本 skill 自带批处理 `scripts/snapshot.json`：建隧道 → 截图 → 抓元素树 → 落盘。

**用 `file_path` 调用，不要自己拼 `actions`。** `run_tool_batch` 只接受绝对路径，
用你读到本 SKILL.md 时看到的绝对目录拼出完整路径：

```
run_tool_batch(
  file_path="<本 skill 目录>/scripts/snapshot.json",
  args={
    "skill_dir": "<本 skill 目录>",
    "udid": "00008150-000205A4367B401C",
    "out_dir": "C:\\Users\\venus.li\\.qwenpaw\\workspaces\\default\\ios_skill_test",
    "width": "700",
    "limit": "300"
  }
)
```

### Batch Parameters

- `skill_dir`：本 skill 的绝对目录，用来定位 `scripts/iosauto.py`。务必传真实绝对路径。
- `udid`：目标设备。默认 `00008150-000205A4367B401C`；换测试机时改这里。
- `out_dir`：产物目录（`screen.jpg` + `elements.json`）。**必须已存在**，建议绝对路径。
- `width`：截图缩放宽度，默认 `700`。`view_image` 有 2 MB 上限，原图 1206×2622 约 7 MB **看不了**，
  所以默认缩到 700。要原图传 `0`。
- `limit`：元素数量上限，默认 `300`。元素很多时调小可加速。

### Batch failure handling

1. 先确认 5 个参数都传了真实值（别传 `args={}`）；按报错修参数重试。
2. 仍失败 → 改用内联 `actions` 重跑一次。
3. 再失败 → 按下面「Step-by-step reference」手工执行。
4. 事后对用户说：「批处理没跑通，我手工完成了；要不要我把这个 skill 的批处理脚本修一下？」

### Step-by-step reference

1. **建隧道** —— `python <skill>/scripts/iosauto.py tunnel up`
   （幂等：已经在跑就直接复用，不会叠进程）
2. **截图** —— `... shot <out_dir>/screen.jpg --width 700`
   底层走 `pmd3.py developer core-device screen-capture screenshot`；pymobiledevice3 自己处理 DDI 挂载，实测可用。
3. **抓元素树** —— `... tree --limit 300 --json`
   底层连 `com.apple.accessibility.axAuditDaemon.remoteserver`（Accessibility Inspector 的审计守护进程）。
   ⚠️ 它靠「移动检查器焦点」逐元素遍历，会在设备上**真的移动无障碍焦点**；不改页面，只改焦点。
4. **落盘** —— 把第 3 步的 stdout 写进 `<out_dir>/elements.json`

## 常用命令

```bat
rem 设备 + 屏幕 + 隧道一览
python <skill>\scripts\iosauto.py info

rem 元素树（人读 / 机读）
python <skill>\scripts\iosauto.py tree
python <skill>\scripts\iosauto.py tree --json

rem 找元素 / 等元素出现（找不到返回码 1，超时返回码 2，方便做断言）
python <skill>\scripts\iosauto.py find 蓝牙
python <skill>\scripts\iosauto.py wait 登录成功 --timeout 30

rem 截图（--width 0 = 原图）
python <skill>\scripts\iosauto.py shot D:\tmp\screen.jpg

rem 应用
python <skill>\scripts\iosauto.py apps baidu
python <skill>\scripts\iosauto.py launch com.baidu.BaiduMobile

rem 硬件按键（免签名、可独立使用）
python <skill>\scripts\iosauto.py button home press
python <skill>\scripts\iosauto.py button lock press

rem 签名体检 / WDA 体检 / T2 动作
python <skill>\scripts\check_signature.py "C:\path\xxx.ipa"
python <skill>\scripts\iosauto.py wda-check
python <skill>\scripts\iosauto.py wda-start
python <skill>\scripts\iosauto.py tap 40048 25820
python <skill>\scripts\iosauto.py type "360"
python <skill>\scripts\iosauto.py swipe --from-x 0 --from-y 60000 --to-x 0 --to-y 20000
```

### T1 元素树的字段

```json
{"caption": "蓝牙、关闭, 按钮, 静态文本",
 "platform_identifier": "E61F000080D178E40A0000004C00000000000000",
 "spoken_description": "蓝牙、关闭, 按钮, 静态文本"}
```

| 字段 | 含义 | Android 类比 |
|---|---|---|
| `caption` | 无障碍标签，**自带角色与状态**（如「蓝牙、关闭, 按钮」「推荐, 按钮, 已选择」） | `text` / `content-desc` |
| `spoken_description` | VoiceOver 朗读文本 | — |
| `platform_identifier` | 十六进制元素标识；同一次前台会话内稳定，**跨会话/跨页面不保证稳定** | `resource-id` |

**定位建议：优先用 `caption` 做子串匹配**（中文文案很好用）。`platform_identifier` 只适合在同一次
前台会话内做二次定位，别把它当长期 ID 存起来。

### T2 坐标换算（只有 iOS 27+ 的 CoreDevice HID 才需要）

WDA 路径按**像素**给坐标；若将来用 CoreDevice HID，则要归一化到 0..65535：

```
hid_x = round(px_x * 65535 / 1206)
hid_y = round(py_y * 65535 / 2622)
```

`iosauto.py info` 会直接把这条公式按当前机型打出来。

## 两个必踩的坑

1. **cmd 里中文会乱码**（UTF-8 被按 GBK 解读的显示问题）。**数据本身是对的** —— `find 设置` 能正确匹配就是证明。
   要看得舒服：先 `chcp 65001`，或者直接用 `--json`。
2. **`ios tunnel` / `ios launch` 的输出混着 go-ios 的 JSON 日志行**（形如 `{"time":...,"level":"INFO"...}`）。
   脚本里已用 `json_array_line()` 取真正的 JSON 数组那行；自己手敲命令时注意别把日志行当成结果。

## 已知边界（别浪费时间重试）

- ❌ **AX `performAction`（`AXAction-2010` Activate）点击无效**：命令发送成功、设备无反应。
  在主屏、设置、百度里都试过。源码注释说需目标进程带 `task_for_pid-allow`，属权限门控。
- ❌ **DVT instruments 里没有任何输入服务**（只有 screenshot / process_control / notifications /
  sysmontap / graphics / location_simulation …）；`dvt/testmanaged` 是 XCUITest 路线，需签名测试包。
- ❌ **`deviceElement:valueForAttribute:`（想读元素 frame/坐标）会把 DTX 通道打崩**。
  所以**元素树拿不到坐标**；T2 的点击坐标要另想办法（截图量、或让被测 App 暴露可预测布局）。
- ⚠️ **系统弹窗能被元素树读到，但里面的按钮点不掉**（同上，无触摸）——
  连「App 证书过期」这种弹窗也只能请用户手点一下。

## T2 门槛：WDA 签名

这是唯一挡住「点击/输入」的东西，完整打法见 [references/wda-signing.md](references/wda-signing.md)。

速览：**不需要 Mac**，一键工具包在 `scripts/wda-kit/`（`config.bat` 是唯一配置源）：

1. `preflight.bat` 体检（工具/设备/包结构/**签名路线判断**）
2. 路线判断：有 `certs\dev.p12`+描述文件 → 付费路线 `sign_wda.bat`（zsign）；
   没有 → 免费路线 `pack_unsigned.bat` 出未签名 ipa + Sideloadly 用 Apple ID 现场签。
   证书项是路线判断不是失败项，两条路线都要支持。
3. `start_wda.bat` 挂 DDI + 启动 + `curl 127.0.0.1:8100/status` 验收。

免费路线三条硬约束（写进测试方案前置条件）：**设备必须联网**（iOS 16+ 签名在线校验）、
**7 天有效期**（Sideloadly 自动重签需 PC 常开+设备在线）、**每设备最多 3 个自签 App**。
付费与免费签出的 WDA 功能无差别，都能被 `tidevice xctest` 拉起。

**Execution reminder**：要抓屏幕状态就直接
`run_tool_batch(file_path="<本 skill 目录>/scripts/snapshot.json", args={...})`，
不用手写每一步。只有批处理失败时才走上面的回退流程。

## 实战经验（UI 自动化通用：容错/判定/日志）

- **点击必须校验效果**：点完等界面变化（转圈/换页/状态变化），没生效就重新读 source、重新定位再点（默认 3 次，可换命中点：文字中心/父容器/元素可点击点）；目标已消失说明页面已变，不算失败。
- **加载中不盲点**：页面转圈/加载时先等待稳定；手机慢时关键状态超时给足 30–60s，但超时要能恢复；点配对后不要急着按 BACK/重启 App，不急于打断 App 自己的跳转，等待仍无进展才重启兜底并打印原因+当前页面。
- **弹窗与异常界面**：系统弹窗/App 自定义弹窗统一处理，未知弹窗先取消；出现「蓝牙已断开 + 重新连接」这类异常弹窗即记真实设备失败（本轮必判 FAIL），仍点重新连接让流程继续。
- **判定看真实结果 + 多源校验**：页面文字出现「成功/已开启」不等于成功；配对只认「已连接」，「未连接」≠成功；出现「匹配不成功/配对失败」立即判本轮 FAIL；按「我的设备 / 其他设备」分组判断；场景不同预期不同（保留配对 vs 取消配对后重新配对）。
- **异常隔离与恢复**：单步/单轮 try/except/finally 隔离，异常记类型+堆栈+页面 source/截图、保存结果、关资源后继续；长稳默认只有 Ctrl+C 退出。恢复分层：轻量重试 → 页面恢复（重开/重载/重启 App）→ 环境恢复（重建 WDA session/隧道/端口转发），带冷却和上限，恢复后回到基线状态。WDA/session 掉线原地等待恢复，不记 FAIL、不重跑整轮。
- **阶段标记日志**：日志统一用业务阶段前缀 `[前置检查]`/`[导航]`/`[关闭感应解锁]`/`[取消配对]`/`[开启感应解锁]`/`[配对]`/`[等已开启]`/`[弹窗]`/`[恢复]` 等，一眼知道 App 在哪步、脚本在干嘛；动作前记意图、失败记原因和重试次数、成功记关键结果，失败附当前页面摘要/截图；Android/iOS/Web 用同一套阶段词便于 grep。
- **蓝牙地址辨识**：手机经典蓝牙 MAC ≠ BLE 随机/解析地址；HCI/空口地址为小端字节序，展示要反转；先拿已知设备 MAC 校验字节序；ECU 的经典名称+MAC 与 BLE 广播名+地址分开记录。
- **长稳压测**：勿同开两个压测窗口；自动锁定=永不/允许配件连接/关低电量；ADB/WDA/WebDriver/浏览器掉线等待重连，不算产品失败；流程/脚本异常单独统计、不计入成功率。
