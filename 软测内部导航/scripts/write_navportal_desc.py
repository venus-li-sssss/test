# -*- coding: utf-8 -*-
"""共享导航页面-skill 卡片：desc/skills[] 写上维护硬规矩（必读 SKILL.md + desc 口径）。"""
import json
import pathlib

HERE = pathlib.Path(__file__).parent / "desc_tmp"

DESC = (
    "维护本导航页（查/增/改/删链接与分类）的唯一入口。硬规矩："
    "①动手前必须先读该 skill 的 SKILL.md 全文（写接口硬约束、desc 口径、防复发清单都在里面），不许凭感觉直接调接口；"
    "②功能卡 desc 只是大概介绍（一句话输入→输出+已做成 skill+铁律级提醒），操作细节一律写进对应 skill 的 SKILL.md，"
    "desc 正常不会超字数（>350 字符=细节放错地方）；"
    "③desc 用 --desc-file 传 UTF-8 文件、先 --dry-run 量长，上限 500；"
    "④已做成 skill 的系统操作走 API 禁浏览器；⑤改完刷 gen_catalog.py 快照并 push GitHub。"
)

SKILLS = [
    {
        "url": "https://github.com/venus-li-sssss/test/tree/main/%E8%BD%AF%E6%B5%8B%E5%86%85%E9%83%A8%E5%AF%BC%E8%88%AA",
        "description": "软测内部导航 skill：nav.py 查询/增删改链接与分类 + audit_cards.py 体检 + gen_catalog.py 快照。改导航前必读其 SKILL.md（desc 口径/写接口硬约束/禁浏览器铁律），别凭感觉改卡",
    },
]

if __name__ == "__main__":
    HERE.mkdir(exist_ok=True)
    (HERE / "navportal.txt").write_text(DESC, encoding="utf-8")
    (HERE / "navportal_skills.json").write_text(
        json.dumps(SKILLS, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("navportal desc:", len(DESC), "chars")
