# 导航目录快照（2026-12-31）

> 静态快照，仅供快速了解全貌。**实时状态以 `python scripts/nav.py <关键词>` 为准**；写入（增删改）前用 `cat list` / `link list` 取 id。
> 图例：✅ 已有 GitHub skill 可自动化；🔗 仅链接（文档/系统，无 skill）；🚧 占位/未实现。

## 测试环境搭建（17 条）

| 入口 | 状态 | 关联 skill / 说明 |
|---|---|---|
| Outlook邮箱 | ✅ | https://github.com/venus-li-sssss/test/tree/main/msgraph-delegated-setup -- 读写 Outlook 邮件：设备码登录+令牌自动续期、新建/回复草稿（不发送）、收件箱搜索、多文件夹监控、日历 |
| Aboot烧录 | ✅ | https://github.com/venus-li-sssss/test/tree/main/flash-tools -- 烧录 CLI：Aboot/FreqChip/QFIL/QFlash 进下载模式与静默烧录<br>https://github.com/venus-li-sssss/test/tree/main/feishu-software-download -- 经「飞书云盘」：按关键词搜飞书云盘并下载文件（免扫码）；也能读 wiki/云文档正文<br>https://quectel.feishu.cn/drive/folder/Yad7fK4qDl71mjdGMIAcgTHTn7f?from=space_personal_filelist -- 资源·Aboot 烧录工具与版本包（与卡片地址同一目录，AI 可直接用这个 URL 定位） |
| FreqChip烧录 | ✅ | https://github.com/venus-li-sssss/test/tree/main/flash-tools -- 烧录 CLI：Aboot/FreqChip/QFIL/QFlash 进下载模式与静默烧录<br>https://github.com/venus-li-sssss/test/tree/main/feishu-software-download -- 经「飞书云盘」：按关键词搜飞书云盘并下载文件（免扫码）；也能读 wiki/云文档正文<br>https://quectel.feishu.cn/drive/folder/X1tPf4dHBlqq08d4QBwcQBVjnXf?from=space_personal_filelist -- 资源·FreqChip 烧录工具（FR801XH/FR30XX/FR508X）与固件（与卡片地址同一目录） |
| Jlink烧录 | ✅ | https://github.com/venus-li-sssss/test/tree/main/%E6%97%A5%E5%BF%97%E6%8A%93%E5%8F%96 -- 串口 / J-Link RTT / RTK 差分日志抓取，输出带 ms 时间戳 .log + summary |
| QFLASH烧录 | ✅ | https://github.com/venus-li-sssss/test/tree/main/qflash -- QFlash 烧录（QCMM/firehose）+ 内置 STM32/Unisoc/Rockchip CLI<br>https://github.com/venus-li-sssss/test/tree/main/flash-tools -- 烧录 CLI：Aboot/FreqChip/QFIL/QFlash 进下载模式与静默烧录<br>https://github.com/venus-li-sssss/test/tree/main/feishu-software-download -- 经「飞书云盘」：按关键词搜飞书云盘并下载文件（免扫码）；也能读 wiki/云文档正文<br>https://quectel.feishu.cn/drive/folder/VDGtf5XA8l7pnCdHjmBcjR5Anbf?from=space_personal_filelist -- 资源·QFlash 安装包（QFlash_V7.5/V8.1）（与卡片地址同一目录） |
| QFIL烧录 | ✅ | https://github.com/venus-li-sssss/test/tree/main/flash-tools -- 烧录 CLI：Aboot/FreqChip/QFIL/QFlash 进下载模式与静默烧录<br>https://github.com/venus-li-sssss/test/tree/main/qflash -- QFlash 烧录（QCMM/firehose）+ 内置 STM32/Unisoc/Rockchip CLI<br>https://github.com/venus-li-sssss/test/tree/main/feishu-software-download -- 经「飞书云盘」：按关键词搜飞书云盘并下载文件（免扫码）；也能读 wiki/云文档正文<br>https://quectel.feishu.cn/drive/folder/Ag16fe9JElm7fmdQ6AacxvF2nTh?from=space_personal_filelist -- 资源·QFIL/QPST 安装包（与卡片地址同一目录） |
| CAN日志抓取 | ✅ | https://github.com/venus-li-sssss/test/tree/main/%E6%97%A5%E5%BF%97%E6%8A%93%E5%8F%96 -- 串口 / J-Link RTT / RTK 差分日志抓取，输出带 ms 时间戳 .log + summary |
| 日志抓取 | ✅ | https://github.com/venus-li-sssss/test/tree/main/%E6%97%A5%E5%BF%97%E6%8A%93%E5%8F%96 -- 串口 / J-Link RTT / CAN(ZLG) / RTK 差分日志抓取，输出带 ms 时间戳 .log + summary<br>https://github.com/venus-li-sssss/test/tree/main/feishu-software-download -- 经「飞书云盘」：按关键词搜飞书云盘并下载文件（免扫码）；也能读 wiki/云文档正文<br>https://quectel.feishu.cn/drive/folder/Dh9WfeMqqlw99adyXMJclf9Mngg -- 资源·日志抓取 v3.12 云盘目录：日志抓取.exe / 串口日志抓取.exe(旧名同版本) / README / 源码 / zlgcan.zip(解压到 exe 同级=开 CAN)；exe 只能放 C 盘运行 |
| 做升级包 | ✅ | https://github.com/venus-li-sssss/test/tree/main/%E5%81%9A%E5%8C%85 -- FOTA 升级包制作：全量包/差分包/最小系统包，config 自动生成 + 产物自检<br>https://github.com/venus-li-sssss/test/tree/main/feishu-software-download -- 经「飞书云盘」：按关键词搜飞书云盘并下载文件（免扫码）；也能读 wiki/云文档正文<br>https://quectel.feishu.cn/drive/folder/HVQwfjtCGlXh85dBLhmcIPtWnBf -- 资源·做包工具与官方文档：adiff.exe / FBFMake_CF_V1.6-150.exe / config 与 config_app 模板 / fbfmake*.bat / 说明 PDF，缺工具从这里下（工具只能放纯 ASCII 路径） |
| CATstudio日志抓取 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-software-download -- 经「飞书云盘」：按关键词搜飞书云盘并下载文件（免扫码）：取 CATStudio_V3_0_1_76.7z / CATStudio安装说明.txt<br>https://github.com/venus-li-sssss/test/tree/main/qdm562-project -- QDM562 认口知识：Quectel USB DIAG Port（COM31）就是 CATStudio 抓 CAT LOG 的口<br>https://quectel.feishu.cn/drive/folder/AsBPfhqgDl0KlCdwviVcL78Wnog -- 资源·抓取模组日志云盘目录：CATStudio_V3_0_1_76.7z（展讯/ASR 上位机，含 vcredist_x86.exe）/ CATStudio安装说明.txt / QWinLog_V2.3(1).zip（高通） |
| 抓取模组日志 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-software-download -- 经「飞书云盘」：按关键词搜飞书云盘并下载文件（免扫码）；也能读 wiki/云文档正文<br>https://quectel.feishu.cn/drive/folder/AsBPfhqgDl0KlCdwviVcL78Wnog -- 资源·抓取模组日志云盘目录：QWinLog_V2.3(1).zip（高通）/ CATStudio_V3_0_1_76.7z（展讯/ASR，见「CATstudio日志抓取」）/ CATStudio安装说明.txt |
| iOS真机自动化（WDA部署） | ✅ | https://github.com/venus-li-sssss/test/tree/main/ios-automation -- iOS真机自动化 skill：T1元素树/找元素/截图/应用列表（免签名，iOS26.6实测可跑）；T2点击输入需WDA，双路线部署：免费 pack_unsigned+Sideloadly / 付费 zsign；wda-kit一键工具包（config/preflight/pack/sign/start）<br>https://quectel.feishu.cn/drive/folder/E6WsfzLnLl8iVqd6uXlcq3msngg -- 资源·iOS自动化工具云盘：Sideloadly_v0.80.0_installer.exe / WebDriverAgentRunner-Runner.zip(v16.15.3真机包,已验无XC框架) / zsign-windows-x64.zip(v1.1.3) / WDA-Windows部署指南.md |
| 脚本工装 | ✅ | https://github.com/venus-li-sssss/test/tree/main/script-rig -- 脚本工装：exe 用法 + 脚本清单多维表格字段/加行写法 + 已知限制 + 重编方法<br>https://quectel.feishu.cn/drive/folder/QpPofLqiBlhRrVdFypkcpzjPnGg -- 资源·脚本工装 v1.0.1 云盘目录：脚本工装.exe / README / 多维表格需求 / 清单模板 / manifest 示例 / 源码 zip<br>https://quectel.feishu.cn/base/Gd5gbi8emaPI6RsqVh8c3f3Bnzf?table=tbl8jDsEGPIsPbLX -- 资源·脚本清单多维表格（平台脚本条目，可直接点开看/改） |
| Android真机自动化（ADB/uiautomator） | ✅ | https://github.com/venus-li-sssss/test/tree/main/android-automation -- Android 真机自动化 skill：ADB/uiautomator 定位点击、点击重试与容错、状态判定防假通过、异常隔离与恢复、阶段标记日志、真机稳定性 |
| 安卓蓝牙HCI抓包（btsnoop） | ✅ | https://github.com/venus-li-sssss/test/tree/main/android-hci-capture -- 安卓 HCI（btsnoop）抓取：status/pull/watch/bugreport/info + btsnoop 格式解析与离线自检（非 root 可用） |
| DUMP 日志导出（QDM562） | ✅ | https://github.com/venus-li-sssss/test/tree/main/dump-log-export -- DUMP 导出指定脚本：先起 ymodem_recv.py（--com Dump 口 --output 目录），再 AT 发 AT+QDUMPCFG=0,0/=2,0/AT+LOG=19,1；只认 Dump Debug Port；实测 18 bin/4.6MB，主镜像 com_DDR_RW.bin 3,930,112B；传输中禁 kill/发 CAN；结尾掉 USB 正常，不枚举需物理重插 |
| 亿赛通脚本加密（别去解密） | 🔗 | 公司 IT 统一部署的亿赛通 E-SafeNet（DLP）加密规则（2026-12-29 用户确认）：下载的脚本/文件不会被改（保持明文）；但下载后只要修改任意内容（编辑保存），文件就会被自动加密——文本读取乱码、文件头非源码字节，Python 报 source code string cannot contain null bytes；但加密后实际仍能正常运行。无密钥解不了，别尝试解密、别反复 pip 重装或换目录重试，纯浪费时间。做法：① 官方脚本下载后别改它，直接用原始明文；要改逻辑就复制一份另改（改完加密也能跑）；② pip 装到 site-packages 的依赖属于新落盘文件会被加密，临时依赖改用 curl.exe 下明文 wheel 到 %TEMP% + PYTHONPATH（实测 %TEMP%\pyserial_plain 后 import serial 正常）；③ 长期要用的工具找 IT 加白名单；④ Markdown skill 一般仍是明文。 |

