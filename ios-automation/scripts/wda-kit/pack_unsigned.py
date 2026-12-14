#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把 WebDriverAgentRunner-Runner.app 打成规范的、可被 Sideloadly / AltStore
直接签名的未签名 ipa。

为什么不用 Windows 自带的压缩：
  Windows 的「发送到 - 压缩文件夹」和 PowerShell Compress-Archive 生成的 zip
  条目分隔符可能是反斜杠（Payload\\xxx.app），iOS 装不上。
  这里用 zipfile 明确写正斜杠。

用法：
  python pack_unsigned.py <app 目录> <输出 ipa>
"""

import os
import shutil
import sys
import zipfile

WORK = "_pack_work"
DROP_DIRS = ("Testing.framework",)
DROP_PREFIX = "XC"


def fail(msg):
    print("[ERROR] " + msg)
    sys.exit(1)


def main():
    if len(sys.argv) < 3:
        fail("usage: python pack_unsigned.py <app_dir> <out.ipa>")

    app = os.path.abspath(sys.argv[1])
    out = os.path.abspath(sys.argv[2])

    if not os.path.isdir(app):
        fail("app not found: " + app)

    app_name = os.path.basename(app)
    if not app_name.endswith(".app"):
        fail("not a .app bundle: " + app_name)

    if os.path.isdir(WORK):
        shutil.rmtree(WORK)

    payload = os.path.join(WORK, "Payload")
    os.makedirs(payload)
    dst = os.path.join(payload, app_name)
    shutil.copytree(app, dst)

    fw = os.path.join(dst, "Frameworks")
    removed = []
    if os.path.isdir(fw):
        for name in sorted(os.listdir(fw)):
            full = os.path.join(fw, name)
            is_xc = name.startswith(DROP_PREFIX) and name.endswith(".framework")
            if is_xc or name in DROP_DIRS:
                shutil.rmtree(full, ignore_errors=True)
                removed.append(name)

    if removed:
        print("[INFO] removed embedded frameworks:")
        for n in removed:
            print("       " + n)
    else:
        print("[INFO] nothing to remove, package is already clean")

    if os.path.exists(out):
        os.remove(out)

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _, files in os.walk(payload):
            for f in files:
                p = os.path.join(base, f)
                arc = os.path.relpath(p, WORK).replace(os.sep, "/")
                z.write(p, arc)

    size = os.path.getsize(out) / 1024.0 / 1024.0
    print("[OK] %s  (%.1f MB)" % (out, size))
    print("[NEXT] open it in Sideloadly / AltStore, sign with your Apple ID")


if __name__ == "__main__":
    main()