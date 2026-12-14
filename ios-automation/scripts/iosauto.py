# -*- coding: utf-8 -*-
"""
iosauto.py - drive a real iPhone from Windows without a Mac.

Two capability tiers (see references/environment.md for what is verified):

  TIER 1 - no code signing needed (works today)
      info / tree / find / wait / shot / apps / launch / button / tunnel

  TIER 2 - needs a signed WebDriverAgent running on the device
      wda-check / wda-start / tap / type / swipe / ui-source / ui-size

Tier 2 exists because iOS 26.6 blocks CoreDevice HID touch injection
(startmediastream requires iOS 27+), so touch has to go through WDA.

Usage:  python iosauto.py <command> [options]
Run `python iosauto.py help` for the list.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
import types
import typing

# ---------------------------------------------------------------- Windows shim
# Some pymobiledevice3 import paths pull in xonsh, whose timings.py calls
# resource.getrusage at import time - absent on Windows.
try:
    import resource  # type: ignore
except Exception:  # pragma: no cover
    resource = types.ModuleType("resource")
    sys.modules["resource"] = resource
for _n, _f in (("getrusage", lambda *a, **k: (0.0, 0.0)), ("getrlimit", lambda *a, **k: (0, 0))):
    if not hasattr(resource, _n):
        setattr(resource, _n, _f)
for _n, _v in (("RUSAGE_SELF", 0), ("RUSAGE_CHILDREN", -1)):
    if not hasattr(resource, _n):
        setattr(resource, _n, _v)

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_UDID = "00008150-000205A4367B401C"
# The bundle id of the WDA build currently signed with the free Apple ID
# (see references/wda-signing.md). Override with --bundleid after re-signing.
DEFAULT_WDA_BUNDLE = "com.facebook.WebDriverAgentRunner.xctrunner.JMLV4JS5SX"

try:
    from pymobiledevice3 import usbmux as _usbmux

    # Latent bug in pymobiledevice3 11.10.1: callers pass connection_type=None to mean
    # "no filter", but the impl compares `d.connection_type == None` -> always [].
    _orig = _usbmux.select_devices_by_connection_type

    async def _by_type(connection_type, usbmux_address=None):
        if connection_type is None:
            return await _usbmux.list_devices(usbmux_address=usbmux_address)
        return await _orig(connection_type, usbmux_address=usbmux_address)

    _usbmux.select_devices_by_connection_type = _by_type
except Exception:
    pass

from pymobiledevice3.remote import userspace_tunnel  # noqa: E402
from pymobiledevice3.services.accessibilityaudit import AccessibilityAudit  # noqa: E402


# ------------------------------------------------------------------- utilities
def say(*a) -> None:
    try:
        print(*a, flush=True)
    except UnicodeEncodeError:
        print(*[str(x).encode("utf-8", "replace").decode("utf-8", "replace") for x in a], flush=True)


def run(cmd: list[str], timeout: int = 300) -> tuple[int, str]:
    """Run a child CLI, merge stdout/stderr, strip go-ios' noisy agent warning."""
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, "TIMEOUT after %ss: %s" % (timeout, " ".join(cmd))
    except FileNotFoundError as e:
        return 127, "not found: %s" % e
    out = (p.stdout or b"").decode("utf-8", "replace") + (p.stderr or b"").decode("utf-8", "replace")
    out = "\n".join(l for l in out.splitlines() if "go-ios agent is not running" not in l)
    return p.returncode, out.strip()


def pmd3(args: list[str], udid: str, timeout: int = 300) -> tuple[int, str]:
    """Call the patched pymobiledevice3 launcher that sits next to this file."""
    return run([sys.executable, os.path.join(HERE, "pmd3.py")] + args + ["--userspace"],
               timeout=timeout)


def ios(args: list[str], timeout: int = 300) -> tuple[int, str]:
    return run(["ios"] + args, timeout=timeout)


def json_array_line(out: str) -> str:
    """go-ios prints its log lines as JSON too; pick the first line that is a JSON list."""
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            try:
                json.loads(line)
                return line
            except Exception:
                continue
    return out