## 测试相关（21 条）

| 入口 | 状态 | 关联 skill / 说明 |
|---|---|---|
| 日志分析-skill | ✅ | https://github.com/venus-li-sssss/test/tree/main/log-analysis -- 日志分析：每轮汇总/突变点/正常异常对比 + 脚本→CDC→CAT→HCI→空口分层递进定位（含 QDM562 蓝牙案例） |
| 测试用例生成 | ✅ | https://github.com/venus-li-sssss/test/tree/main/test-generation-api -- 输入需求文档/协议表 → 分模块建任务、轮询取用例；导出用例 Excel（12 列产测模板，与网页下载一致）+ 测试框架 .xmind 模块结构。token 已内置在脚本 BUILTIN_TOKEN 里，开箱即用、无需配置 |
| JIRA系统 | ✅ | https://github.com/venus-li-sssss/test/tree/main/jira-data-access -- JQL 查询、建单、改单、传附件（默认只看 ST-BUG 且未关闭） |
| 内部报告生成 | ✅ | https://github.com/venus-li-sssss/test/tree/main/%E7%89%88%E6%9C%AC%E7%B3%BB%E7%BB%9F%E6%B5%8B%E8%AF%95%E6%8A%A5%E5%91%8A%E7%94%9F%E6%88%90 -- 输入用例+JIRA+压力+路测数据 → 输出系统测试报告 docx/xlsx<br>https://github.com/venus-li-sssss/test/tree/main/%E8%B7%AF%E6%B5%8B%E5%85%A8%E6%B5%81%E7%A8%8B -- 输入设备/高精度 NMEA → 轨迹对比 KML + 截图 + CEP 表 + 路测报告<br>https://github.com/venus-li-sssss/test/tree/main/changelist2xlsx -- 修改点系统导入/导出、自动新增测试用例<br>https://github.com/venus-li-sssss/test/tree/main/jira-data-access -- JQL 查询、建单、改单、传附件（默认只看 ST-BUG 且未关闭）<br>https://github.com/venus-li-sssss/test/tree/main/%E5%86%85%E9%83%A8%E6%8A%A5%E5%91%8A%E8%BD%AC%E9%82%AE%E4%BB%B6%E8%8D%89%E7%A8%BF -- 经「内部报告转邮件草稿」：报告→邮件草稿：拿上一版邮件 HTML 改造、建 reply-all、传附件、回读校验 |
| 内部报告转邮件草稿 | ✅ | https://github.com/venus-li-sssss/test/tree/main/%E5%86%85%E9%83%A8%E6%8A%A5%E5%91%8A%E8%BD%AC%E9%82%AE%E4%BB%B6%E8%8D%89%E7%A8%BF -- 报告→邮件草稿：拿上一版邮件 HTML 改造、建 reply-all、传附件、回读校验 |
| 对外报告-skill | ✅ | https://github.com/venus-li-sssss/test/tree/main/%E5%AF%B9%E5%A4%96%E6%8A%A5%E5%91%8A -- 由内部报告或测试用例生成对外报告 |
| 修改点系统 | ✅ | https://github.com/venus-li-sssss/test/tree/main/changelist2xlsx -- 修改点系统导入/导出、自动新增测试用例 |
| 送测邮件→修改点→建用例 | ✅ | https://github.com/venus-li-sssss/test/tree/main/%E9%80%81%E6%B5%8B%E9%82%AE%E4%BB%B6%E5%88%B0%E4%BF%AE%E6%94%B9%E7%82%B9 -- 流程编排：邮件→SMOD修改点→用例→报告一站式（sendtest_flow.py，默认 dry-run）<br>https://github.com/venus-li-sssss/test/tree/main/changelist2xlsx -- 修改点导入/建用例/导报告的执行层（smod_changelist_import.py）<br>https://github.com/venus-li-sssss/test/tree/main/msgraph-delegated-setup -- 读送测邮件、取正文与附件（MS Graph 委托登录） |
| FCT自动化测试 | ✅ | https://github.com/venus-li-sssss/test/tree/main/pressure-test/pressure-test-fct -- FCT 自动化测试流程：实机跑批、写完还原(--write-restore)、结果核对与归档（archive_results.py） |
| 版本自动化测试 | ✅ | https://github.com/venus-li-sssss/test/tree/main/pressure-test/pressure-test-release -- 版本自动化测试流程：版本目录规范、六步流程、报告命名、与 FCT/报告/修改点 skill 的边界<br>https://github.com/venus-li-sssss/test/tree/main/pressure-test/pressure-test-pytest -- 用例集 → pytest 伪脚本工程：用例层只打印用例文字、基础类经 uid 注册表解耦，支持 --group-by scene 按环境场景切分 + allure 报告<br>https://github.com/venus-li-sssss/test/tree/main/%E7%89%88%E6%9C%AC%E7%B3%BB%E7%BB%9F%E6%B5%8B%E8%AF%95%E6%8A%A5%E5%91%8A%E7%94%9F%E6%88%90 -- 流程末端：用例+JIRA+压力+路测数据 → 系统测试报告 docx/xlsx（可推送妙搭报告平台） |
| Windows桌面自动化 | ✅ | https://github.com/venus-li-sssss/test/tree/main/windows-uiautomation -- Windows桌面UIA自动化：控件dump/状态判定/点击重试/独占串口交接，附可复用脚本 |
| 压力脚本编写 | ✅ | https://github.com/venus-li-sssss/test/tree/main/pressure-test -- 压测脚本总入口：基础类→超类→流程→主循环 四层架构 + 子技能路由表<br>https://github.com/venus-li-sssss/test/tree/main/pressure-test/pressure-test-generator -- 生成脚本骨架与 device.yaml（generate_script.py / generate_yaml.py）<br>https://github.com/venus-li-sssss/test/tree/main/pressure-test/pressure-test-framework -- 超类组合、流程模板、主循环、ReTry、统计与状态码口径<br>https://github.com/venus-li-sssss/test/tree/main/pressure-test/pressure-test-uiautomator -- Android APP UI 压测（uiautomator2 相对定位、组合指令、retry）<br>https://github.com/venus-li-sssss/test/tree/main/pressure-test/pressure-test-webui -- Web UI 压测（Selenium/Playwright 多定位策略、截图取证）<br>https://quectel.feishu.cn/drive/folder/I8qnfDCJilWIdhdesFYcM4gMnlf -- 经「压测脚本网盘」：资源·压测脚本云盘根目录。找脚本路径=产品线(Tracker/两轮车/CPE-MIFI/Aiot) → 项目(QDM562/QDC538/…) → 脚本类型目录(<项目>_<分支>_<功能>，如 QDM562_主分支_上位机升级压测)。每个脚本目录里固定有四样：脚本.py、device.yaml、功能脚本索引.md、测试环境搭建.md(可选)<br>https://github.com/venus-li-sssss/test/tree/main/feishu-software-download -- 经「压测脚本网盘」：经「飞书云盘」：按关键词搜/下文件，也可 tree --folder <token> 按目录列表定位脚本目录（免扫码）<br>https://github.com/venus-li-sssss/test/tree/main/pressure-test -- 经「压测脚本网盘」：没有现成脚本时，用它生成压测脚本骨架（开关机/找网/继电器等） |
| 基类编写 | ✅ | https://github.com/venus-li-sssss/test/tree/main/pressure-test/pressure-test-bases -- 基础类模板：Serial / CAN(ZLG) / CMD 窗口 / AT / Jlink-RTT / Relay / File / Platform API + 超类组合示例 + 日志规范<br>https://github.com/venus-li-sssss/test/tree/main/super-client -- 组合模式超类：平台客户端 cookie/token 管理、自动续期、接口超时重试<br>https://github.com/venus-li-sssss/test/tree/main/api-class-generator -- HAR/接口文档 → Python API 类（requests + session），平台类底座<br>https://github.com/venus-li-sssss/test/tree/main/account-login-skill -- 账号登录型类的写法：凭证不进仓库、自动续期、MFA 处理<br>https://github.com/venus-li-sssss/test/tree/main/pressure-test/pressure-test-bases -- 资源·基础类模板目录本身：模板代码块 + 超类组合 + 注意事项（AI 常漏看卡片 url 就是目录，故再留一条） |
| 独立窗口跑脚本 | ✅ | https://github.com/venus-li-sssss/test/tree/main/console-run -- explorer.exe 拉起 bat（父进程=explorer，不被宿主回收、Ctrl+C 像人工）+ console_tee 落日志 + 结束停在 pause（bat 骨架与踩坑见 SKILL.md）<br>https://github.com/venus-li-sssss/test/tree/main/console-run -- 同目录资源：console_tee.py / enumwin.ps1 / soak_watchdog.py（重启改用 explorer 拉起）；旧 console_run.py 已停用仅供备查 |
| 半自动人工卡点 | ✅ | https://github.com/venus-li-sssss/test/tree/main/human-gate -- human_gate.py：大纲+一步一屏 / action·verdict·precheck / 前置 F / 转人工 M / jsonl 留痕；必须在 explorer 拉起的窗口里跑，否则 no_tty（exit 6）<br>https://github.com/venus-li-sssss/test/tree/main/human-gate -- 同目录资源：human_gate.py / demo_human_gate.py + SKILL.md（界面示例、CONOUT$ 绕过 pytest 捕获、no_tty 坑）；窗口起法见 console-run |
| 全盘搜文件（Everything） | ✅ | https://github.com/venus-li-sssss/test/tree/main/everything-search -- Everything 全盘秒搜：es.exe IPC 结构化 JSON 输出、语法速查、es.exe 自动下载、索引服务自动拉起、selftest 20 条回归<br>https://quectel.feishu.cn/drive/folder/R2rMfvsJsliMnbdSdEVcC6Qqnyc -- 资源·Everything 安装包目录（基础软件存放/everything）：Everything.7z 绿色便携版 1.4.1.1017 + es.exe 官方命令行客户端 |
| COM口占用查询 | ✅ | https://github.com/venus-li-sssss/test/tree/main/com-port-owner -- 查 COM 口被哪个进程占用：注册表 SERIALCOMM 映射 + handle64 扫句柄，列出占用进程 pid/路径/命令行；--probe 探空闲/占用、--kill 释放 |
| 按脚本抓日志 | ✅ | https://github.com/venus-li-sssss/test/tree/main/script-log-grab -- 按脚本日志错误轮次/事件/时间段抓日志分包：grab_logs.py --fail/--rounds/--event/--since --until；CAT同盘硬链接、CDC/DEBUG/截图按时间窗自动匹配<br>https://github.com/venus-li-sssss/test/tree/main/script-log-grab -- 资源·同目录：scripts/grab_logs.py（主脚本）+ SKILL.md（用法、输出结构与踩坑） |
| BTT/CAT LOG 日志分析 | ✅ | https://github.com/venus-li-sssss/test/tree/main/log-analysis -- 日志分析：分层递进（脚本→CDC→CAT→HCI→空口）+ BTT/CAT LOG 解析经验（CATStudio 需 KERNEL_MDB.txt；.btt 用 Ellisys） |
| CAT日志解析 | ✅ | https://github.com/venus-li-sssss/test/tree/main/cat-log-parse -- CAT 日志解析：catlog.py（validate / stats / volume / texts / timeline / grep / dump） + report.py 一步出 Excel 与 HTML 看板；含 .icl/.ild 二进制结构与 MDB 能力边界文档<br>https://github.com/venus-li-sssss/test/tree/main/cat-log-parse -- 资源·同目录：scripts/catlog.py 解析器、scripts/report.py 报告生成、references/icl-format.md 二进制格式规范、references/mdb-notes.md MDB 分段与边界 |
| BTT空口日志解析 | ✅ | https://github.com/venus-li-sssss/test/tree/main/btt-parse -- 空口 .btt 解析：bttlog.py（info / sec / devices / inc）逐秒包数、广播设备排行、0 包秒与低谷判读；全文件 AA 锚点扫描、64 位时间戳；含 .btt 记录结构规范与已确认死路清单<br>https://github.com/venus-li-sssss/test/tree/main/btt-parse -- 资源·同目录：scripts/bttlog.py 解析器、references/btt-format.md 二进制格式（记录头 flag 0/1/2 变体、AA 锚点 s=AA-25、时间戳 u64@+5/65536、AD 起点自适应、2026-12-27 漏扫事故记录） |

