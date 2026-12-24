#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""grab_logs.py — 根据压测脚本日志，把「错误轮次 / 指定事件 / 指定时间段」对应的
脚本日志 + 设备日志（CDC / CAT / DEBUG / com 串口）+ 截图，按轮次分包到输出目录。

典型用法（PowerShell / bash 通用）：
  # 1) 所有 FAIL 轮（status=FAIL 或 device_fails 非空）
  python grab_logs.py --script-log D:\\...\\run_20261221_210032.log --out D:\\...\\关闭打开感应解锁问题 --fail

  # 2) 指定轮次
  python grab_logs.py --script-log ...\\run_xxx.log --out D:\\工作\\第1903_2723轮 --rounds 1903,2723

  # 3) 按事件关键词（正则/关键字，命中任意一行即选该轮；多关键词用 | 分隔）
  python grab_logs.py --script-log ...\\run_xxx.log --out ... --event "转圈卡住|系统弹窗「连接不成功」"

  # 4) 按时间段选重叠轮次（可再叠加 --event 只取时间段内命中的轮次）
  python grab_logs.py --script-log ...\\run_xxx.log --out ... --since "2026-12-22 10:00:00" --until "2026-12-22 11:00:00"

  # 5) 只预览不落盘
  python grab_logs.py ... --fail --dry-run

日志目录约定（不传则用默认值，实际以本机为准）：
  --dev-log-dir  C:\\Users\\<user>\\Desktop\\logs       CDC_*.log / DEBUG_*.log / com*_*.log
  --cat-dir      D:\\CATStudio_V3_0_1_76\\Exec\\Bin Logs  CATStudio 的 "Log YYYY-MM-DD HH;MM;SS*.icl/.ild"
  --video-dir    <脚本日志目录>\\video\\run_<runid>\\round*.mp4 与 shots\\*.png（自动推导）

设计要点见 SKILL.md；脚本只读源日志，不修改任何原始文件；CAT 在同盘时用硬链接省空间。
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import shutil
import sys

TS_RE = re.compile(r'^\[(\d\d):(\d\d):(\d\d)\]')
DATE_TS_RE = re.compile(r'^\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d(?:\.\d+)?)\]')
ROUND_RE = re.compile(r'===== 第 (\d+) 轮')
RESULT_RE = re.compile(r'RESULT (\{.*\})\s*$')
SHOT_RE = re.compile(r'\[截图\]\s*(\S+)')
BAD_NAME_RE = re.compile(r'[\\/:*?"<>|\r\n]+')


def read_shared(path):
    """读正在被写入的日志：必须共享读。"""
    with open(path, 'rb') as f:
        data = f.read()
    for enc in ('utf-8-sig', 'utf-8', 'gbk'):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode('utf-8', errors='replace')


def parse_dt(s):
    s = s.strip().replace('/', '-')
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%d'):
        try:
            return dt.datetime.strptime(s, fmt)
        except ValueError:
            pass
    raise ValueError('无法解析时间: %r（格式 YYYY-MM-DD HH:MM:SS）' % s)


# ---------------------------------------------------------------- 脚本日志解析
def parse_script_log(path):
    text = read_shared(path)
    lines = text.splitlines()
    base = os.path.basename(path)
    m = re.search(r'run_(\d{8})_(\d{6})', base)
    if m:
        base_date = dt.datetime.strptime(m.group(1), '%Y%m%d').date()
    else:
        base_date = dt.datetime.fromtimestamp(os.path.getmtime(path)).date()

    rounds, order = {}, []
    cur = None
    last_date = base_date
    prev_clock = None
    last_dt = None
    for line in lines:
        tmatch = TS_RE.match(line)
        if tmatch:
            clock = dt.time(int(tmatch.group(1)), int(tmatch.group(2)), int(tmatch.group(3)))
            cur_sec = int(tmatch.group(1)) * 3600 + int(tmatch.group(2)) * 60 + int(tmatch.group(3))
            if prev_clock is not None:
                prev_sec = prev_clock.hour * 3600 + prev_clock.minute * 60 + prev_clock.second
                if prev_sec - cur_sec > 12 * 3600:   # 时钟往回跳超过 12h = 跨天
                    last_date = last_date + dt.timedelta(days=1)
            prev_clock = clock
            last_dt = dt.datetime.combine(last_date, clock)
        rm = ROUND_RE.search(line)
        if rm:
            cur = int(rm.group(1))
            order.append(cur)
            rounds[cur] = {'round': cur, 'start': last_dt, 'end': last_dt, 'lines': [],
                           'result': None, 'lines_starts': []}
        if cur is not None:
            rounds[cur]['lines'].append(line)
            if last_dt is not None:
                rounds[cur]['lines_starts'].append(last_dt)
                if last_dt > rounds[cur]['end']:
                    rounds[cur]['end'] = last_dt
            jm = RESULT_RE.search(line)
            if jm:
                try:
                    r = json.loads(jm.group(1))
                    rounds[cur]['result'] = r
                    if last_dt is not None:
                        rounds[cur]['end'] = last_dt
                except Exception:
                    pass
    # 结束时间优先取 RESULT 时刻（若存在），否则最后一个时间戳
    for r in rounds.values():
        r['start'] = r['start'] or r['end']
    return text, lines, rounds, order