# ------------------------------------------------------------ tier 1: elements
async def _grab(udid: str, limit: int) -> list[dict]:
    rsd = await userspace_tunnel.establish_userspace_rsd(serial=udid)
    rows: list[dict] = []
    async with AccessibilityAudit(rsd) as svc:
        try:
            async for el in svc.iter_elements():
                try:
                    pid = el.platform_identifier
                except Exception:
                    pid = ""
                rows.append({
                    "caption": el.caption or "",
                    "platform_identifier": pid,
                    "spoken_description": el.spoken_description or "",
                })
                if len(rows) >= limit:
                    break
        except TimeoutError:
            pass
    return rows


def elements(udid: str, limit: int = 300) -> list[dict]:
    return asyncio.run(_grab(udid, limit))


# ------------------------------------------------------------------ subcommands
def cmd_info(a) -> int:
    rc, out = ios(["list", "--details"])
    if rc == 0:
        try:
            dev = json.loads(out)["deviceList"][0]
            say("device   : %s  %s  iOS %s  (%s)" % (dev.get("ProductType"), dev.get("ProductName"),
                                                     dev.get("ProductVersion"), dev.get("ConnectionType")))
        except Exception:
            say(out)
    else:
        say("ios list failed:", out)

    rc2, out2 = pmd3(["developer", "core-device", "get-display-info"], a.udid, 240)
    if rc2 == 0:
        try:
            d = json.loads(out2)["displays"][0]
            w, h = d["currentMode"]["size"]
            say("display  : %dx%d  (pointScale %s)" % (w, h, d.get("pointScale")))
            say("HID tap coords = round(px * 65535 / %d), round(py * 65535 / %d)  -- tier 2 only" % (w, h))
        except Exception:
            pass
    else:
        say("display  : (unavailable) %s" % out2.splitlines()[-1][:120] if out2 else "display  : (unavailable)")

    rc3, out3 = ios(["tunnel", "ls"])
    say("tunnel   : %s" % (json_array_line(out3) if rc3 == 0 else "(down - run: iosauto.py tunnel up)"))
    return 0


def cmd_tunnel(a) -> int:
    if a.action == "up":
        # idempotent: reuse an existing tunnel instead of stacking another agent
        rc0, out0 = ios(["tunnel", "ls"])
        if rc0 == 0 and "rsdPort" in out0:
            say("tunnel already up:", json_array_line(out0))
            return 0
        # userspace mode -> no admin needed (kernel mode would require elevation)
        run(["cmd", "/c", 'start /b "" cmd /c "ios tunnel start --userspace > %TEMP%\\ios_tunnel.log 2>&1 < nul"'],
            timeout=60)
        for _ in range(20):
            time.sleep(1)
            rc2, out2 = ios(["tunnel", "ls"])
            if rc2 == 0 and "rsdPort" in out2:
                say("tunnel up:", json_array_line(out2))
                return 0
        say("tunnel did not come up; see %TEMP%\\ios_tunnel.log")
        return 1
    if a.action == "down":
        rc, out = ios(["tunnel", "stopagent"])
        say(out or "(stopped)")
        return 0
    rc, out = ios(["tunnel", "ls"])
    say(json_array_line(out))
    return 0 if rc == 0 else 1


