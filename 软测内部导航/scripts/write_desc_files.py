# -*- coding: utf-8 -*-
"""把「铁律·禁浏览器」desc 写成 UTF-8 文件，供 nav.py --desc-file 使用。"""
import pathlib

DESCS = {
    "feishu_drive": "【铁律·禁浏览器】搜/下/传飞书云盘一律走 feishu-software-download 的 API（机器人身份免扫码，无需任何登录），不许开浏览器爬页面；url 仅给人点。输入关键词→输出文件或 wiki 正文；读云文档/知识库/多维表格正文用 feishu-docs。",
    # 2026-12-10 用户纠错后版本：token 短时效约1-2小时、过期重登、无长期缓存；账号密码只在本地。
    # （首版文案误写「缓存约30天」已作废；最新以 fix_token_desc.py 为准）
    "qdisk": "【铁律·禁浏览器】浏览/搜/下载移远网盘全走 qdisk-quectel 的 API；skill 本身不含账号密码，账号密码只存本地 ~/.quectel/credentials.json，用它 RSA 登录换 token（token 短时效约1-2小时，过期就用本地账号密码重登，没有长期缓存这回事），绝不许浏览器手动登录取 cookie/token。常用路径 部门文件/IKOTEK/Project/ODM Project Files/SWE/external/MOB。登录铁律：①账号逐字复制大小写敏感、各站点不同，禁止用 Windows 用户名/git email 推导；②密码 RSA PKCS#1 v1.5 填充 00 02（写成签名 00 01 必挂）；③密文必 urlencode（base64 的 + 被当空格）；④必带 auth_type=rsa_area、scope=ui、client_id/client_secret=quectel、terminal:web、devicesn；⑤400 不代表密码错，先打 mfa-open/check，反复试锁 10 分钟。",
    "toolhub": "【铁律·禁浏览器】搜资源/查版本/下载全走 toolhub-software 的 API；登录=账号密码 RSA 自动换 token（凭据在本地凭据文件，脚本不含账号），绝不许浏览器手动登录。url 仅给人浏览。软件：QWinLog、QCOM、QFlash、QGNSS、各类驱动、LOG工具、APP 等，支持最新版/指定版本与断点续传。",
    "workhours": "【铁律·禁浏览器】创建/修改/提交/撤销工时全走 quectel-workhours 的 API，考勤算工时走 quectel-attendance；skill 本身不含账号密码，账号密码只存本地 ~/.ikotek/account.json，用它登录换 token（有效期短，过期自动用本地账号密码重登），绝不许浏览器手动登录拿 cookie/token。url 仅给人看。工时数值由考勤按双班次规则算出。",
    "smartproject": "【铁律·禁浏览器】查询（项目/任务/需求/成员/硬测送测单/试产单/会议纪要/JIRA关注/飞书群绑定）全走 ikotek-smartproject 的 API；skill 本身不含账号密码，账号密码只存本地 ~/.ikotek/account.json（与工时共用），脚本用它 RSA 两步登录（SSO token→平台 JWT，token 到期就重登），绝不许浏览器手动登录。平台 2026-12-06 上线：按项目拉通各部门任务/问题进展与风险评估（数据源 IPMS+Jira+飞书群+会议纪要）。平台管理：祝勇慧 Yohann Zhu；项目端统筹：Robin Zhang。",
    "meeting": "【铁律·禁浏览器】查/订/取消会议室走 qmeeting-rooms 的 API，能出会议室图片和导航图（问 AI 会议室怎么走），绝不许浏览器操作。url 仅给人点。",
    "jira": "【铁律·禁浏览器】查询/创建/修改 BUG、传附件全走 jira-data-access 的 API（JQL，默认只看 ST-BUG 且未关闭），绝不许浏览器抓页面或手动操作。url 仅给人点。",
    "smod": "【铁律·禁浏览器】修改点（changelist）导入/导出、按修改点自动新增测试用例全走 changelist2xlsx 的 API，绝不许浏览器操作 SMOD 页面。url 仅给人看。",
    "ninebot": "【铁律·禁浏览器】固件包管理/FOTA 升级回滚/设备指令等平台操作走 ninebot-project 的 API，绝不许浏览器爬平台页面（手机 APP 的 UI 自动化除外）。外网访问前先跑「九号内网代理」bat 起 SOCKS5 127.0.0.1:1080，脚本走 socks5（platform.use_proxy: true）。被测端 APP 安装包存档云盘 基础软件存放/手机APP（v6.10.12，363MB）。现网口径（2026-11-20）：包名 cn.ninebot.ninebot、首页 activity .mainshell.MainActivity、开机态显示「车辆关机」关机态「滑动开机」（脚本已兼容，NINEBOT_PKG 可覆盖）。NFC 刷卡模拟器接 COM121：发 0→等3s→发180，各回 OK=刷一次卡切开关机（base/nfc_swipe.py、tools/nfc.py）",
}

if __name__ == "__main__":
    p = pathlib.Path(__file__).parent / "desc_tmp"
    p.mkdir(exist_ok=True)
    for k, v in DESCS.items():
        f = p / (k + ".txt")
        f.write_text(v, encoding="utf-8")
        print(f"{k}\t{len(v)} chars")
