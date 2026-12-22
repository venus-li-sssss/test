---
name: com-port-owner
description: 'Use this skill when the user wants to know which process is occupying a COM port on Windows (串口被占用、COM 口被谁占用、谁占了串口、端口被占用、串口打不开、拒绝访问 access denied、释放串口、结束占用进程、handle64、who is using COM port): maps COM 号 to \Device\xxx via the SERIALCOMM registry key and scans handles with Sysinternals handle64 to list the owner process (pid / name / path / command line / start time). Also probes whether a port is free/busy/timeout and can kill the owner after explicit confirmation. Windows only.'
---

# com-port-owner — 查 COM 口被哪个进程占用

一句话：**`python scripts/com_owner.py COM21` → 「谁占着这个串口」**（进程名 / PID / 路径 / 命令行 / 启动时间）。
Windows 没有 API 能直接报「COM 口占用进程」，本 skill 用 **注册表映射 + Sysinternals `handle64` 扫句柄** 解决，全程命令行、不弹 GUI。

## 文件

| 文件 | 说明 |
|---|---|
| `scripts/com_owner.py` | 唯一脚本（纯标准库，需要 Windows + PowerShell） |
| `%LOCALAPPDATA%\com-port-owner\handle64.exe` | Sysinternals `handle64.exe`，**不随仓库分发**；首次运行没有会自动从 `download.sysinternals.com` 下载解压（本机 1 秒下完 747KB）。网络不通时可手动下载解压到该路径，或 `--handle-exe <路径>` 指定 |

## 用法

```bat
:: 在 skill 目录下执行
python scripts\com_owner.py                  :: 快速列出所有 COM 口（注册表 + PnP 友好名），不扫句柄
python scripts\com_owner.py COM21            :: 查该口被谁占（扫句柄，本机实测 ~41 秒）
python scripts\com_owner.py COM21 --json     :: 机器可读 JSON
python scripts\com_owner.py COM21 --probe    :: 再加 CreateFile 探测能不能打开（默认不探）
python scripts\com_owner.py COM21 --kill --yes   :: 结束占用进程（破坏性，先征得用户同意！）
python scripts\com_owner.py --probe          :: 列表时顺便探测每个口（空闲/占用/超时）
python scripts\com_owner.py --all-owners     :: 每个口都扫句柄（每个设备名各扫一遍，非常慢，慎用）
python scripts\com_owner.py --download-handle :: 强制重新下载 handle64.exe
```

常用选项：`--handle-exe 路径`、`--timeout 秒`（handle64 单次超时，默认 600）、`--no-names`（不调 PowerShell，只走 Win32 API）、`--json`。

### 实测输出（2026-12-22 23:15，本机）

```
> python scripts\com_owner.py
COM     设备路径                     名称
----------------------------------------------------------------------
COM17   \Device\VCP0                 USB Serial Port (COM17)
COM18   \Device\BthModem0            蓝牙链接上的标准串行 (COM18)
COM19   \Device\BthModem1            蓝牙链接上的标准串行 (COM19)
COM20   \Device\QCUSB_COM20_6
COM21   \Device\QCUSB_COM21_1        Quectel USB DIAG Port (COM21)
COM24   \Device\QCUSB_COM24_5        Quectel USB AT Port (COM24)
COM25   \Device\QCUSB_COM25_4        Quectel USB MI05 COM Port (COM25)
共 7 个 COM 口。查某个口被谁占：python com_owner.py COMxx

> python scripts\com_owner.py COM21 --probe
[scan] COM21  \Device\QCUSB_COM21_1 ...

==============================================================================
COM21  \Device\QCUSB_COM21_1
名称: Quectel USB DIAG Port (COM21)
占用: CATStudio.exe  pid=21636
  路径  : D:\CATStudio_V3_0_1_76\Exec\CATStudio.exe
  命令行: "D:\CATStudio_V3_0_1_76\Exec\CATStudio.exe"
  启动  : 2026-12-21 14:37:09
(handle64 扫描 41.3s)
探测: BUSY  winerr=170 请求的资源在使用中。
```

`--probe` 的三种状态：`FREE`（能打开）/ `BUSY`（winerr 170、5、32）/ `TIMEOUT`（winerr 121，蓝牙口常见）/ `NOT_FOUND`（winerr 2）。

## 原理（3 步）

1. `HKLM\HARDWARE\DEVICEMAP\SERIALCOMM`：**COM 号 → `\Device\xxx` 设备路径**（如 `COM21 → \Device\QCUSB_COM21_1`）
2. `handle64.exe -accepteula -nobanner -a <设备路径最后一段>`：列出持有该设备句柄的进程 PID（只认输出对象与设备路径完全相等的行）
3. PID → `Get-CimInstance Win32_Process` 拿进程名 / 路径 / 命令行 / 启动时间；拿不到时用 `QueryFullProcessImageNameW` 兜底

