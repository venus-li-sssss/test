# -*- coding: utf-8 -*-
"""human_gate 演示：前两步自动跑，第三步卡住等人按 AUTO（有时限），第四步无时限。

跑法（必须在独立窗口里，否则等人那步会判 no_tty 直接过）：
    python console_run.py --title 卡点演示 -- python <本文件>
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from human_gate import wait_human  # noqa: E402

for i in range(1, 3):
    print("[demo] step%d 自动完成" % i)
    time.sleep(0.5)

# 有时限：界面上会显示「时限 : 60s 内不处理则判超时」
r1 = wait_human("按下设备上的 AUTO 键", case="TC-012 开机后按AUTO", limit=60)
print("[demo] 卡点1（有时限） ->", r1)

if r1 == "skip":
    print("[demo] 按人工决定：TC-012 记为 SKIP，继续下一条")
elif r1 == "handoff":
    print("[demo] 按人工决定：转人工接手，脚本停止自动推进")
    sys.exit(0)
elif r1 == "abort":
    print("[demo] 按人工决定：中止")
    sys.exit(4)
elif r1 == "no_tty":
    print("[demo] 不在可交互窗口里，人工卡点做不了 —— 请用 console_run.py 起窗口")
    sys.exit(6)

# 无时限：不传 limit，界面不会出现「时限」那行
r2 = wait_human("目视确认红灯常亮", case="TC-021")
print("[demo] 卡点2（无时限） ->", r2)
print("[demo] 全部完成")
