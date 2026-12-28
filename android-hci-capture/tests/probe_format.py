import struct
import subprocess
from datetime import datetime, timezone
from pathlib import Path

TS = int(datetime.now(timezone.utc).timestamp() * 1e6) + 0x00E03AB44A623800
TS_DIR = Path(r"C:\Users\venus.li\.qwenpaw\workspaces\default\android-hci-capture\tests")
TSHARK = r"C:\Program Files\Wireshark\tshark.exe"

# HCI Create Connection: type 0x01, opcode 0x0405, plen 0x0c, params...
h4_cmd = bytes.fromhex("01" "0504" "0c" "665544332211" "18cc" "00" "01" "0000")
# HCI Command Complete event
h4_evt = bytes.fromhex("04" "0e" "04" "01" "0504" "00")
# ACL data
h4_acl = bytes.fromhex("02" "4030" "0b00" "0100" "0102030405")


def build(path, datalink, with_phdr):
    with open(path, "wb") as f:
        f.write(b"btsnoop\x00")
        f.write(struct.pack(">II", 1, datalink))
        for i, (flags, payload) in enumerate([(2, h4_cmd), (3, h4_evt), (0, h4_acl), (1, h4_acl)]):
            phdr = struct.pack("<I", 0 if flags in (0, 2) else 1) if with_phdr else b""
            data = phdr + payload
            f.write(struct.pack(">IIIiQ", len(data), len(data), flags, 0, TS + i * 1_000_000))
            f.write(data)


for datalink in (1002, 100):
    for phdr in (False, True):
        p = TS_DIR / f"v_dl{datalink}_ph{int(phdr)}.log"
        build(p, datalink, phdr)
        r = subprocess.run([TSHARK, "-r", str(p), "-T", "fields", "-e", "frame.number",
                            "-e", "_ws.col.Protocol", "-e", "_ws.col.Info"],
                           capture_output=True, text=True)
        print(f"--- datalink={datalink} phdr={phdr} rc={r.returncode}")
        print((r.stdout or r.stderr).strip())