## 项目信息（4 条）

| 入口 | 状态 | 关联 skill / 说明 |
|---|---|---|
| QDM562 项目知识 | ✅ | https://github.com/venus-li-sssss/test/tree/main/flash-tools -- 烧录执行层：aboot/adownload 命令与「客户信息区 customer_fs/ext_flash 不烧」规则（references/aboot-flash.md）<br>https://github.com/venus-li-sssss/test/tree/main/qdm562-project -- QDM562 项目知识：认串口、DUMP 三连配置与 YMODEM 导出（§1.2，含只用 dump-log-export/DLP/pyserial/物理重插）、上位机升级压测、GNSS Build19128/27526、抓日志判活、免锁屏与踩坑清单<br>https://github.com/venus-li-sssss/test/tree/main/dump-log-export -- DUMP 日志导出唯一指定脚本（YMODEM 接收端，run_tool_batch 加载 dump_log.json 或 python ymodem_recv.py）：自动认 Dump Debug Port、一键收全部 bin；先起接收再 AT 三连；约 15 个 bin/4.6MB；传输中勿 kill/发 CAN（无续传），结尾掉 USB/err31 不影响已收文件，整机不枚举需物理拔插重收 |
| QDM559 项目知识 | ✅ | https://github.com/venus-li-sssss/test/tree/main/qdm559-project -- QDM559 项目知识：RTT 抓取（芯片 STM32G0B0CE / 4000kHz / 通道 0）与 0 字节排查、启动日志逐字段版本口径、JFlash 工程与 hex/bin/_ota 三种包、boot 被整片擦除后的恢复、日志上报压测 QDM551 残留清单、九号隧道 10.99.80.207<br>https://github.com/venus-li-sssss/test/tree/main/qdisk-quectel -- 移远网盘取包：refresh_token 续期、目录解析与下载签名 API；QDM559 包根路径 部门文件/IKOTEK/Project/ODM Project Files/SWE/external/MOB/QDM559/STM32G0B0/（boot、app/TEMP、app/sw build、selftest、fct） |
| 项目信息总表（云盒/中控） | 🔗 | 项目分类多维表格【项目分类】云盒/中控：后续新项目信息统一记录在这里，每个项目一个子页。 |
| QDM562运行逻辑与日志含义 | ✅ | https://github.com/venus-li-sssss/test/tree/main/qdm562-cdc-status -- 解析 QDM562EA CDC 日志：13 个模块状态判定、证据、DEBUG 通道统计、--expect 期望核对与 --strict 门禁（仅 Python 3 标准库） |

