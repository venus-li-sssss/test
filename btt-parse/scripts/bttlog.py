#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ellisys .btt 空口抓包 纯脚本解析器（BLE 广播段，不依赖 Ellisys 界面/官方 SDK）

用法：
    py -3 bttlog.py info    <trace.btt> [--out DIR]        # 汇总 + per_second.csv / devices.csv / summary.json
    py -3 bttlog.py sec     <trace.btt> [--from HH:MM:SS] [--to HH:MM:SS]   # 逐秒包数（可只看一段）
    py -3 bttlog.py devices <trace.btt> [--top 30]         # 广播设备排行（地址/名称/包数/首末次）
    py -3 bttlog.py inc     <trace.btt> --at HH:MM:SS [--win 60]            # 事故窗口放大 + 前后对比

可选：
    --start "YYYY-MM-DD HH:MM:SS"  文件名不含时间时手动给采集起始时刻
    --limit-mb N                   只扫前 N MB（大文件试跑用）
"""
import argparse
import collections
import csv
import datetime as dt
import json
import mmap
import os
import re
import struct
import sys

ADV_AA = b"\xd6\xbe\x89\x8e"          # BLE 广播接入地址（小端）
TS_OFF = 7                            # 时间戳字段 = AA 前 18 字节，即记录起始 +7，单位 100ns
AA_OFF = 25                           # AA 相对记录起始的偏移
STRIDES = (33, 29, 37, 25)            # 记录长度 = STRIDES[i] + len；不同文件版本不同，逐个试探


# ---------- 记录层 ----------
def rec_ok(b, s, sz):
    """记录头校验：由此判断 s 是否是合法记录起点"""
    if s < 0 or s + 33 > sz:
        return False
    if b[s] or b[s + 2] or b[s + 3] or b[s + 4]:
        return False
    if b[s + 12]:
        return False
    if b[s + 17] or b[s + 18] or b[s + 19] or b[s + 20]:
        return False
    return 0 < b[s + 1] <= 250


def find_start(b, sz):
    i = b.find(ADV_AA, 0)
    while i >= 0:
        s = i - AA_OFF
        if rec_ok(b, s, sz):
            return s
        i = b.find(ADV_AA, i + 1)
    return None


def walk(b, sz, s0):
    """顺序走记录；步长自适应，失配时用下一个 AA 重同步"""
    recs = []
    p = s0
    last = s0
    while p + 33 <= sz:
        if rec_ok(b, p, sz):
            n = b[p + 1]
            nxt = None
            for base in STRIDES:
                if rec_ok(b, p + base + n, sz):
                    nxt = p + base + n
                    break
            recs.append((p, n))
            last = p
            p = nxt if nxt is not None else p + 33 + n
        else:
            j = b.find(ADV_AA, p + 1)
            found = False
            while j >= 0:
                cand = j - AA_OFF
                if cand > p and rec_ok(b, cand, sz):
                    p = cand
                    found = True
                    break
                j = b.find(ADV_AA, j + 1)
            if not found:
                break
    return recs, last


# ---------- 时间层 ----------
def start_time_from_name(path):
    m = re.search(r"(\d{8})_(\d{6})", os.path.basename(path))
    if not m:
        return None
    return dt.datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S")


def timestamps(b, recs):
    """u32 @ +7，100ns 单位；2^32 回绕周期 429.5s；非单调记录丢弃"""
    ts, keep, base, prev = [], [], 0, None
    for p, n in recs:
        v = struct.unpack_from("<I", b, p + TS_OFF)[0]
        if prev is not None and v < prev - 2 ** 31:
            base += 2 ** 32
        t = base + v
        if ts and t < ts[-1]:
            continue
        ts.append(t)
        keep.append((p, n))
        prev = v
    return keep, ts


# ---------- PDU 层 ----------
def ad_walk(pdu, off):
    n, i, name, flags, cnt = len(pdu), off, "", None, 0
    while i < n:
        L = pdu[i]
        if L == 0:
            i += 1
            continue
        if i + 1 + L > n:
            # 新版 .btt 的 AD 列表后可能带 1~2 字节尾部（如 RSSI），允许小尾差
            if cnt > 0 and (n - i) <= 2:
                break
            return False, "", None
        t = pdu[i + 1]
        val = pdu[i + 2:i + 1 + L]
        if t in (0x08, 0x09) and not name and val and all(32 <= c < 127 for c in val):
            name = val.decode("ascii", "ignore")
        if t == 0x01 and val:
            flags = val[0]
        i += 1 + L
        cnt += 1
    return (cnt > 0), name, flags


def parse_adv(pdu):
    """AD 起始偏移不固定：找第一个能恰好解析到末尾的偏移；AdvA 取其前 6 字节"""
    for off in (12, 11, 13, 10, 14, 15):
        if off - 6 < 0 or off >= len(pdu):
            continue
        ok, name, flags = ad_walk(pdu, off)
        if ok:
            return {"advA": pdu[off - 6:off], "name": name, "flags": flags, "ad_off": off}
    return None


def mac(bs):
    return ":".join("%02X" % c for c in reversed(bs))


# ---------- 主流程 ----------
def load(path, limit_mb=None):
    fh = open(path, "rb")
    mm = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
    sz = len(mm)
    if limit_mb:
        sz = min(sz, limit_mb * 1024 * 1024)
    s0 = find_start(mm, sz)
    if s0 is None:
        raise SystemExit("找不到记录起点（不是 BLE 广播抓包？BR/EDR 抓包无广播 AA）")
    recs, last = walk(mm, sz, s0)
    keep, ts = timestamps(mm, recs)
    if not ts:
        raise SystemExit("没有有效记录")
    per = collections.Counter()
    dev = {}
    for (p, n), t in zip(keep, ts):
        sec = int(round((t - ts[0]) / 1e7))
        per[sec] += 1
        if mm[p + AA_OFF:p + AA_OFF + 4] != ADV_AA:
            continue
        pdu = mm[p + AA_OFF + 4:p + AA_OFF + 4 + n]
        if len(pdu) < 12:
            continue
        info = parse_adv(pdu)
        if info is None:
            continue
        a = mac(info["advA"])
        d = dev.setdefault(a, {"mac": a, "name": "", "n": 0, "first": sec, "last": sec})
        d["n"] += 1
        d["last"] = sec
        if not d["name"] and info["name"]:
            d["name"] = info["name"]
    nsec = max(per) + 1
    arr = [per.get(s, 0) for s in range(nsec)]
    return {"mm": mm, "size": sz, "scanned_to": last, "arr": arr, "dev": dev,
            "seconds": nsec, "first_ts": ts[0], "span_s": (ts[-1] - ts[0]) / 1e7}


def gaps(arr, min_len=1):
    out, s = [], 0
    while s < len(arr):
        if arr[s] == 0:
            e = s
            while e < len(arr) and arr[e] == 0:
                e += 1
            if e - s >= min_len:
                out.append((s, e - 1))
            s = e
        else:
            s += 1
    return out


def median(v):
    v = sorted(v)
    return v[len(v) // 2] if v else 0


def clock(base, sec):
    return (base + dt.timedelta(seconds=sec)).strftime("%H:%M:%S") if base else str(sec)


def cmd_info(args):
    r = load(args.file, args.limit_mb)
    arr, nsec = r["arr"], r["seconds"]
    base = args.start and dt.datetime.strptime(args.start, "%Y-%m-%d %H:%M:%S") or start_time_from_name(args.file)
    med = median(arr)
    dips = [(i, arr[i]) for i in range(nsec) if med and arr[i] < 0.4 * med]
    out = args.out or os.path.splitext(args.file)[0] + "_parsed"
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "per_second.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["时间", "相对秒", "包数", "占中位比"])
        for s in range(nsec):
            w.writerow([clock(base, s), s, arr[s], "%.2f" % (arr[s] / med) if med else ""])
    with open(os.path.join(out, "devices.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["设备地址", "名称", "广播包数", "首次", "末次"])
        for d in sorted(r["dev"].values(), key=lambda x: -x["n"]):
            w.writerow([d["mac"], d["name"], d["n"], clock(base, d["first"]), clock(base, d["last"])])
    summ = {
        "file": args.file, "file_mb": round(r["size"] / 1048576, 1),
        "parsed_to_mb": round(r["scanned_to"] / 1048576, 1),
        "start_time": base.strftime("%Y-%m-%d %H:%M:%S") if base else None,
        "records": sum(arr), "seconds": nsec, "avg_pps": round(sum(arr) / max(1, nsec), 1),
        "median_pps": med, "peak_pps": max(arr), "peak_at": clock(base, arr.index(max(arr))),
        "zero_gaps": [{"from": clock(base, a), "to": clock(base, b), "len": b - a + 1} for a, b in gaps(arr)],
        "dips": [{"at": clock(base, i), "pps": v, "pct": round(v / med, 2)} for i, v in dips[:50]],
        "devices": len(r["dev"]),
        "top_devices": [{"mac": d["mac"], "name": d["name"], "n": d["n"]}
                        for d in sorted(r["dev"].values(), key=lambda x: -x["n"])[:30]],
        "per_sec": arr,
    }
    json.dump(summ, open(os.path.join(out, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("文件 %.1f MB，解析到 %.1f MB；记录 %d 条 / %d 秒" % (summ["file_mb"], summ["parsed_to_mb"], summ["records"], nsec))
    if base:
        print("时间轴：%s 起 %d 秒（至 %s）" % (base.strftime("%H:%M:%S"), nsec, clock(base, nsec - 1)))
    print("平均 %.0f 包/秒，中位 %d，峰值 %d @ %s；0 包秒 %d 个，低谷 %d 个；设备 %d 个"
          % (summ["avg_pps"], med, max(arr), summ["peak_at"], len(summ["zero_gaps"]), len(dips), len(r["dev"])))
    print("产物：%s" % out)
    return summ


def _hm(s):
    h, m, sec = [int(x) for x in s.split(":")]
    return h * 3600 + m * 60 + sec


def rel_index(hms, base):
    """HH:MM:SS（墙钟）→ 相对采集起点的秒序号"""
    if base is None:
        return _hm(hms)
    d = _hm(hms) - (base.hour * 3600 + base.minute * 60 + base.second)
    if d < -43200:
        d += 86400          # 跨零点
    return d


def cmd_sec(args):
    r = load(args.file, args.limit_mb)
    arr = r["arr"]
    base = args.start and dt.datetime.strptime(args.start, "%Y-%m-%d %H:%M:%S") or start_time_from_name(args.file)
    med = median(arr)
    lo = rel_index(args.frm, base) if args.frm else 0
    hi = rel_index(args.to, base) if args.to else len(arr)
    print("窗口：%s ~ %s（相对秒 %d~%d，全程 %d 秒，中位 %d 包/秒）"
          % (args.frm or clock(base, 0), args.to or clock(base, len(arr) - 1), lo, hi, len(arr), med))
    for s in range(max(0, lo), min(len(arr), hi)):
        bar = "#" * int(60 * arr[s] / max(1, max(arr)))
        print("%s %5d  %5d  %5.0f%%  %s" % (clock(base, s), s, arr[s], 100.0 * arr[s] / med if med else 0, bar))


def cmd_devices(args):
    r = load(args.file, args.limit_mb)
    base = args.start and dt.datetime.strptime(args.start, "%Y-%m-%d %H:%M:%S") or start_time_from_name(args.file)
    rows = sorted(r["dev"].values(), key=lambda x: -x["n"])[:args.top]
    for d in rows:
        print("%-18s %-16s %6d  %s~%s" % (d["mac"], d["name"] or "-", d["n"], clock(base, d["first"]), clock(base, d["last"])))


def cmd_inc(args):
    """事故窗口：--at 前后各 --win 秒逐秒 + 事故前/后 同长度 设备包量对比"""
    r = load(args.file, args.limit_mb)
    arr, base = r["arr"], (args.start and dt.datetime.strptime(args.start, "%Y-%m-%d %H:%M:%S")
                           or start_time_from_name(args.file))
    med = median(arr)
    at = rel_index(args.at, base)
    w = args.win
    print("== 窗口 %s 前后各 %d 秒（中位 %d 包/秒）==" % (args.at, w, med))
    for s in range(max(0, at - w), min(len(arr), at + w + 1)):
        mark = "  <== 事故点" if s == at else ""
        print("%s %5d  %5d  %5.0f%%%s" % (clock(base, s), s, arr[s], 100.0 * arr[s] / med if med else 0, mark))
    print("\n0 包秒（全程）：%s" % [(clock(base, a), clock(base, b)) for a, b in gaps(arr)][:20])
    print("全程最低谷：%s" % sorted([(v, clock(base, i)) for i, v in enumerate(arr) if med])[:10])


def main():
    ap = argparse.ArgumentParser(add_help=True)
    sub = ap.add_subparsers(dest="cmd")
    for name in ("info", "sec", "devices", "inc"):
        p = sub.add_parser(name)
        p.add_argument("file")
        p.add_argument("--start")
        p.add_argument("--limit-mb", type=int, default=None)
        if name == "info":
            p.add_argument("--out")
        if name == "sec":
            p.add_argument("--from", dest="frm")
            p.add_argument("--to")
        if name == "devices":
            p.add_argument("--top", type=int, default=30)
        if name == "inc":
            p.add_argument("--at", required=True)
            p.add_argument("--win", type=int, default=60)
    args = ap.parse_args()
    if not args.cmd:
        ap.print_help()
        return
    {"info": cmd_info, "sec": cmd_sec, "devices": cmd_devices, "inc": cmd_inc}[args.cmd](args)


if __name__ == "__main__":
    main()
