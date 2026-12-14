# -*- coding: utf-8 -*-
"""
check_signature.py - inspect an iOS IPA / .app for code-signing problems.

Why: the classic reason a sideloaded WebDriverAgent "just doesn't work" is that the
OUTER app got a signature but the NESTED bundles (PlugIns/WebDriverAgentRunner.xctest
and its embedded WebDriverAgentLib.framework) did not. XCUITest requires every nested
executable bundle to be signed on its own. This script reports, per Mach-O:

    SIGNED(n bytes)  -> has an LC_CODE_SIGNATURE load command with a payload
    NOT_SIGNED       -> has none

It also decodes the embedded provisioning profile, which for a free Apple ID always
has TimeToLive = 7 (so you can see at a glance whether it has expired).

Usage:
    python check_signature.py <path.ipa>
    python check_signature.py <path/to/Foo.app>
"""
import datetime
import os
import plistlib
import struct
import sys
import zipfile

LC_CODE_SIGNATURE = 0x1D


def macho_info(blob: bytes):
    """Return a human string, or None when the bytes are not a Mach-O."""
    if len(blob) < 8:
        return None
    if struct.unpack_from(">I", blob, 0)[0] in (0xCAFEBABE, 0xCAFEBABF):
        n = struct.unpack_from(">I", blob, 4)[0]
        parts = []
        for i in range(n):
            _ct, _st, off, size = struct.unpack_from(">IIII", blob, 8 + i * 20)
            parts.append("slice%d=%s" % (i, macho_info(blob[off:off + size])))
        return " | ".join(parts)
    le = struct.unpack_from("<I", blob, 0)[0]
    if le not in (0xFEEDFACE, 0xFEEDFACF):
        return None
    is64 = le == 0xFEEDFACF
    ncmds = struct.unpack_from("<I", blob, 16)[0]
    off = 32 if is64 else 28
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from("<II", blob, off)
        if cmd == LC_CODE_SIGNATURE:
            _d, datasize = struct.unpack_from("<II", blob, off + 8)
            return "SIGNED(%d bytes)" % datasize if datasize else "NOT_SIGNED"
        off += cmdsize
    return "NOT_SIGNED"


def looks_like_macho_name(name: str) -> bool:
    base = name.rsplit("/", 1)[-1]
    return "." not in base or base.endswith(".dylib")


def report_macho(label: str, blob: bytes) -> None:
    if len(blob) < 4096:
        return
    info = macho_info(blob)
    if info is None:
        return
    flag = "" if "NOT_SIGNED" not in info else "   <-- PROBLEM if this is a nested bundle"
    print("   %-64s %s%s" % (label, info, flag))


def report_profile(data: bytes, where: str) -> None:
    i = data.find(b"<?xml")
    j = data.find(b"</plist>")
    if i < 0 or j < 0:
        print("   (could not parse profile at %s)" % where)
        return
    pl = plistlib.loads(data[i:j + 8])
    print("\n=== provisioning profile (%s) ===" % where)
    for k in ("Name", "UUID", "TeamIdentifier", "TeamName", "CreationDate", "ExpirationDate", "TimeToLive"):
        print("   %-14s %s" % (k, pl.get(k)))
    exp = pl.get("ExpirationDate")
    if exp:
        now = datetime.datetime.now(exp.tzinfo) if exp.tzinfo else datetime.datetime.now()
        days = (exp - now).total_seconds() / 86400.0
        print("   >>> %s  (%.2f days %s)" % ("EXPIRED" if days < 0 else "valid",
                                             abs(days), "ago" if days < 0 else "left"))
    devs = pl.get("ProvisionedDevices") or []
    print("   %-14s %d  %s" % ("Devices", len(devs), devs[:2]))
    ent = pl.get("Entitlements") or {}
    print("   %-14s %s" % ("app-id", ent.get("application-identifier")))


def check_ipa(path: str) -> None:
    z = zipfile.ZipFile(path)
    print("IPA: %s" % path)
    print("\n=== Mach-O executables ===")
    profiles = []
    for n in z.namelist():
        if n.endswith("/"):
            continue
        if looks_like_macho_name(n):
            try:
                report_macho(n, z.read(n))
            except Exception as e:
                print("   %-64s (read error %s)" % (n, e))
        if n.endswith("embedded.mobileprovision"):
            profiles.append(n)
    print("\n=== _CodeSignature dirs ===")
    dirs = sorted({n.rsplit("/_CodeSignature/", 1)[0] for n in z.namelist() if "/_CodeSignature/" in n})
    print("   " + ("\n   ".join(dirs) if dirs else "(none)"))
    for n in profiles:
        report_profile(z.read(n), n)


def check_app(root: str) -> None:
    print("APP: %s" % root)
    print("\n=== Mach-O executables ===")
    for dp, _d, files in os.walk(root):
        for f in files:
            p = os.path.join(dp, f)
            if not looks_like_macho_name(p):
                continue
            try:
                if os.path.getsize(p) < 4096:
                    continue
                report_macho(os.path.relpath(p, root), open(p, "rb").read())
            except Exception:
                pass
    print("\n=== _CodeSignature dirs ===")
    found = [os.path.relpath(dp, root) for dp, dirs, _f in os.walk(root) if "_CodeSignature" in dirs]
    print("   " + ("\n   ".join(found) if found else "(none)"))
    for dp, _d, files in os.walk(root):
        if "embedded.mobileprovision" in files:
            report_profile(open(os.path.join(dp, "embedded.mobileprovision"), "rb").read(),
                           os.path.relpath(os.path.join(dp, "embedded.mobileprovision"), root))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        raise SystemExit(2)
    target = sys.argv[1]
    if target.lower().endswith(".ipa"):
        check_ipa(target)
    elif os.path.isdir(target):
        check_app(target)
    else:
        print("give me a .ipa or a .app directory")
        raise SystemExit(2)