## 资源（14 条）

| 入口 | 状态 | 关联 skill / 说明 |
|---|---|---|
| GNSS的RTK账号信息 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-docs -- 飞书云文档/知识库/多维表格读写：读正文、查表、按字段过滤、导 CSV/JSON（机器人身份，免扫码） |
| GNSS资料 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-docs -- 飞书云文档/知识库/多维表格读写：读正文、查表、按字段过滤、导 CSV/JSON（机器人身份，免扫码） |
| 移远软件资源中心 | ✅ | https://github.com/venus-li-sssss/test/tree/main/toolhub-software -- 移远软件资源中心下载 skill：移远 SSO 账号自动登录（密码 RSA 加密、凭据外置）、按关键词搜资源、查版本、下载最新或指定版本到本地、支持断点续传 |
| 通用模组文档 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-software-download -- 经「飞书云盘」：按关键词搜飞书云盘并下载文件（免扫码）；也能读 wiki/云文档正文<br>https://quectel.feishu.cn/drive/folder/Clp9fJVVJlkPhnd9RkLcKcqbnYc -- 资源·通用模组指令手册与硬件文档（与卡片地址同一目录） |
| 基础软件下载 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-software-download -- 经「飞书云盘」：按关键词搜飞书云盘并下载文件（免扫码）；也能读 wiki/云文档正文 |
| 移远网盘 | ✅ | https://github.com/venus-li-sssss/test/tree/main/qdisk-quectel -- 移远网盘(qdisk) 浏览/下载版本与数据：ls/tree/download，--flat --extract 直落目标目录并自动解压 zip；登录=本地账号密码自动重登（RSA 登录铁律与 token 时效见 SKILL.md）<br>https://qdisk.quectel.com/company/list?lang=zh-CN -- 资源·移远网盘入口，版本/项目数据在 部门文件/IKOTEK/Project/ODM Project Files/SWE/external/MOB |
| 远程服务器工具 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-docs -- 飞书云文档/知识库/多维表格读写：读正文、查表、按字段过滤、导 CSV/JSON（机器人身份，免扫码） |
| 飞书云盘 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-software-download -- 按关键词搜飞书云盘并下载文件（免扫码）；也能读 wiki/云文档正文 |
| 压测脚本网盘 | ✅ | https://quectel.feishu.cn/drive/folder/I8qnfDCJilWIdhdesFYcM4gMnlf -- 资源·压测脚本云盘根目录。找脚本路径=产品线(Tracker/两轮车/CPE-MIFI/Aiot) → 项目(QDM562/QDC538/…) → 脚本类型目录(<项目>_<分支>_<功能>，如 QDM562_主分支_上位机升级压测)。每个脚本目录里固定有四样：脚本.py、device.yaml、功能脚本索引.md、测试环境搭建.md(可选)<br>https://github.com/venus-li-sssss/test/tree/main/feishu-software-download -- 经「飞书云盘」：按关键词搜/下文件，也可 tree --folder <token> 按目录列表定位脚本目录（免扫码）<br>https://github.com/venus-li-sssss/test/tree/main/pressure-test -- 没有现成脚本时，用它生成压测脚本骨架（开关机/找网/继电器等） |
| excel插入图片或者对象 | 🔗 | excel的插件，安装后可以通过ctrl+Q插入图片或者对象，用于测试的时候放截图到excel |
| 升级包 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-software-download -- 经「飞书云盘」：按关键词搜/下升级包，也可 tree --folder <token> 按目录列<br>https://github.com/venus-li-sssss/test/tree/main/%E5%81%9A%E5%8C%85 -- 做升级包：全量包(app整包)/差分包(含回滚)/最小系统包，config 按 partition.bin 自动生成 + 产物自检<br>https://quectel.feishu.cn/drive/folder/TqwAf5NvelKDNvd8quMcyECbnlh -- 资源·升级包云盘根目录（与本卡地址同一目录）：项目 → 差分包/全量包 → .bin |
| 部门加载器安装 | ✅ | https://github.com/venus-li-sssss/test/tree/main/dept-loader-dispatch -- 三端分发：说「安装加载器」→ 判当前端（豆包/WorkBuddy/QuecAgent）→ 转交该端安装包按它自己的步骤装；判不出端就问用户，不许三端齐装<br>https://github.com/venus-li-sssss/test/tree/main/dept-loader-dispatch -- 资源·安装包目录本身（与卡片地址同一目录）：Doubao/Workbuddy/Quecagent 三个 installer zip + README + 分发 SKILL.md，AI 可直接下载解压后安装 |
| USB驱动 | ✅ | https://quectel.feishu.cn/drive/folder/HydJfsyH0lCggodOfqMcoL3enid -- 资源·USB 驱动目录：高通usb驱动 / LTE&5G_USB_Driver_V2.2.3 / ASR 系列 Win10&Win 驱动 / ECM_RNDIS_V1.0.12 / QuecPython / tap-windows / EC200U<br>https://github.com/venus-li-sssss/test/tree/main/feishu-software-download -- 经「飞书云盘」：按关键词搜飞书云盘并下载文件（免扫码）；也能读 wiki/云文档正文 |
| 内部SVN | ✅ | https://github.com/venus-li-sssss/test/tree/main/svn-ops -- svn-ops：SVN 下载/上传一条命令（ls/co/up/upload/ci/import/log/rm），已处理中文路径与免密<br>https://192.168.25.180/svn/ODM/branches/%E8%BD%AF%E6%B5%8B/02_Project%20Level/01_MOB/QDM559/03_ProjectTest/02_SoftwareTestingReport -- 资源·SVN 常用目录：QDM559 测试报告归档目录（版本/对外/认证/专项报告） |

