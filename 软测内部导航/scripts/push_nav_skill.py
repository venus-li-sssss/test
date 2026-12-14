# -*- coding: utf-8 -*-
"""从 wincred 取 GitHub token（不回显），注入 GITHUB_TOKEN 后调用 skill_repo.py。"""
import os
import subprocess
import sys

CRED = r"C:\Users\venus.li\.qwenpaw\workspaces\default\skills\skill仓库同步\scripts\skill_repo.py"

fill = subprocess.run(
    ["git", "credential", "fill"],
    input="protocol=https\nhost=github.com\n\n",
    capture_output=True, text=True,
)
token = ""
for line in fill.stdout.splitlines():
    if line.startswith("password="):
        token = line.split("=", 1)[1]
if not token:
    print("NO TOKEN from git credential fill")
    sys.exit(1)

os.environ["GITHUB_TOKEN"] = token
args = sys.argv[1:]
r = subprocess.run([sys.executable, CRED] + args)
sys.exit(r.returncode)
