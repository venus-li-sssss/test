# -*- coding: utf-8 -*-
"""按用户 2026-12-10 口径修正 token 说法：短时效约1-2小时、过期重登、无长期缓存；账号密码只在本地。"""
import json
import pathlib

HERE = pathlib.Path(__file__).parent / "desc_tmp"

DESCS = {
    # 移远网盘：删掉「缓存约30天」，改为本地账号密码 + 短时效 token + 过期重登
    "qdisk": "【铁律·禁浏览器】浏览/搜/下载移远网盘全走 qdisk-quectel 的 API；skill 本身不含账号密码，账号密码只存本地 ~/.quectel/credentials.json，用它 RSA 登录换 token（token 短时效约1-2小时，过期就用本地账号密码重登，没有长期缓存这回事），绝不许浏览器手动登录取 cookie/token。常用路径 部门文件/IKOTEK/Project/ODM Project Files/SWE/external/MOB。登录铁律：①账号逐字复制大小写敏感、各站点不同，禁止用 Windows 用户名/git email 推导；②密码 RSA PKCS#1 v1.5 填充 00 02（写成签名 00 01 必挂）；③密文必 urlencode（base64 的 + 被当空格）；④必带 auth_type=rsa_area、scope=ui、client_id/client_secret=quectel、terminal:web、devicesn；⑤400 不代表密码错，先打 mfa-open/check，反复试锁 10 分钟。",
    # 工时系统：去掉「token 自动缓存续期」
    "workhours": "【铁律·禁浏览器】创建/修改/提交/撤销工时全走 quectel-workhours 的 API，考勤算工时走 quectel-attendance；skill 本身不含账号密码，账号密码只存本地 ~/.ikotek/account.json，用它登录换 token（有效期短，过期自动用本地账号密码重登），绝不许浏览器手动登录拿 cookie/token。url 仅给人看。工时数值由考勤按双班次规则算出。",
    # 智能项目管理平台：补「账号密码只在本地」，去掉长期缓存暗示
    "smartproject": "【铁律·禁浏览器】查询（项目/任务/需求/成员/硬测送测单/试产单/会议纪要/JIRA关注/飞书群绑定）全走 ikotek-smartproject 的 API；skill 本身不含账号密码，账号密码只存本地 ~/.ikotek/account.json（与工时共用），脚本用它 RSA 两步登录（SSO token→平台 JWT，token 到期就重登），绝不许浏览器手动登录。平台 2026-12-06 上线：按项目拉通各部门任务/问题进展与风险评估（数据源 IPMS+Jira+飞书群+会议纪要）。平台管理：祝勇慧 Yohann Zhu；项目端统筹：Robin Zhang。",
}

# qdisk 卡的 skills[] 整体替换（已 link show 读原值，仅改第一条的 token 说法）
QDISK_SKILLS = [
    {
        "url": "https://github.com/venus-li-sssss/test/tree/main/qdisk-quectel",
        "description": "移远网盘(qdisk) 浏览/下载版本与数据，开箱即用；登录过期自动走 qdisk_auth.py（账号逐字大小写、填充 00 02、密文必 urlencode、带 rsa_area；公钥 md5 cd73d381a0 未轮换；token 短时效约1-2小时，过期用本地账号密码重登，无长期缓存）",
    },
    {
        "url": "https://qdisk.quectel.com/company/list?lang=zh-CN",
        "description": "资源·移远网盘入口，版本/项目数据在 部门文件/IKOTEK/Project/ODM Project Files/SWE/external/MOB",
    },
]

if __name__ == "__main__":
    HERE.mkdir(exist_ok=True)
    for k, v in DESCS.items():
        (HERE / (k + ".txt")).write_text(v, encoding="utf-8")
        print(f"{k}\t{len(v)} chars")
    (HERE / "qdisk_skills.json").write_text(
        json.dumps(QDISK_SKILLS, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("qdisk_skills.json written")