## 流程（0 条）

（空分类）

## 软测内部飞书知识库（13 条）

| 入口 | 状态 | 关联 skill / 说明 |
|---|---|---|
| BPM 领用网址 | 🔗 | 领用样机、申请采购物品等 |
| Tracker的知识库 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-docs -- 飞书云文档/知识库/多维表格读写：读正文、查表、按字段过滤、导 CSV/JSON（机器人身份，免扫码） |
| 两轮车项目知识库 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-docs -- 飞书云文档/知识库/多维表格读写：读正文、查表、按字段过滤、导 CSV/JSON（机器人身份，免扫码） |
| 压测脚本记录 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-docs -- 飞书云文档/知识库/多维表格读写：读正文、查表、按字段过滤、导 CSV/JSON（机器人身份，免扫码） |
| 日常工作流程 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-docs -- 飞书云文档/知识库/多维表格读写：读正文、查表、按字段过滤、导 CSV/JSON（机器人身份，免扫码） |
| AI方案知识库 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-docs -- 飞书云文档/知识库/多维表格读写：读正文、查表、按字段过滤、导 CSV/JSON（机器人身份，免扫码） |
| FWA行业知识库 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-docs -- 飞书云文档/知识库/多维表格读写：读正文、查表、按字段过滤、导 CSV/JSON（机器人身份，免扫码） |
| 标准模板 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-docs -- 飞书云文档/知识库/多维表格读写：读正文、查表、按字段过滤、导 CSV/JSON（机器人身份，免扫码）<br>https://github.com/venus-li-sssss/test/tree/main/feishu-software-download -- 经「飞书云盘」：按关键词搜飞书云盘并下载文件（免扫码）；也能读 wiki/云文档正文 |
| 新人培训计划 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-docs -- 飞书云文档/知识库/多维表格读写：读正文、查表、按字段过滤、导 CSV/JSON（机器人身份，免扫码） |
| 样机管理库 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-docs -- 飞书云文档/知识库/多维表格读写：读正文、查表、按字段过滤、导 CSV/JSON（机器人身份，免扫码） |
| 团队架构 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-docs -- 飞书云文档/知识库/多维表格读写：读正文、查表、按字段过滤、导 CSV/JSON（机器人身份，免扫码） |
| 物资管理 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-docs -- 飞书云文档/知识库/多维表格读写：读正文、查表、按字段过滤、导 CSV/JSON（机器人身份，免扫码） |
| 测试经验知识库 | ✅ | https://github.com/venus-li-sssss/test/tree/main/feishu-docs -- 飞书云文档/知识库/多维表格读写：读正文、查表、按字段过滤、导 CSV/JSON（机器人身份，免扫码） |

