# -*- coding: utf-8 -*-
"""
pmd3.py - run pymobiledevice3 on Windows, with two upstream issues patched.

Why this wrapper exists:

1. `pymobiledevice3.cli.developer` -> core_device -> services.crash_reports ->
   services.afc -> `import xonsh.main` -> xonsh/timings.py calls
   `resource.getrusage(resource.RUSAGE_SELF)` at module import time. Windows has no
   `resource.getrusage`, so EVERY `developer ...` subcommand crashes before it runs.
   Fix: stub the missing Unix bits.

2. pymobiledevice3 11.10.1 latent bug:
       async def select_devices_by_connection_type(connection_type: str, ...):
           return [d for d in await list_devices(...) if d.connection_type == connection_type]
   Callers pass `connection_type=None` to mean "no filter", but `d.connection_type == None`
   is always False, so the call returns []. This surfaces as
       Device not found: usbmux has no device matching udid ...
   on the RSD / CoreDevice code paths (e.g. `developer core-device ...`).
   Fix: treat None as "no filter".

Usage: identical to the pymobiledevice3 CLI, e.g.
    python pmd3.py developer accessibility list-items --udid <UDID> --userspace
    python pmd3.py developer core-device screen-capture screenshot out.png --userspace

On Windows you normally want `--userspace` on iOS 17+ device commands: it builds the
RemoteXPC tunnel in-process with a pure-Python network stack, so no admin is needed.
"""
import sys
import types

# --- 1. make `resource` usable on Windows ---
try:
    import resource  # type: ignore
except Exception:
    resource = types.ModuleType("resource")
    sys.modules["resource"] = resource

if not hasattr(resource, "getrusage"):
    resource.getrusage = lambda *a, **k: (0.0, 0.0)
if not hasattr(resource, "RUSAGE_SELF"):
    resource.RUSAGE_SELF = 0
if not hasattr(resource, "RUSAGE_CHILDREN"):
    resource.RUSAGE_CHILDREN = -1
if not hasattr(resource, "getrlimit"):
    resource.getrlimit = lambda *a, **k: (0, 0)

# --- 2. patch the usbmux "connection_type=None" bug ---
try:
    from pymobiledevice3 import usbmux as _usbmux

    _orig_select_by_type = _usbmux.select_devices_by_connection_type

    async def _select_devices_by_connection_type(connection_type, usbmux_address=None):
        if connection_type is None:
            return await _usbmux.list_devices(usbmux_address=usbmux_address)
        return await _orig_select_by_type(connection_type, usbmux_address=usbmux_address)

    _usbmux.select_devices_by_connection_type = _select_devices_by_connection_type
except Exception as _e:  # pragma: no cover
    print("pmd3: patch skipped (%s)" % _e, file=sys.stderr)

sys.argv = ["pymobiledevice3"] + sys.argv[1:]

from pymobiledevice3.__main__ import main  # noqa: E402

if __name__ == "__main__":
    main()