全部是只读查询（除 `--kill`）。不写注册表、不改设置、不开浏览器、不弹窗。

## 实测记录与坑（2026-12-22 / 2026-12-21）

- **本机占用实例**：`COM21`（Quectel USB DIAG Port）← `CATStudio.exe` pid 21636（`D:\CATStudio_V3_0_1_76\Exec\CATStudio.exe`）。
  之前（2026-12-21 同一工具链）查出 `COM17`（`\Device\VCP0`）与 `COM25`（`\Device\QCUSB_COM25_4`）← `日志抓取.exe` pid 14260；`COM21` 同为 CATStudio。说明同一套方法可复用。
- **慢**：`handle64 -a` 每次要枚举系统全部句柄，**本机实测约 41 秒**（系统忙时更久）。这就是脚本默认不扫句柄、单口查才扫的原因。`--all-owners` 会 N 倍慢，尽量别用。
- **权限**：普通用户只能看到自己权限范围内的进程；系统 / 其他用户进程占用会看不到（输出会提示「WARN: 当前不是管理员」）。找不全 → 用管理员身份重跑。`handle64` 输出里会看到 `Error opening process ...`，脚本已统计 `denied` 数并提示。
- **COM 号会变 / 设备会重枚举**：本机 23:10 左右 `COM21` 曾短暂从注册表消失、还冒出过 `COM26`（QCUSB 口重枚举）。脚本对找不到的 COM 会重试 ~10 秒；仍找不到会报 FAILED 并列出当前所有口。**不要硬编码 COM 号，每次以实时注册表为准。**
- **蓝牙串口超时不是占用**：`COM18`（`\Device\BthModem0`，蓝牙链接上的标准串行）`CreateFile` 返回 winerr **121**（信号灯超时 / semaphore timeout），`--probe` 判为 `TIMEOUT`，**不代表被占用**。空闲的 `COM19` 返回 `FREE`。
- **`--probe` 是试开**：会用 `CreateFileW(GENERIC_READ|GENERIC_WRITE, share=0)` 真的打开一次端口再关掉，可能扰动目标设备（DTR/RTS 等），**用户没要求验证空闲与否时不要加 `--probe`**，默认只扫句柄。
- **handle64 输出进程名可能是 `????.exe`**（中文名在 OEM 码页下乱码）——别信那串名字，用 PID 反查 `Win32_Process` 才是准的（脚本已自动做）。
- **`Get-PnpDevice` 的坑**：`Status=Unknown` 是历史残留，不许当在线；`-PresentOnly` 才是当前真接着的口。部分 QCUSB 口没有 `FriendlyName`（列表里名称为空，正常）。
- **`--kill`**：走 `taskkill /PID <pid> /F`，是破坏性操作。**必须先跟用户确认要杀哪个进程，再加 `--kill --yes`**；不带 `--yes` 会拒绝执行并只打印「将杀」清单。
- **handle64 EULA**：命令行必须带 `-accepteula`，否则会弹窗/不输出（脚本已带）。
- **注册表读法**：`winreg.EnumValue` 取完会抛 `OSError [WinError 259] 没有可用的数据了`（ERROR_NO_MORE_ITEMS），循环里要 catch 这个 OSError 正常退出，不是错误。
- **自动下载**：`https://download.sysinternals.com/files/Handle.zip` → 解压出 `handle64.exe`。本机下载正常（1 秒）；公司网络不通时手动下同文件放 `%LOCALAPPDATA%\com-port-owner\handle64.exe` 或 `--handle-exe`。

## AI 使用流程（给未来自己）

1. 用户问「COM21 被谁占用 / 串口打不开 / 谁占了串口」→ 跑 `python scripts\com_owner.py COM21`（要 ~40 秒，**提前跟用户说一声要等**）。
2. 用户只问「有哪些口 / 空闲有哪些」→ 跑 `python scripts\com_owner.py`（快，1 秒级）；再接 `--probe` 才探占用（并提醒可能扰动设备）。
3. 扫句柄没找到占用进程：先提示可能是空闲 / 权限不够（非管理员）/ 占用进程属于别的用户；建议管理员重跑或用 `--probe` 验证。
4. 用户要「释放串口 / 杀掉占用」→ 先展示占用进程清单，**等用户明确确认**后再 `--kill --yes`（这是破坏性外部动作）。
5. 结果要贴数字/路径/启动时间（上面的输出原样引用），不要只给结论。