## 公司官网（7 条）

| 入口 | 状态 | 关联 skill / 说明 |
|---|---|---|
| 移远学院 | 🔗 |  |
| EIP官网 | 🔗 | 公司网页的导航页面 |
| 智能项目管理平台 | ✅ | https://github.com/venus-li-sssss/test/tree/main/ikotek-smartproject -- 智能项目管理平台查询：项目检索/任务/需求/成员/硬测/试产/会议/飞书群（SSO RSA 两步登录） |
| 绩效系统 | 🔗 | 绩效系统 |
| 移远社区 | 🔗 | 移远社区，公司内部论坛 |
| 移远会议 | ✅ | https://github.com/venus-li-sssss/test/tree/main/qmeeting-rooms -- 查/订/取消会议室，能出会议室与导航图片 |
| 工位系统 | 🔗 | 查看工位位置 |

## 软件下载网址（0 条）

（空分类）

## 软测内部应用（1 条）

| 入口 | 状态 | 关联 skill / 说明 |
|---|---|---|
| AI任务管理平台 | 🔗 | 用来下发无人值守任务，或者查看当前正在用平台上的SKill执行的AI任务 |

## skill仓库（3 条）

| 入口 | 状态 | 关联 skill / 说明 |
|---|---|---|
| skill仓库-github | ✅ | https://github.com/venus-li-sssss/test/tree/main/skill%E4%BB%93%E5%BA%93%E5%90%8C%E6%AD%A5 -- GitHub 仓库 venus-li-sssss/test 的读写：push/pull/tree/rm |
| skill仓库-妙搭 | ✅ | https://github.com/venus-li-sssss/test/tree/main/%E5%A6%99%E6%90%AD%E4%BB%93%E5%BA%93%E5%90%8C%E6%AD%A5 -- 上传、下载、修改 妙搭的skill仓库 |
| 共享导航页面-skill | ✅ | https://github.com/venus-li-sssss/test/tree/main/%E8%BD%AF%E6%B5%8B%E5%86%85%E9%83%A8%E5%AF%BC%E8%88%AA -- 软测内部导航 skill：nav.py 查询/增删改链接与分类 + audit_cards.py 体检 + gen_catalog.py 快照。改导航前必读其 SKILL.md（desc 口径/写接口硬约束/禁浏览器铁律），别凭感觉改卡 |