def classify(rounds, order, args):
    """返回 [(round_no, tag, note)]；tag 用于文件夹名。"""
    chosen = []
    event_re = None
    if args.event:
        event_re = re.compile(args.event)
    since = parse_dt(args.since) if args.since else None
    until = parse_dt(args.until) if args.until else None
    only = None
    if args.rounds:
        only = set()
        for part in args.rounds.replace('，', ',').split(','):
            part = part.strip()
            if not part:
                continue
            if '-' in part:
                a, b = part.split('-', 1)
                only.update(range(int(a), int(b) + 1))
            else:
                only.add(int(part))

    for rn in order:
        r = rounds[rn]
        hit_reasons = []
        if only is not None and rn not in only:
            continue
        if since or until:
            if r['end'] < since if since else False:
                continue
            if r['start'] > until if until else False:
                continue
            if only is None and not args.fail and not args.event and not args.all:
                hit_reasons.append('时间段')
        if args.all:
            hit_reasons.append('全部')
        if args.fail:
            res = r['result'] or {}
            fails = res.get('device_fails') or []
            if res.get('status') == 'FAIL' or fails:
                hit_reasons.append('FAIL')
        if event_re is not None:
            hits = [l for l in r['lines'] if event_re.search(l)]
            if hits:
                hit_reasons.append(args.tag or '事件')
        if only is not None and not (args.fail or event_re is not None or args.all):
            hit_reasons.append(args.tag or '指定轮次')
        if not hit_reasons:
            continue
        # 文件夹 tag：优先 --tag，其次 FAIL-原因，其次命中关键词（截断）
        tag = args.tag
        if not tag:
            res = r['result'] or {}
            fails = res.get('device_fails') or []
            if res.get('status') == 'FAIL' or fails:
                tag = 'FAIL-' + (str(fails[0]) if fails else 'status_FAIL')
            elif event_re is not None:
                first_hit = None
                for l in r['lines']:
                    mm = event_re.search(l)
                    if mm:
                        first_hit = mm.group(0)
                        break
                tag = first_hit or '事件'
        if not tag:
            tag = '时间段' if (since or until) else '错误轮次'
        tag = BAD_NAME_RE.sub('_', str(tag)).strip(' ._')
        if len(tag) > 24:
            tag = tag[:24]
        chosen.append((rn, tag or '错误轮次'))
    return chosen


# ---------------------------------------------------------------- 设备日志覆盖区间
def build_cdc_index(dev_dir):
    out = []
    if not dev_dir or not os.path.isdir(dev_dir):
        return out
    for name in sorted(os.listdir(dev_dir)):
        if not re.match(r'^CDC_.*\.log$', name, re.I):
            continue
        p = os.path.join(dev_dir, name)
        start = end = None
        try:
            with open(p, 'rb') as f:
                head = f.read(8192).decode('utf-8', errors='replace')
                for line in head.splitlines():
                    mm = DATE_TS_RE.match(line)
                    if mm:
                        start = dt.datetime.strptime(mm.group(1)[:19], '%Y-%m-%d %H:%M:%S')
                        break
                size = os.path.getsize(p)
                f.seek(max(0, size - 8192))
                tail = f.read().decode('utf-8', errors='replace')
                for line in reversed(tail.splitlines()):
                    mm = DATE_TS_RE.match(line)
                    if mm:
                        end = dt.datetime.strptime(mm.group(1)[:19], '%Y-%m-%d %H:%M:%S')
                        break
        except OSError:
            continue
        if start is None:
            m = re.search(r'CDC_(\d{8})_(\d{6})', name)
            if m:
                start = dt.datetime.strptime(m.group(1) + m.group(2), '%Y%m%d%H%M%S')
        out.append({'path': p, 'name': name, 'start': start, 'end': end or start, 'size': os.path.getsize(p)})
    return out


