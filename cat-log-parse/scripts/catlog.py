"""CATStudio 离线日志（.icl + .ild）纯脚本解析器。

不依赖 CATStudio 图形界面，直接按逆向出的私有容器格式读记录：
  .ild  16B 头 + N×16B 索引 {seq, 0, offset, len}
  .icl  4B 文件头 + 记录流，记录 = 18B 常量头 + min(u16@+18) + sec(u16@+20)
        + ch(u16@+22) + plen(u32@+24) + payload(@+28) + FE070000 + seq + 9B
  文本类载荷 = 12B 头（tick u32@+8）+ ASCII 正文 + NUL

注意：记录里的时间是「分」「秒」两个字段，小时不在记录里（取文件名/证据包登记的起始小时，
      minute 回绕时自动 +1 小时）。不传 --hour 就按 MM:SS 显示。

子命令：stats / validate / volume / texts / timeline / grep / dump
"""
import argparse
import json
import mmap
import os
import re
import struct
import sys
import collections

TEXT_RE = re.compile(rb"[\x20-\x7e\t]{4,}")


class CatLog:
    def __init__(self, icl, ild, hour=None):
        self.icl_path, self.ild_path = icl, ild
        self.hour = hour                     # 基准小时，None = 只显示 MM:SS
        with open(ild, "rb") as f:
            self.ild = f.read()
        if self.ild[:4] != b"ILD\x00":
            raise SystemExit("不是 .ild 索引文件（缺 ILD 魔数）：%s" % ild)
        self.n = (len(self.ild) - 16) // 16
        self._fi = open(icl, "rb")
        self.mm = mmap.mmap(self._fi.fileno(), 0, access=mmap.ACCESS_READ)
        self._prev_min = None
        self._carry = 0

    def close(self):
        for h in (self.mm, self._fi):
            try:
                h.close()
            except Exception:
                pass

    def raw(self, i):
        return struct.unpack_from("<IIII", self.ild, 16 + i * 16)

    def rec(self, i):
        seq, _, off, ln = self.raw(i)
        r = dict(i=i, seq=seq, min=0, sec=0, ch=0, plen=0, off=off, len=ln, tick=None, text=None)
        if ln >= 28:
            r["min"] = self.mm[off + 18] | (self.mm[off + 19] << 8)
            r["sec"] = self.mm[off + 20] | (self.mm[off + 21] << 8)
            r["ch"] = self.mm[off + 22] | (self.mm[off + 23] << 8)
            r["plen"] = struct.unpack_from("<I", self.mm, off + 24)[0]
            if r["plen"] >= 14 and 28 + r["plen"] <= ln:
                payload = self.mm[off + 28:off + 28 + r["plen"]]
                body = payload[12:]
                if body and 32 <= body[0] < 127:
                    m = TEXT_RE.match(body)
                    if m:
                        r["text"] = m.group().decode("ascii", "replace").strip("\x00 \t")
                        r["tick"] = struct.unpack_from("<I", payload, 8)[0]
        return r

    # ---- 时间 ----
    def abs_sec(self, r):
        if r["min"] < 0 or r["sec"] > 59:
            return r["min"] * 60 + r["sec"]
        return (self.hour or 0) * 3600 + self._carry * 3600 + r["min"] * 60 + r["sec"]

    def stamp(self, r):
        s = self.abs_sec(r)
        if self.hour is None:
            return "%02d:%02d" % ((r["min"] + r["sec"] // 60) % 60, r["sec"] % 60)
        s %= 86400
        return "%02d:%02d:%02d" % (s // 3600, (s // 60) % 60, s % 60)

    def stamp_k(self, k):
        """k = 绝对秒（统计用的分钟索引 * 60）"""
        if self.hour is None:
            k %= 3600
        k %= 86400
        return "%02d:%02d" % (k // 60, k % 60) if self.hour is None else "%02d:%02d:%02d" % (k // 3600, (k // 60) % 60, k % 60)

    def scan(self):
        """按时间顺序产出记录，带 abs（绝对秒）。minute 回绕自动进位。"""
        self._carry = 0
        self._prev_min = None
        for i in range(self.n):
            r = self.rec(i)
            if r["min"] < 0:
                r["abs"] = 0
                yield r
                continue
            if self._prev_min is not None and r["min"] < self._prev_min - 20:
                self._carry += 1
            self._prev_min = r["min"]
            r["abs"] = (self.hour or 0) * 3600 + self._carry * 3600 + r["min"] * 60 + r["sec"]
            yield r


def _fmt(r, hour_given):
    t = r["min"] * 60 + r["sec"]
    if hour_given:
        s = r["abs"] % 86400
        ts = "%02d:%02d:%02d" % (s // 3600, (s // 60) % 60, s % 60)
    else:
        ts = "%02d:%02d" % (t // 60, t % 60)
    return "%s\t#%d\tch=%d\ttick=%s\t%s" % (ts, r["i"], r["ch"],
                                            r["tick"] if r["tick"] is not None else "-", r["text"])


def cmd_stats(log, a):
    per_sec, text_sec, chans = collections.Counter(), collections.Counter(), collections.Counter()
    gaps, restarts = [], []
    prev_abs = prev_i = prev_tick = None
    text_total = 0
    first = last = None
    for r in log.scan():
        k = r["abs"]
        per_sec[k] += 1
        chans[r["ch"]] += 1
        first = k if first is None else first
        last = k
        if r["text"]:
            text_total += 1
            text_sec[k] += 1
            if prev_tick is not None and r["tick"] < prev_tick - 100000:
                restarts.append((k, prev_tick, r["tick"]))
            prev_tick = r["tick"]
        if prev_abs is not None and k - prev_abs > 1:
            gaps.append((prev_abs, k, prev_i, r["i"]))
        prev_abs, prev_i = k, r["i"]

    print("文件        : %s" % os.path.basename(log.icl_path))
    print("记录总数    : %d" % log.n)
    print("覆盖时段    : %s – %s（%d 秒）" % (log.stamp_k(first), log.stamp_k(last), last - first + 1))
    print("含文本记录  : %d (%.1f%%)" % (text_total, 100.0 * text_total / max(log.n, 1)))
    pk = max(per_sec.items(), key=lambda x: x[1])
    print("峰值速率    : %d 条/秒 @ %s" % (pk[1], log.stamp_k(pk[0])))
    print("通道数      : %d（0-1023 区间，是通道/流 ID，不是消息码）" % len(chans))
    print("秒级空洞    : %d 处%s" % (len(gaps), "（时间轴连续）" if not gaps else ""))
    for g1, g2, r1, r2 in gaps[:20]:
        print("   %s → %s  空 %d 秒  记录 #%d → #%d" % (log.stamp_k(g1), log.stamp_k(g2), g2 - g1 - 1, r1, r2))
    print("tick 复位   : %d 次（= CP 侧复位重启）" % len(restarts))
    for k, a1, b1 in restarts[:20]:
        print("   %s  tick %d → %d" % (log.stamp_k(k), a1, b1))
    if a.json:
        json.dump({"file": os.path.basename(log.icl_path), "records": log.n, "texts": text_total,
                   "span": [log.stamp_k(first), log.stamp_k(last)], "seconds": last - first + 1,
                   "peak": {"at": log.stamp_k(pk[0]), "n": pk[1]},
                   "gaps": [{"from": log.stamp_k(g1), "to": log.stamp_k(g2), "sec": g2 - g1 - 1,
                             "rec_from": r1, "rec_to": r2} for g1, g2, r1, r2 in gaps],
                   "restarts": [{"at": log.stamp_k(k), "from": a1, "to": b1} for k, a1, b1 in restarts]},
                  open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("JSON 已写   : %s" % a.json)


def cmd_validate(log, a):
    bad_off = bad_len = bad_magic = 0
    prev_end = None
    for i in range(log.n):
        seq, _, off, ln = log.raw(i)
        if prev_end is not None and off != prev_end:
            bad_off += 1
        prev_end = off + ln
        if ln >= 45:
            if 28 + struct.unpack_from("<I", log.mm, off + 24)[0] + 17 != ln:
                bad_len += 1
            if log.mm[off:off + 4] != b"\x01\x00\x00\x00":
                bad_magic += 1
    print("索引链断裂   : %d（应为 0）" % bad_off)
    print("记录长度不符 : %d" % bad_len)
    print("记录头魔数异常: %d" % bad_magic)
    print("结论         : %s" % ("OK，可按本文档结构解析" if not (bad_off or bad_len or bad_magic) else "结构有异，先看 dump 原始字节"))


def cmd_volume(log, a):
    per_sec, text_sec = collections.Counter(), collections.Counter()
    for r in log.scan():
        per_sec[r["abs"]] += 1
        if r["text"]:
            text_sec[r["abs"]] += 1
    ks = sorted(per_sec)
    with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
        f.write("时间,记录数,含文本行\n")
        for k in range(ks[0], ks[-1] + 1):
            f.write("%s,%d,%d\n" % (log.stamp_k(k), per_sec.get(k, 0), text_sec.get(k, 0)))
    print("逐秒吞吐已写 : %s（%d 行）" % (a.out, ks[-1] - ks[0] + 1))


def cmd_texts(log, a):
    n = 0
    with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
        f.write("时间\t记录号\t通道\ttick\t文本\n")
        for r in log.scan():
            if r["text"]:
                f.write(_fmt(r, log.hour is not None) + "\n")
                n += 1
    print("文本行已写   : %s（%d 行）" % (a.out, n))


def _parse_abs(s, hour_given, base_hour, is_end=False):
    """与显示格式一致：有 --hour 时按 HH:MM[:SS]，否则按 MM:SS。返回绝对秒。
    is_end=True 且只写到「分」时，取该分钟的最后一秒（含整分钟）。"""
    parts = [int(x) for x in re.findall(r"\d+", s)]
    if hour_given:
        if len(parts) == 2:
            v = parts[0] * 3600 + parts[1] * 60
            return v + 59 if is_end else v
        if len(parts) == 3:
            return parts[0] * 3600 + parts[1] * 60 + parts[2]
        raise SystemExit("带 --hour 时时间写 HH:MM 或 HH:MM:SS：%s" % s)
    if len(parts) == 1:
        v = parts[0] * 60
        return v + 59 if is_end else v
    if len(parts) == 2:
        v = (base_hour or 0) * 3600 + parts[0] * 60 + parts[1]
        return v
    raise SystemExit("时间写 MM:SS：%s" % s)


def cmd_timeline(log, a):
    lo = _parse_abs(a.start, log.hour is not None, log.hour)
    hi = _parse_abs(a.end, log.hour is not None, log.hour, is_end=True)
    if hi < lo:
        lo, hi = hi, lo
    n = 0
    out = open(a.out, "w", encoding="utf-8-sig", newline="") if a.out else sys.stdout
    if a.out:
        out.write("时间\t记录号\t通道\ttick\t文本\n")
    for r in log.scan():
        if lo <= r["abs"] <= hi and (r["text"] or a.all):
            out.write(_fmt(r, log.hour is not None) + "\n")
            n += 1
    if a.out:
        out.close()
        print("窗口文本     : %d 行 → %s" % (n, a.out))
    else:
        print("窗口文本     : %d 行" % n)


def cmd_grep(log, a):
    pat = re.compile(a.key, re.I)
    hits, rows = collections.Counter(), []
    for r in log.scan():
        if r["text"] and pat.search(r["text"]):
            hits[r["text"][:110]] += 1
            rows.append(r)
    for t, c in hits.most_common(a.limit):
        print("x%-5d %s" % (c, t))
    print("命中合计     : %d 条 / %d 种" % (len(rows), len(hits)))
    if a.out:
        with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
            f.write("时间\t记录号\t通道\ttick\t文本\n")
            for r in rows:
                f.write(_fmt(r, log.hour is not None) + "\n")
        print("明细已写     : %s" % a.out)


def cmd_dump(log, a):
    lo = _parse_abs(a.start, log.hour is not None, log.hour)
    hi = _parse_abs(a.end, log.hour is not None, log.hour, is_end=True)
    shown = 0
    for r in log.scan():
        if not (lo <= r["abs"] <= hi) or (a.text_only and not r["text"]):
            continue
        payload = log.mm[r["off"] + 28:r["off"] + 28 + r["plen"]]
        print("#%d %s ch=%d plen=%d\n  %s" % (r["i"], _fmt(r, log.hour is not None).split("\t")[0],
                                             r["ch"], r["plen"], payload[:a.bytes].hex(" ")))
        shown += 1
        if shown >= a.limit:
            break


def main():
    ap = argparse.ArgumentParser(description="CATStudio .icl/.ild 离线解析（纯脚本，不用 GUI）")
    ap.add_argument("icl")
    ap.add_argument("ild")
    ap.add_argument("--hour", type=int, default=None, help="起始小时，如 10；不传则只显示 MM:SS")
    ap.add_argument("--json", help="stats 的 JSON 输出路径")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("stats")
    sub.add_parser("validate")
    p = sub.add_parser("volume"); p.add_argument("-o", "--out", required=True)
    p = sub.add_parser("texts"); p.add_argument("-o", "--out", required=True)
    p = sub.add_parser("timeline")
    p.add_argument("--from", dest="start", required=True)
    p.add_argument("--to", dest="end", required=True)
    p.add_argument("--all", action="store_true", help="连无文本的二进制记录也列")
    p.add_argument("-o", "--out")
    p = sub.add_parser("grep")
    p.add_argument("-k", "--key", required=True, help="正则，如 'BT_MGR|Xmodem'")
    p.add_argument("--limit", type=int, default=30)
    p.add_argument("-o", "--out")
    p = sub.add_parser("dump")
    p.add_argument("--from", dest="start", required=True)
    p.add_argument("--to", dest="end", required=True)
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--bytes", type=int, default=64)
    p.add_argument("--text-only", action="store_true")

    a = ap.parse_args()
    for p in (a.icl, a.ild):
        if not os.path.exists(p):
            raise SystemExit("文件不存在：%s" % p)
    log = CatLog(a.icl, a.ild, a.hour)
    try:
        {"stats": cmd_stats, "validate": cmd_validate, "volume": cmd_volume, "texts": cmd_texts,
         "timeline": cmd_timeline, "grep": cmd_grep, "dump": cmd_dump}[a.cmd](log, a)
    finally:
        log.close()


if __name__ == "__main__":
    main()
