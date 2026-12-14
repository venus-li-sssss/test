# -*- coding: utf-8 -*-
"""按 2026-12-10 用户口径给功能卡瘦身：desc 只做大概介绍，细节归 skill。"""
import json
import pathlib

HERE = pathlib.Path(__file__).parent / "desc_tmp"

DESCS = {
    # 移远网盘：493 → 简短版，登录铁律细节已挪进 qdisk-quectel/SKILL.md（commit 712f4bfc4b）
    "qdisk": "【铁律·禁浏览器】移远网盘查/搜/下载全走 qdisk-quectel skill 的 API（ls/tree/download）；skill 本身不含账号密码，账号密码只存本机 DPAPI 加密文件，token 短时效、脚本自动重登——登录铁律与命令细节见该 skill 的 SKILL.md。常用路径 部门文件/IKOTEK/Project/ODM Project Files/SWE/external/MOB。url 仅给人点。",
    # 九号平台：410 → 简短版，现网口径/页面细节在 ninebot-project skill（本地 §944 等），NFC 模拟器一句保留
    "ninebot": "【铁律·禁浏览器】九号 IoT 平台的固件包管理/FOTA 升级回滚/设备指令走 ninebot-project skill 的 API（外网先跑「九号内网代理」bat 起 SOCKS5 127.0.0.1:1080，脚本走 socks5），绝不许浏览器爬平台页面；手机 APP 的 UI 自动化也在该 skill 里（uiautomator2），现网口径与页面细节见 skill。NFC 刷卡模拟器接 COM121：发 0→等3s→发180，各回 OK=刷一次卡切开关机。被测端 APP 安装包存档云盘 基础软件存放/手机APP（v6.10.12，363MB）。",
}

# qdisk 卡 skills[] 条目同步瘦身
QDISK_SKILLS = [
    {
        "url": "https://github.com/venus-li-sssss/test/tree/main/qdisk-quectel",
        "description": "移远网盘(qdisk) 浏览/下载版本与数据：ls/tree/download，--flat --extract 直落目标目录并自动解压 zip；登录=本地账号密码自动重登（RSA 登录铁律与 token 时效见 SKILL.md）",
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