## IT（1 条）

| 入口 | 状态 | 关联 skill / 说明 |
|---|---|---|
| 工单系统 | 🔗 | IT工单，电脑故障、邮件故障、软件故障等IT问题均可访问该网址提交工单 |

## 产品项目（0 条）

（空分类）

## 人事（1 条）

| 入口 | 状态 | 关联 skill / 说明 |
|---|---|---|
| QHR | 🔗 | 人事各种事情，包括考勤、请假等流程 |

## 行政（1 条）

| 入口 | 状态 | 关联 skill / 说明 |
|---|---|---|
| 移远快递 | 🔗 | 快递寄件 |

## 客户网址（1 条）

| 入口 | 状态 | 关联 skill / 说明 |
|---|---|---|
| 九号平台（客户通用） | ✅ | https://github.com/venus-li-sssss/test/tree/main/ninebot-project -- 九号 IoT 平台固件包管理与 FOTA 升级/回滚 + APP UI 自动化（uiautomator2 页面导航）+ 感应解锁三件套（§10：取消配对/开启/关闭 + 蓝牙配对，induction_unlock.py）+ 感应解锁循环压测（§10.5：make_induction_pressure.py 生成，分段录像+失败即停保留现场+手机存储自动清理）+ 轨迹查看/导出口径（§5.5）<br>https://github.com/venus-li-sssss/test/tree/main/pressure-test/pressure-test-pytest -- 用例集 → pytest 伪脚本 + 真机执行层（APP 页面模式 / 平台 / 上位机三通道 + 升级流程模板）<br>https://quectel.feishu.cn/docx/KJt1dNjfboUQkixf1I0cnS2unXe -- 资源·【项目知识】九号项目：轨迹判定口径、车联网可视化插件步骤、导出点/路测拼图、平台与代理入口<br>https://quectel.feishu.cn/drive/folder/FJmxfeR5PlTaZxdawlKc0ukpnuf -- 资源·九号内网代理（SOCKS5 127.0.0.1:1080）：连接九号内网_V01.bat 用 ssh -D 建隧道、掉线 5 秒自动重连；隧道没起时平台的任何接口都连不上<br>https://quectel.feishu.cn/drive/folder/OfccfrVr5lcFVBd6i58c336QnCc -- 资源·九号出行 APP 安装包目录（基础软件存放/手机APP）：九号出行APP_v6.10.12.apk（363,371KB，取自现网手机 cn.ninebot.ninebot versionCode 610124275），换机/重装从这里取<br>https://quectel.feishu.cn/file/NdnkbgElXoPvjExGp4Bc4XYQngc -- 资源·九号出行APP_v6.10.12.apk 直链（380,713,031 字节，2026-11-20 从 adb 拉取并上传，Content-Length 已校验一致） |