def build_cat_index(cat_dir):
    """CATStudio 每个会话是 'Log YYYY-MM-DD HH;MM;SS' + '_FileN'，同会话按 N 递增。
    覆盖区间用相邻文件 LastWriteTime 链：base 的开始=会话名时间，结束=mtime；
    FileN 的区间=[上一个文件的 end, 本文件 end]。0 字节文件跳过不推进。"""
    out = []
    if not cat_dir or not os.path.isdir(cat_dir):
        return out
    sessions = {}
    for name in os.listdir(cat_dir):
        m = re.match(r'^(Log (\d{4}-\d\d-\d\d \d\d;\d\d;\d\d))(?:\.|_File(\d+)\.)(icl|ild)$', name)
        if not m:
            continue
        prefix, tag, ext = m.group(1), int(m.group(3) or 0), m.group(4)
        p = os.path.join(cat_dir, name)
        sz = os.path.getsize(p)
        st = dt.datetime.fromtimestamp(os.path.getmtime(p))
        sessions.setdefault(prefix, {}).setdefault(tag, {})[ext] = {'path': p, 'size': sz, 'mtime': st}
    for prefix, tags in sessions.items():
        try:
            sess_start = dt.datetime.strptime(prefix[4:].replace(';', ':'), '%Y-%m-%d %H:%M:%S')
        except ValueError:
            sess_start = None
        prev_end = sess_start
        for tag in sorted(tags):
            pair = tags[tag]
            files = [v for v in pair.values() if v['size'] > 0]
            if not files:
                continue
            end = max(f['mtime'] for f in files)
            total = sum(f['size'] for f in pair.values())
            out.append({'prefix': prefix, 'tag': tag, 'pair': pair, 'start': prev_end or end, 'end': end, 'size': total})
            if prev_end is None or end > prev_end:
                prev_end = end
    out.sort(key=lambda x: (x['start'], x['end']))
    return out


def text_log_coverage(path):
    """读文本日志首尾 [YYYY-MM-DD HH:MM:SS.mmm] 时间戳。"""
    try:
        with open(path, 'rb') as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(0)
            head = f.read(65536).decode('utf-8', errors='replace')
            f.seek(max(0, size - 65536))
            tail = f.read().decode('utf-8', errors='replace')
    except OSError:
        return None, None
    start = end = None
    for line in head.splitlines():
        m = DATE_TS_RE.match(line)
        if m:
            start = dt.datetime.strptime(m.group(1)[:19], '%Y-%m-%d %H:%M:%S')
            break
    for line in reversed(tail.splitlines()):
        m = DATE_TS_RE.match(line)
        if m:
            end = dt.datetime.strptime(m.group(1)[:19], '%Y-%m-%d %H:%M:%S')
            break
    if start is None:
        m = re.search(r'(\d{8})_(\d{6})', os.path.basename(path))
        if m:
            try:
                start = dt.datetime.strptime(m.group(1) + m.group(2), '%Y%m%d%H%M%S')
            except ValueError:
                pass
    return start, end or start


def overlap(a1, a2, b1, b2):
    if a1 is None or b1 is None:
        return False
    a2 = a2 or a1
    b2 = b2 or b1
    return a2 >= b1 and a1 <= b2


