import struct
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
out = HERE / "sample_btsnoop.log"
EPOCH = 0x00E03AB44A623800
now = int(datetime.now(timezone.utc).timestamp() * 1e6) + EPOCH

# 每条记录 payload = 1 字节 H4 类型 + HCI 报文；btsnoop 头 datalink 必须是 1002
h4_cmd = bytes.fromhex("01" "0504" "0d" "665544332211" "18cc" "00" "01" "000000")   # Create Connection
h4_evt = bytes.fromhex("04" "0e" "04" "01" "0504" "00")                              # Command Complete
h4_acl = bytes.fromhex("02" "4030" "0b00" "0100" "0102030405")                       # ACL data

recs = [(2, h4_cmd), (3, h4_evt), (0, h4_acl), (1, h4_acl)]

with open(out, "wb") as f:
    f.write(b"btsnoop\x00")
    f.write(struct.pack(">II", 1, 1002))
    for i, (flags, data) in enumerate(recs):
        f.write(struct.pack(">IIIiQ", len(data), len(data), flags, 0, now + i * 1_000_000))
        f.write(data)
print("written", out, out.stat().st_size, "B")

script = HERE.parent / "scripts" / "hci_android.py"
print(subprocess.run([sys.executable, str(script), "info", str(out)],
                     capture_output=True, text=True).stdout)

ec = r"C:\Program Files\Wireshark\editcap.exe"
ts = r"C:\Program Files\Wireshark\tshark.exe"
png = out.with_suffix(".pcapng")
png.unlink(missing_ok=True)
r = subprocess.run([ec, "-F", "pcapng", str(out), str(png)], capture_output=True, text=True)
print("editcap rc", r.returncode, "size", png.stat().st_size if png.exists() else "-")
r2 = subprocess.run([ts, "-r", str(png), "-T", "fields", "-e", "frame.number",
                     "-e", "_ws.col.Protocol", "-e", "_ws.col.Info"], capture_output=True, text=True)
print("tshark(pcapng) rc", r2.returncode)
print(r2.stdout or r2.stderr)
r3 = subprocess.run([ts, "-r", str(out), "-T", "fields", "-e", "frame.number",
                     "-e", "_ws.col.Protocol"], capture_output=True, text=True)
print("tshark(btsnoop) rc", r3.returncode)
print(r3.stdout or r3.stderr)