def cmd_tree(a) -> int:
    rows = elements(a.udid, a.limit)
    if a.json:
        say(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        say("elements = %d" % len(rows))
        for i, r in enumerate(rows):
            say("%3d | %-58s | %s" % (i, r["caption"][:58], r["platform_identifier"]))
    return 0


def cmd_find(a) -> int:
    rows = elements(a.udid, a.limit)
    needle = a.text.lower()
    hits = [r for r in rows if needle in r["caption"].lower() or needle in r["platform_identifier"].lower()]
    if a.json:
        say(json.dumps(hits, ensure_ascii=False, indent=2))
    else:
        say("matched %d / %d" % (len(hits), len(rows)))
        for r in hits:
            say("  %-58s | %s" % (r["caption"][:58], r["platform_identifier"]))
    return 0 if hits else 1


def cmd_wait(a) -> int:
    needle = a.text.lower()
    deadline = time.time() + a.timeout
    while time.time() < deadline:
        rows = elements(a.udid, a.limit)
        hits = [r for r in rows if needle in r["caption"].lower()]
        if hits:
            say(json.dumps(hits, ensure_ascii=False, indent=2))
            return 0
        time.sleep(a.interval)
    say("TIMEOUT: no caption containing %r within %ss" % (a.text, a.timeout))
    return 2


def cmd_shot(a) -> int:
    tmp = os.path.join(os.environ.get("TEMP", "."), "iosauto_shot.png")
    # 2026-12-11 实测 iOS 26.6：core-device screen-capture 通道失效（提示需 --rsd），
    # DVT screenshot 通道可用（无需挂 DDI）。dvt 产物为 PNG。
    rc, out = pmd3(["developer", "dvt", "screenshot", tmp], a.udid, 300)
    if rc != 0 or not os.path.exists(tmp):
        say("dvt screenshot failed (%s), fallback to core-device ..." % out[-160:])
        rc, out = pmd3(["developer", "core-device", "screen-capture", "screenshot", tmp], a.udid, 300)
    if rc != 0 or not os.path.exists(tmp):
        say("screenshot failed:", out[-400:])
        return 1
    if a.width and a.width > 0:
        from PIL import Image
        im = Image.open(tmp)
        w, h = im.size
        s = a.width / float(w)
        im2 = im.convert("RGB").resize((int(w * s), int(h * s)), Image.LANCZOS)
        dst = a.out if a.out.lower().endswith((".jpg", ".jpeg")) else os.path.splitext(a.out)[0] + ".jpg"
        im2.save(dst, quality=85, optimize=True)
        say("saved %s  (%dx%d, %d bytes)  [view_image has a 2MB limit]" % (dst, im2.size[0], im2.size[1], os.path.getsize(dst)))
        return 0
    import shutil
    shutil.copyfile(tmp, a.out)
    say("saved %s  (%d bytes)" % (a.out, os.path.getsize(a.out)))
    return 0


def cmd_apps(a) -> int:
    rc, out = ios(["apps", "--list"])
    if rc != 0:
        say("failed:", out[-300:])
        return 1
    lines = [l for l in out.splitlines() if l.strip()]
    if a.filter:
        f = a.filter.lower()
        lines = [l for l in lines if f in l.lower()]
    say("\n".join(lines))
    return 0


def cmd_launch(a) -> int:
    rc, out = ios(["launch", a.bundleid])
    say(out or "(launched)")
    if rc != 0 and "tunnel" in out.lower():
        say("hint: the go-ios tunnel is down -> run: python iosauto.py tunnel up")
    return rc


def cmd_button(a) -> int:
    rc, out = pmd3(["developer", "core-device", "hid", "button", a.name, a.state], a.udid, 240)
    say(out or "(sent)")
    if rc != 0 and "mediastream" in out:
        say("note: hardware buttons need no media stream; touch does (see references/environment.md)")
    return rc


# ------------------------------------------------------------ tier 2: WDA path
def _ui(args: list[str], timeout: int = 300) -> tuple[int, str]:
    return ios(["ui"] + args, timeout=timeout)


def cmd_wda_check(a) -> int:
    rc, out = _ui(["status"])
    if rc == 0 and "12004" not in out and "refused" not in out:
        say("WDA/DeviceKit responding:", out)
        return 0
    say("ui status  :", out[-200:] if out else "(no output)")
    rc2, out2 = ios(["launch", a.bundleid])
    say("launch test:", out2 or "(no output)")
    if rc2 != 0:
        say("""
VERDICT: WebDriverAgent is NOT runnable.
Most likely cause: the free Apple ID provisioning profile expired (TTL is 7 days).
Check the profile expiry inside an IPA/app bundle:
    python check_signature.py <path-to.ipa-or-.app>
Re-sign and reinstall with go-ios (signs nested bundles too, unlike a hand-made IPA):
    ios ui install wda --p12file=<cert.p12> --profile=<profile.mobileprovision> --install
    # or, with an already-signed IPA:
    ios sign app --path=<wda.ipa> --p12file=<cert.p12> --profile=<profile.mobileprovision> --install
See references/wda-signing.md.""")
        return 1
    say("WDA binary launches OK - the signature is alive.")
    return 0


def cmd_wda_start(a) -> int:
    rc, out = run(["cmd", "/c",
                   'start /b "" cmd /c "ios ui run wda --bundleid=%s --test-runner-bundleid=%s --host-port=%d > %%TEMP%%\\wda_run.log 2>&1 < nul"'
                   % (a.bundleid, a.bundleid, a.port)], timeout=60)
    for _ in range(30):
        time.sleep(1)
        rc2, out2 = _ui(["status"])
        if rc2 == 0 and "refused" not in out2:
            say("WDA up:", out2)
            return 0
    say("WDA did not come up. Log: %%TEMP%%\\wda_run.log")
    say("(common cause: expired free-Apple-ID profile - see wda-check)")
    return 1


def cmd_tap(a) -> int:
    rc, out = _ui(["tap", "--x=%d" % a.x, "--y=%d" % a.y])
    say(out or "(tap sent)")
    return rc


def cmd_type(a) -> int:
    rc, out = _ui(["type", "--text=%s" % a.text])
    say(out or "(type sent)")
    return rc


def cmd_swipe(a) -> int:
    args = ["swipe", "--from-x=%d" % a.from_x, "--from-y=%d" % a.from_y,
            "--to-x=%d" % a.to_x, "--to-y=%d" % a.to_y]
    if a.duration:
        args.append("--duration=%s" % a.duration)
    rc, out = _ui(args)
    say(out or "(swipe sent)")
    return rc


def cmd_ui_source(a) -> int:
    args = ["source", "--output=%s" % a.out] if a.out else ["source"]
    rc, out = _ui(args)
    say(out or ("saved " + a.out if a.out else "(no output)"))
    return rc


def cmd_ui_size(a) -> int:
    rc, out = _ui(["size"])
    say(out or "(no output)")
    return rc


# ------------------------------------------------------------------------ main
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="iosauto.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--udid", default=DEFAULT_UDID)
    p.add_argument("--bundleid", default=DEFAULT_WDA_BUNDLE,
                   help="WDA bundle id (tier 2). Default is the currently-signed build.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_):
        s = sub.add_parser(name, help=help_)
        s.set_defaults(func=fn)
        return s

    add("info", cmd_info, "device + display + tunnel summary")
    t = add("tunnel", cmd_tunnel, "bring the iOS17+ RemoteXPC tunnel up/down")
    t.add_argument("action", choices=["up", "down", "status"])

    s = add("tree", cmd_tree, "read the accessibility element tree")
    s.add_argument("--json", action="store_true")
    s.add_argument("--limit", type=int, default=300)

    s = add("find", cmd_find, "find elements whose caption/id contains text")
    s.add_argument("text")
    s.add_argument("--json", action="store_true")
    s.add_argument("--limit", type=int, default=300)

    w = add("wait", cmd_wait, "poll until an element caption appears")
    w.add_argument("text")
    w.add_argument("--timeout", type=float, default=30.0)
    w.add_argument("--interval", type=float, default=1.5)
    w.add_argument("--limit", type=int, default=300)

    s = add("shot", cmd_shot, "screenshot (auto-shrink for view_image)")
    s.add_argument("out")
    s.add_argument("--width", type=int, default=700, help="0 = keep full resolution")

    s = add("apps", cmd_apps, "list installed apps")
    s.add_argument("filter", nargs="?")

    s = add("launch", cmd_launch, "launch an app by bundle id")
    s.add_argument("bundleid")

    s = add("button", cmd_button, "press a hardware button")
    s.add_argument("name", choices=["home", "lock", "volume-up", "volume-down", "power"])
    s.add_argument("state", nargs="?", default="press", choices=["press", "down", "up", "canceled"])

    add("wda-check", cmd_wda_check, "is the installed WebDriverAgent runnable?")
    s = add("wda-start", cmd_wda_start, "start WDA via go-ios and wait for it")
    s.add_argument("--port", type=int, default=8100)
    s = add("tap", cmd_tap, "tap (tier 2, needs WDA)")
    s.add_argument("x", type=int)
    s.add_argument("y", type=int)
    s = add("type", cmd_type, "type text (tier 2, needs WDA)")
    s.add_argument("text")
    s = add("swipe", cmd_swipe, "swipe (tier 2, needs WDA)")
    for f in ("from_x", "from_y", "to_x", "to_y"):
        s.add_argument("--" + f.replace("_", "-"), type=int, required=True)
    s.add_argument("--duration", default=None)
    s = add("ui-source", cmd_ui_source, "dump WDA element source XML (tier 2)")
    s.add_argument("out", nargs="?")
    add("ui-size", cmd_ui_size, "screen size via WDA (tier 2)")

    return p


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] in ("help", "-h", "--help"):
        build_parser().print_help()
        return 0
    a = build_parser().parse_args()
    return a.func(a)


if __name__ == "__main__":
    raise SystemExit(main())