def link_or_copy(src, dst):
    """同盘硬链接（省空间、内容一致），跨盘复制。"""
    try:
        if os.path.exists(dst):
            os.remove(dst)
        if os.path.splitdrive(os.path.abspath(src))[0].lower() == os.path.splitdrive(os.path.abspath(dst))[0].lower():
            os.link(src, dst)
        else:
            shutil.copy2(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def copy_file(src, dst):
    if os.path.exists(dst):
        os.remove(dst)
    shutil.copy2(src, dst)


def fmt(d):
    return d.strftime('%Y-%m-%d %H:%M:%S') if d else ''


def main():
    ap = argparse.ArgumentParser(description='按脚本日志错误轮次/事件/时间段抓取设备日志并分包')
    ap.add_argument('--script-log', required=True, help='压测脚本日志 run_YYYYMMDD_HHMMSS.log')
    ap.add_argument('--out', required=True, help='输出根目录（按轮次建子文件夹）')
    ap.add_argument('--fail', action='store_true', help='选 RESULT status=FAIL 或 device_fails 非空的轮次（默认）')
    ap.add_argument('--rounds', help='指定轮次/区间，如 1903,2723 或 26-30')
    ap.add_argument('--event', help='事件关键词/正则（命中轮次内任意一行即选该轮，多词用 |）')
    ap.add_argument('--since', help='开始时间 YYYY-MM-DD HH:MM:SS')
    ap.add_argument('--until', help='结束时间 YYYY-MM-DD HH:MM:SS')
    ap.add_argument('--all', action='store_true', help='全部轮次')
    ap.add_argument('--tag', help='文件夹 tag 后缀（默认自动：FAIL-原因 / 命中关键词）')
    ap.add_argument('--dev-log-dir', default=r'C:\Users\venus.li\Desktop\logs', help='CDC/DEBUG/com 日志目录')
    ap.add_argument('--cat-dir', default=r'D:\CATStudio_V3_0_1_76\Exec\Bin Logs', help='CATStudio 日志目录')
    ap.add_argument('--video-dir', help='录像目录 video\\run_<runid>（默认由脚本日志推导）')
    ap.add_argument('--no-cat', action='store_true', help='不抓 CAT')
    ap.add_argument('--no-cdc', action='store_true', help='不抓 CDC/DEBUG/com')
    ap.add_argument('--copy-cat', action='store_true', help='CAT 也复制（默认同盘硬链接）')
    ap.add_argument('--dry-run', action='store_true', help='只打印选中的轮次和日志命中情况，不写文件')
    args = ap.parse_args()

    if not any([args.fail, args.rounds, args.event, args.since, args.until, args.all]):
        args.fail = True

    script_log = os.path.abspath(args.script_log)
    out_root = os.path.abspath(args.out)
    video_dir = args.video_dir
    if not video_dir:
        m = re.search(r'(run_\d{8}_\d{6})', os.path.basename(script_log))
        if m:
            video_dir = os.path.join(os.path.dirname(script_log), 'video', m.group(1))

    text, lines, rounds, order = parse_script_log(script_log)
    chosen = classify(rounds, order, args)
    if not chosen:
        print('未选中任何轮次，请检查 --fail / --rounds / --event / --since/--until')
        return 2

    cdc_idx = [] if args.no_cdc else build_cdc_index(args.dev_log_dir)
    cat_idx = [] if args.no_cat else build_cat_index(args.cat_dir)
    # 其余文本设备日志（DEBUG/com）
    other_idx = []
    if not args.no_cdc and args.dev_log_dir and os.path.isdir(args.dev_log_dir):
        for name in sorted(os.listdir(args.dev_log_dir)):
            if re.match(r'^(DEBUG|com\d+|script_).*\.log$', name, re.I):
                p = os.path.join(args.dev_log_dir, name)
                s, e = text_log_coverage(p)
                other_idx.append({'path': p, 'name': name, 'start': s, 'end': e, 'size': os.path.getsize(p)})

    shots = []
    shots_dir = os.path.join(video_dir, 'shots') if video_dir else None
    if shots_dir and os.path.isdir(shots_dir):
        shots = sorted(os.listdir(shots_dir))

    print('脚本日志: %s' % script_log)
    print('解析到 %d 轮；选中 %d 轮：%s' % (len(order), len(chosen), ', '.join(str(c[0]) for c in chosen)))
    if args.dry_run:
        for rn, tag in chosen:
            r = rounds[rn]
            cdc = [c['name'] for c in cdc_idx if overlap(c['start'], c['end'], r['start'], r['end'])]
            cat = [c for c in cat_idx if overlap(c['start'], c['end'], r['start'], r['end'])]
            oth = [c['name'] for c in other_idx if overlap(c['start'], c['end'], r['start'], r['end'])]
            print('第%4d轮 %s ~ %s | %-22s | CDC %d | CAT %s | 其他 %s' % (
                rn, r['start'], r['end'].strftime('%H:%M:%S'), tag, len(cdc),
                ','.join('%s:%s' % (os.path.basename(c['prefix']).replace('Log ', ''), c['tag']) for c in cat) or '-',
                ','.join(oth) or '-'))
        return 0

    # ---------- 落盘 ----------
    stamp = dt.datetime.now().strftime('%Y%m%d_%H%M%S')
    raw_dir = os.path.join(out_root, '00_原始完整日志')
    os.makedirs(raw_dir, exist_ok=True)
    base = os.path.splitext(os.path.basename(script_log))[0]
    with open(os.path.join(raw_dir, '%s_快照_%s.log' % (base, stamp)), 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    json_path = os.path.join(os.path.dirname(script_log), base.replace('run_', 'ios_rounds_') + '.json')
    if os.path.exists(json_path):
        with open(os.path.join(raw_dir, '%s_快照_%s.json' % (os.path.basename(json_path)[:-5], stamp)), 'w', encoding='utf-8', newline='\n') as f:
            f.write(read_shared(json_path))

    index_rows = []
    for rn, tag in chosen:
        r = rounds[rn]
        st, en = r['start'], r['end']
        res = r['result'] or {}
        fails = res.get('device_fails') or []
        status = res.get('status') or '无RESULT/未结束'
        folder = '第%03d轮_%s-%s_%s' % (rn, st.strftime('%m%d_%H%M%S'), en.strftime('%H%M%S'), tag)
        rdir = os.path.join(out_root, folder)
        d_script = os.path.join(rdir, '01_脚本日志')
        d_dev = os.path.join(rdir, '02_设备日志')
        d_cat = os.path.join(d_dev, 'CAT日志')
        d_cdc = os.path.join(d_dev, 'CDC日志')
        d_dbg = os.path.join(d_dev, 'DEBUG日志')
        d_shot = os.path.join(rdir, '03_截图证据')
        for d in (d_script, d_cat, d_cdc, d_dbg, d_shot):
            os.makedirs(d, exist_ok=True)

        # 脚本片段
        with open(os.path.join(d_script, '%s_第%d轮.log' % (base, rn)), 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(r['lines']))

        # CDC
        cdc_sel = [c for c in cdc_idx if overlap(c['start'], c['end'], st, en)]
        for c in cdc_sel:
            copy_file(c['path'], os.path.join(d_cdc, c['name']))
        if not cdc_sel:
            with open(os.path.join(d_cdc, '无CDC日志_说明.txt'), 'w', encoding='utf-8') as f:
                f.write('设备日志目录 %s 中没有覆盖本轮时间窗（%s ~ %s）的 CDC_*.log。\n' % (args.dev_log_dir, fmt(st), fmt(en)))

        # CAT
        cat_sel = [c for c in cat_idx if overlap(c['start'], c['end'], st, en)]
        cat_names = []
        for c in cat_sel:
            for ext in ('icl', 'ild'):
                fobj = c['pair'].get(ext)
                if not fobj:
                    continue
                dst = os.path.join(d_cat, os.path.basename(fobj['path']))
                if args.copy_cat:
                    copy_file(fobj['path'], dst)
                else:
                    link_or_copy(fobj['path'], dst)
                cat_names.append(os.path.basename(fobj['path']))
        if not cat_sel:
            with open(os.path.join(d_cat, '无CAT日志_说明.txt'), 'w', encoding='utf-8') as f:
                f.write('CAT 目录 %s 中没有覆盖本轮时间窗（%s ~ %s）的抓包文件。\n' % (args.cat_dir, fmt(st), fmt(en)))
        else:
            last_cat_end = max(c['end'] for c in cat_sel)
            if last_cat_end < en:
                with open(os.path.join(d_cat, 'CAT覆盖不足_说明.txt'), 'w', encoding='utf-8') as f:
                    f.write('CAT 抓包仅覆盖到 %s，本轮结束于 %s；其后无 CAT 数据（常见原因：CATStudio 已停止/文件为空）。\n' % (fmt(last_cat_end), fmt(en)))

        # DEBUG / com
        dbg_sel = []
        for c in other_idx:
            if overlap(c['start'], c['end'], st, en):
                dbg_sel.append(c)
        for c in dbg_sel:
            copy_file(c['path'], os.path.join(d_dbg, c['name']))
        zero = [c['name'] for c in dbg_sel if c['size'] == 0]
        if not dbg_sel:
            with open(os.path.join(d_dbg, '无DEBUG日志_说明.txt'), 'w', encoding='utf-8') as f:
                f.write('设备日志目录 %s 中没有覆盖本轮时间窗（%s ~ %s）的 DEBUG/com 日志。\n' % (args.dev_log_dir, fmt(st), fmt(en)))

        # 截图：摘录里的 [截图] 路径 + 本轮时间窗内的 shots\HHMMSS_*.png
        shot_sel = []
        for line in r['lines']:
            mm = SHOT_RE.search(line)
            if mm:
                fn = os.path.basename(mm.group(1))
                if fn in shots and fn not in shot_sel:
                    shot_sel.append(fn)
        for fn in shots:
            mm = re.match(r'^(\d\d)(\d\d)(\d\d)_', fn)
            if not mm:
                continue
            d = dt.datetime(st.year, st.month, st.day, int(mm.group(1)), int(mm.group(2)), int(mm.group(3)))
            if d < st - dt.timedelta(hours=12):
                d += dt.timedelta(days=1)
            if st <= d <= en + dt.timedelta(seconds=5) and fn not in shot_sel:
                shot_sel.append(fn)
        for fn in shot_sel:
            copy_file(os.path.join(shots_dir, fn), os.path.join(d_shot, fn))

        # ---------- 轮次说明.md ----------
        md = []
        md.append('# 第 %d 轮 — 脚本日志抓取' % rn)
        md.append('')
        md.append('- **脚本**：%s' % os.path.basename(script_log))
        md.append('- **轮次**：第 %d 轮' % rn)
        md.append('- **轮次时间**：%s ~ %s（耗时 %s 秒）' % (fmt(st), en.strftime('%H:%M:%S'), res.get('secs', '')))
        md.append('- **脚本结果**：**%s**%s' % (status, ('（code=%s）' % res.get('code')) if res else ''))
        if fails:
            md.append('- **判定原因（device_fails）**：%s' % '；'.join(map(str, fails)))
        if res.get('disable'):
            md.append('- **disable**：%s' % res.get('disable'))
        if res.get('enable'):
            md.append('- **enable**：%s' % res.get('enable'))
        if res.get('video'):
            md.append('- **录像**：%s' % res.get('video'))
        md.append('')
        md.append('## 本文件夹内容')
        md.append('')
        md.append('| 目录 | 内容 | 说明 |')
        md.append('|---|---|---|')
        md.append('| 01_脚本日志 | %s_第%d轮.log | 该轮在脚本日志中的完整片段（含 RESULT/统计） |' % (base, rn))
        md.append('| 02_设备日志\\CDC日志 | %d 个文件 | 与本轮时间窗重叠的 CDC 整文件（文本） |' % len(cdc_sel))
        md.append('| 02_设备日志\\CAT日志 | %d 个文件（.icl/.ild 成对） | 与本轮时间窗重叠的 CATStudio 抓包（默认硬链接原文件；.icl/.ild 必须成对用 CATStudio 打开） |' % len(cat_names))
        md.append('| 02_设备日志\\DEBUG日志 | %d 个文件 | DEBUG_*/com*/script_* 设备串口输出%s |' % (len(dbg_sel), ('（0 字节：' + '、'.join(zero) + ' 本次无输出）') if zero else ''))
        md.append('| 03_截图证据 | %d 张 | 该轮自动截图 |' % len(shot_sel))
        md.append('')
        md.append('## 日志覆盖时间范围')
        md.append('')
        md.append('| 类型 | 文件 | 覆盖开始 | 覆盖结束 | 大小 |')
        md.append('|---|---|---|---|---|')
        for c in cdc_sel:
            md.append('| CDC | %s | %s | %s | %.1f MB |' % (c['name'], fmt(c['start']), c['end'].strftime('%Y-%m-%d %H:%M:%S'), c['size'] / 1048576))
        for c in cat_sel:
            ex = 'icl' if 'icl' in c['pair'] else 'ild'
            nm = os.path.basename(c['pair'][ex]['path'])
            nm = re.sub(r'\.(icl|ild)$', '.*', nm)
            md.append('| CAT | %s | %s | %s | %.1f MB |' % (nm, c['start'].strftime('%Y-%m-%d %H:%M:%S'), c['end'].strftime('%Y-%m-%d %H:%M:%S'), c['size'] / 1048576))
        for c in dbg_sel:
            md.append('| 设备串口 | %s | %s | %s | %.1f KB |' % (c['name'], fmt(c['start']), c['end'].strftime('%Y-%m-%d %H:%M:%S'), c['size'] / 1024))
        md.append('')
        key_lines = [l for l in r['lines'] if re.search(
            r'设备失败|系统提示配对失败|转圈卡住|WDA\] 异常|引导页没走到|本轮判 FAIL|\[导航\] FAIL|连续点击都没生效|RESULT |^\[.*\] ===== 第 ' + str(rn) + r' 轮', l)]
        md.append('## 关键日志摘录')
        md.append('')
        md.append('```text')
        md.extend(key_lines[:40])
        md.append('```')
        with open(os.path.join(rdir, '轮次说明.md'), 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(md) + '\n')

        index_rows.append({
            '轮次': rn, '结果': status, '判定原因': '；'.join(map(str, fails)),
            '开始时间': fmt(st), '结束时间': fmt(en), '耗时秒': res.get('secs', ''),
            'CDC文件数': len(cdc_sel), 'CAT文件数': len(cat_names), 'DEBUG文件数': len(dbg_sel),
            '截图数': len(shot_sel), '文件夹': folder,
        })

    # ---------- 总览 + 清单 ----------
    with open(os.path.join(out_root, '轮次清单.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(index_rows[0].keys()))
        w.writeheader()
        w.writerows(index_rows)
    ov = ['# 脚本日志抓取汇总', '', '生成时间：%s' % dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
          '', '- 脚本日志：`%s`' % os.path.basename(script_log),
          '- 命中规则：%s' % (' '.join(sys.argv[1:])),
          '- 选中轮次：%d 轮' % len(index_rows), '',
          '| 轮次 | 结果 | 判定原因 | 开始时间 | 结束时间 | 耗时(秒) | CDC | CAT | DEBUG | 截图 | 文件夹 |',
          '|---|---|---|---|---|---|---|---|---|---|---|']
    for x in index_rows:
        ov.append('| 第%(轮次)d轮 | **%(结果)s** | %(判定原因)s | %(开始时间)s | %(结束时间)s | %(耗时秒)s | %(CDC文件数)s | %(CAT文件数)s | %(DEBUG文件数)s | %(截图数)s | %(文件夹)s |' % x)
    ov += ['', '## 说明', '',
           '- `01_脚本日志`：该轮在脚本日志里的完整片段。',
           '- `02_设备日志\\CDC日志`：与轮次时间窗重叠的 CDC 整文件（10MB 滚动切分，一轮可能跨多个文件）。',
           '- `02_设备日志\\CAT日志`：与轮次时间窗重叠的 CATStudio `.icl/.ild` 成对文件（同盘硬链接原文件，内容一致；跨盘则复制）。CAT 覆盖区间由同会话文件名序号 + mtime 链推导；CATStudio 停止后可能出现覆盖不足，见目录内说明。',
           '- `02_设备日志\\DEBUG日志`：DEBUG_*/com*/script_* 串口文本日志；0 字节表示该口本次无输出。',
           '- `03_截图证据`：该轮时间窗内的自动截图。',
           '- `00_原始完整日志`：脚本日志与结果 JSON 的快照。']
    with open(os.path.join(out_root, '00_总览.md'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(ov) + '\n')

    print('完成：%d 轮 -> %s' % (len(index_rows), out_root))
    for x in index_rows:
        print('  %s | CDC %d | CAT %d | DEBUG %d | 截图 %d' % (x['文件夹'], x['CDC文件数'], x['CAT文件数'], x['DEBUG文件数'], x['截图数']))
    return 0


if __name__ == '__main__':
    sys.exit(main())