## 路测（0 条）

（空分类）

## 工时+考勤（1 条）

| 入口 | 状态 | 关联 skill / 说明 |
|---|---|---|
| 工时系统 | ✅ | https://github.com/venus-li-sssss/test/tree/main/quectel-workhours -- 工时的创建/修改/提交/撤销（work.ikotek.com）<br>https://github.com/venus-li-sssss/test/tree/main/quectel-attendance -- 按 QHR 打卡记录算每天工时（双班次规则） |

## 防锁屏（1 条）

| 入口 | 状态 | 关联 skill / 说明 |
|---|---|---|
| 防锁屏 | 🔗 | 每 30s 发送 F15 的桌面防锁屏小工具，在飞书云盘。无 skill，需人工下载安装运行 |

## 写入接口速查

读、写**同一把 Key、同一个前缀** `https://scnrhostplnc.feishuapp.com/app/app_17fwfnp4pvy/openapi/nav`，写库后页面立即生效。

| 方法 | 路径 | 用途 |
|---|---|---|
| POST | `/links` | 新增链接，分类必须已存在 |
| PATCH | `/links/{id}` | 修改链接，只改传入字段 |
| DELETE | `/links/{id}` | 删除链接，被引用时拒绝 |
| GET | `/categories` | 分类列表，拿分类 id |
| POST | `/categories` | 新增分类 |
| PATCH | `/categories/{id}` | 分类改名，链接自动跟随 |
| DELETE | `/categories/{id}` | 删除空分类 |

脚本封装：`nav.py cat add|rename|delete`、`nav.py link add|update|delete`。
