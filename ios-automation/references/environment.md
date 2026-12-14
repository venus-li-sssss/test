# 环境事实与坑（iOS 自动化 · Windows）

## 设备

- iPhone18,3（t8150 / A19），iOS **26.6**（BuildVersion 23G71）
- UDID `00008150-000205A4367B401C`（SN M29L46KYLH，无 SIM，**无密码锁**）
- 屏幕 **1206×2622**，pointScale 3
- 开发者模式：**已开启**（`ios devmode get` → `DeveloperModeEnabled: true`）
- 已装 App 里与本 skill 相关的：百度 `com.baidu.BaiduMobile` v15.77.0、支付宝 `com.alipay.iphoneclient`

## 主机 / 工具

| 组件 | 位置 / 版本 | 备注 |
|---|---|---|
| go-ios | `%APPDATA%\npm\ios.exe`，v1.3.2 | `C:\Windows\System32\ios` 是 **0 字节空文件**，会干扰 `where ios` |
| pymobiledevice3 | 11.10.1，在 `...\hermes-agent\venv\Lib\site-packages` | 纯 Python；**必须经 `pmd3.py` 启动** |
| Python | 3.11.15（同一 venv） | pip 24.0 |
| Apple 驱动 | iTunes **12.13.0.9（web 版）** + Apple Mobile Device Support 17.0.0.28 | web 版正是 Sideloadly 要求的 |
| wintun.dll | `C:\Windows\System32`，v0.14.1 | 内核态隧道才需要；我们用 userspace 所以用不上 |
| 端点防护 | **Bitdefender Endpoint Security Tools**（活跃）+ 金山毒霸；Windows Defender 服务 **STOPPED** | 见下 |

## 安全策略（本机特有，很重要）

- **新下载的 exe 不能运行**：跑 Sideloadly 安装包直接 `WinError 5 拒绝访问`。属应用白名单类管控。
- **Python 脚本可以跑**（用户确认），已装的 exe（go-ios / python / node）也都能跑。
  → 优先用「已放行的 go-ios + Python」组合，避开装新东西。
- **`taskkill` 被拦**（会被判成「可能终止宿主进程」）。停后台进程用工具自带 stop 命令。
- `MpCmdRun.exe -Scan` 报 `hr=0x80004005`（Defender 已被接管，扫不了）。

## 隧道（iOS 17+ 必需）

```
ios tunnel start --userspace      # 免管理员；不加 --userspace 会要求提权
ios tunnel ls                     # 看 address / rsdPort
ios tunnel stopagent              # 停
ios tunnel stop --udid <UDID>     # 停（不带 --udid 会报 "--udid is required"）
```

- userspace 隧道实测：`fd95:7a9a:96fd::1` / rsdPort 64400 / userspaceTunPort 60106（端口每次会变）。
- go-ios 的隧道与 pymobiledevice3 的隧道可以并存；偶发
  `userspace tunnel transport closed (device disconnected?)` —— 重跑一次命令即可。

## 已修复的两个上游问题（都写在 `scripts/pmd3.py` 里）

1. **xonsh × Windows**：`pymobiledevice3.cli.developer` → `core_device` → `services.crash_reports` →
   `services.afc` → `import xonsh.main` → `xonsh/timings.py` 在**导入期**调 `resource.getrusage`，
   Windows 无此函数 → **所有 `developer ...` 子命令直接崩**。
   修法：补 `resource.getrusage / getrlimit / RUSAGE_*`。
2. **pymobiledevice3 11.10.1 潜在 bug**：
   ```python
   async def select_devices_by_connection_type(connection_type: str, ...):
       return [d for d in await list_devices(...) if d.connection_type == connection_type]
   ```
   调用方用 `connection_type=None` 表示「不筛选」，但 `d.connection_type == None` 恒为 False → 返回 `[]`。
   表现为 `Device not found: usbmux has no device matching udid ...`（出自 `service_connection.py:193`）。
   修法：`None` 视为不筛选。**这个 bug 曾让整条 CoreDevice 通道（截图/启 App/按键）全部不可用。**

## Windows / cmd 的坑

- **`set VAR=x & ...%VAR%` 不生效**：cmd 在整行解析时就展开 `%VAR%`，此时 `set` 还没执行。
  用 `!VAR!`（需 `setlocal enabledelayedexpansion`），或拆成两条命令。
- **`python -c "多行脚本"` 会被 cmd 吃掉**（报 `IndentationError` / `SyntaxError`）。多行逻辑落盘成 `.py` 再执行。
- **中文乱码**：输出是 UTF-8 而控制台按 GBK 解 → 显示成「9鏈?4鏃?」。数据没错，
  先 `chcp 65001` 或改用 `--json`。
- **`view_image` 有 2 MB 上限**：1206×2622 的 PNG 约 7 MB，直接看会报
  `exceeds the 2097152-byte image limit`。用 `iosauto.py shot --width 700` 缩图。

## 相关文件（本机其它位置）

- `C:\Users\venus.li\Documents\WebDriverAgentRunner-Runner.ipa` —— 当前那份**已坏**的 WDA
  （外层签了、内层漏签、免费描述文件 2026-09-15 已过期）。用 `check_signature.py` 可复现诊断。
- 官方预构建 WDA：`ios ui download wda --output=<dir>` →
  `https://deviceboxhq.com/WebDriverAgentRunner-13.2.0.zip`（约 1.1 MB，**天生未签名**，交给 go-ios 签）。
- 会话台账：`workspaces\default\memory\2026-09-24\ios-wda-windows-feasibility.md`
- 完整方案文档：`workspaces\default\ios-automation.md`
