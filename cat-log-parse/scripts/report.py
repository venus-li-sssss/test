"""把 .icl/.ild 解析结果出成 Excel + 单文件 HTML 看板。

用法：
  py -3 report.py <icl> <ild> --hour 10 --window 10:23:30-10:24:15 -o <输出目录> --title QDM562_1903轮

产物：
  <title>.xlsx   汇总 / 每秒吞吐 / 关键事件 / 窗口文本
  <title>.html   自包含看板（ECharts 走 CDN，双击即开）
"""
import argparse
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from catlog import CatLog  # noqa: E402

EVENT_KEY = re.compile(
    r"(Set Cfun|Xmodem|CP_SDK|SDK_1\.0|reset bt mgr|\[BT_MGR\]|\[BTAPP\]|AT\*[A-Z]|AT\+CGDCONT"
    r"|sim_inserted|DCXO|PSM|Assert|ASSERT|FATAL|panic|watchdog|power ?up|boot)", re.I)


def collect(log, wlo, whi, top_events=300):
    per_sec, text_sec = collections.Counter(), collections.Counter()
    gaps, restarts = [], []
    prev_abs = prev_i = prev_tick = None
    text_total = 0
    first = last = None
    win = []
    for r in log.scan():
        k = r["abs"]
        per_sec[k] += 1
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
        if wlo <= k <= whi:
            win.append(r)
    ks = range(first, last + 1)
    events, seen = [], collections.Counter()
    for r in win:
        if not r["text"] or not EVENT_KEY.search(r["text"]):
            continue
        sig = re.sub(r"[0-9a-fx, ]+", " ", r["text"])[:36]
        if seen[sig] >= 3:
            continue
        seen[sig] += 1
        events.append(r)
        if len(events) >= top_events:
            break
    return dict(per_sec=per_sec, text_sec=text_sec, gaps=gaps, restarts=restarts,
                text_total=text_total, first=first, last=last, win=win, events=events,
                axis=list(ks))


def write_xlsx(path, log, d, title, wlo, whi):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    H = PatternFill("solid", fgColor="16233A")
    HF = Font(color="FFFFFF", bold=True, size=10.5)
    BAD = PatternFill("solid", fgColor="FDE7E4")

    wb = Workbook()
    ws = wb.active
    ws.title = "汇总"
    sp = lambda k: log.stamp_k(k)  # noqa: E731
    rows = [
        ("项目 / 文件", title),
        ("ICL", "%s（%d B）" % (os.path.basename(log.icl_path), os.path.getsize(log.icl_path))),
        ("ILD", "%s（%d B）" % (os.path.basename(log.ild_path), os.path.getsize(log.ild_path))),
        ("记录总数", log.n),
        ("覆盖时段", "%s – %s（%d 秒）" % (sp(d["first"]), sp(d["last"]), d["last"] - d["first"] + 1)),
        ("含文本记录", "%d（%.1f%%）" % (d["text_total"], 100.0 * d["text_total"] / max(log.n, 1))),
        ("峰值速率", "%d 条/秒 @ %s" % (max(d["per_sec"].values()), sp(max(d["per_sec"], key=d["per_sec"].get)))),
        ("秒级空洞", "%d 处" % len(d["gaps"]) + "".join(
            "；%s→%s 空%d秒" % (sp(a), sp(b), b - a - 1) for a, b, _, _ in d["gaps"][:5])),
        ("tick 复位（=CP 重启）", "%d 次" % len(d["restarts"]) + "".join(
            "；%s tick %d→%d" % (sp(k), x, y) for k, x, y in d["restarts"][:5])),
        ("判读口径", "tick 归零=CP 侧复位；秒级空洞=停摆/复位窗口；重启后 4000+/秒尖峰=初始化流量"),
    ]
    ws.append(["项", "内容"])
    for r in rows:
        ws.append(list(r))
    for c in ws[1]:
        c.fill = H; c.font = HF
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 100
    for row in ws.iter_rows(min_row=2):
        row[0].font = Font(bold=True, size=10.5, color="1F3352")
        row[1].alignment = Alignment(wrap_text=True, vertical="top")

    ws2 = wb.create_sheet("每秒吞吐")
    ws2.append(["时间", "记录数", "含文本行"])
    for k in d["axis"]:
        ws2.append([sp(k), d["per_sec"].get(k, 0), d["text_sec"].get(k, 0)])
    for c in ws2[1]:
        c.fill = H; c.font = HF
    for row in ws2.iter_rows(min_row=2):
        if row[1].value == 0:
            for c in row:
                c.fill = BAD
    ws2.column_dimensions["A"].width = 11
    for col in "BC":
        ws2.column_dimensions[col].width = 12
    ws2.freeze_panes = "A2"

    ws3 = wb.create_sheet("关键事件")
    ws3.append(["时间", "记录#", "通道", "tick", "解码文本"])
    for r in d["events"]:
        ws3.append([sp(r["abs"]), r["i"], r["ch"], r["tick"], r["text"]])
    for c in ws3[1]:
        c.fill = H; c.font = HF
    for col, w in zip("ABCDE", [11, 10, 8, 13, 100]):
        ws3.column_dimensions[col].width = w
    for row in ws3.iter_rows(min_row=2):
        for c in row:
            c.font = Font(size=9, name="Consolas")
    ws3.freeze_panes = "A2"

    ws4 = wb.create_sheet("窗口文本")
    ws4.append(["时间", "记录#", "通道", "tick", "解码文本"])
    for r in d["win"]:
        if r["text"]:
            ws4.append([sp(r["abs"]), r["i"], r["ch"], r["tick"], r["text"]])
    for c in ws4[1]:
        c.fill = H; c.font = HF
    for col, w in zip("ABCDE", [11, 10, 8, 13, 100]):
        ws4.column_dimensions[col].width = w
    for row in ws4.iter_rows(min_row=2):
        for c in row:
            c.font = Font(size=9, name="Consolas")
    ws4.freeze_panes = "A2"

    wb.save(path)
    return ws4.max_row - 1


HTML = r"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__ · CAT 日志解析</title>
<link rel="stylesheet" href="https://miaoda.feishu.cn/fonts/css2?family=Noto+Sans+SC:wght@300;400;500;700&display=swap">
<script src="https://fastly.jsdelivr.net/npm/echarts@5.5.1/dist/echarts.min.js"></script>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:"Noto Sans SC",-apple-system,"Segoe UI","Microsoft YaHei",sans-serif;background:#f4f6f9;color:#1b2431;line-height:1.6}
.wrap{max-width:1240px;margin:0 auto;padding:28px 22px 60px}
header{background:linear-gradient(120deg,#16233a,#20365c 60%,#2a4a7c);color:#fff;border-radius:14px;padding:26px 28px;box-shadow:0 10px 26px rgba(22,35,58,.22)}
header h1{font-size:21px;font-weight:700}header p{font-size:13px;color:#b9c8e0;margin-top:8px}
.tag{display:inline-block;font-size:11px;padding:2px 9px;border-radius:20px;background:rgba(255,255,255,.14);margin-right:6px;color:#dce7f7}
.kpi{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin:18px 0 8px}
.card{background:#fff;border-radius:12px;padding:15px 17px;box-shadow:0 2px 10px rgba(28,42,64,.07);border:1px solid #e7ecf3}
.card .k{font-size:12px;color:#6b7b91}.card .v{font-size:23px;font-weight:700;margin-top:5px;color:#16233a;font-variant-numeric:tabular-nums}
.card .s{font-size:11.5px;color:#8a99ad;margin-top:3px}.card.bad .v{color:#c8392b}.card.bad{border-color:#f2cfcb;background:#fffbfa}
section{background:#fff;border-radius:12px;padding:18px 20px;margin-top:16px;box-shadow:0 2px 10px rgba(28,42,64,.07);border:1px solid #e7ecf3}
section h2{font-size:14.5px;font-weight:700;margin-bottom:4px}
section .sub{font-size:12px;color:#7b8a9e;margin-bottom:12px}
#c1{height:250px}#c2{height:270px}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th{text-align:left;padding:8px 10px;background:#f7f9fc;color:#5c6b80;font-weight:500;border-bottom:1px solid #e7ecf3;position:sticky;top:0}
td{padding:6px 10px;border-bottom:1px solid #f0f3f8;vertical-align:top}
td.t{font-family:ui-monospace,Consolas,monospace;color:#4a5c74;white-space:nowrap;width:84px}
td.r{font-family:ui-monospace,Consolas,monospace;color:#93a1b5;width:76px;font-size:11.5px}
tr.hot td{background:#fffbe8}tr.hot td.t{color:#9a6b00;font-weight:700}
.scroll{max-height:340px;overflow:auto;border-radius:8px;border:1px solid #eef2f7}
ul.note{font-size:12.5px;color:#455568}ul.note li{margin:6px 0 6px 18px}
code{font-family:ui-monospace,Consolas,monospace;background:#eef3fa;padding:1px 5px;border-radius:4px;font-size:11.5px;color:#2b4a72}
footer{text-align:center;font-size:11.5px;color:#9aa8ba;margin-top:22px}
</style></head><body><div class="wrap">
<header><h1>__TITLE__ · CAT 日志脚本解析</h1>
<p><span class="tag">纯脚本 · 未用 CATStudio 界面</span><span class="tag">__ICL__ + __ILD__</span><span class="tag">覆盖 __SPAN__</span></p></header>
<div class="kpi">
 <div class="card"><div class="k">解析记录</div><div class="v">__NREC__</div><div class="s">ILD 索引逐条校验</div></div>
 <div class="card"><div class="k">可读文本行</div><div class="v">__NTXT__</div><div class="s">占 __PCT__%</div></div>
 <div class="card __GCLS__"><div class="k">数据中断</div><div class="v">__GAPV__</div><div class="s">__GAPS__</div></div>
 <div class="card __RCLS__"><div class="k">CP 重启（tick 复位）</div><div class="v">__NRST__</div><div class="s">__RSTS__</div></div>
</div>
<section><h2>① 全时段吞吐（逐秒）</h2><div class="sub">正常速率 2,000–2,500 条/秒；断流=红色区间，其后尖峰=重启后的初始化流量。</div><div id="c1"></div></section>
<section><h2>② 关注窗口放大（__WLO__ – __WHI__）</h2><div class="sub">柱=总记录，线=含文本行。0 柱即完全停摆。</div><div id="c2"></div></section>
<section><h2>③ 关键事件时间线</h2><div class="sub">从载荷文本解码，记录号= .icl 中的第 N 条。高亮行为重启/重连证据。</div>
<div class="scroll"><table><thead><tr><th>时间</th><th>记录#</th><th>解码内容</th></tr></thead><tbody>__ROWS__</tbody></table></div></section>
<section><h2>④ 判读口径</h2><ul class="note">
<li><b>tick 归零</b>=CP 侧时间基准清零，等于模组重启；这是区分"设备停摆"和"采集侧断流"的唯一硬判据（断流时 tick 连续）。</li>
<li><b>秒级空洞</b>=该秒一条记录都没有；配合 tick 归零看，空洞就是复位窗口。</li>
<li><b>重启后 4000+ 条/秒尖峰</b>=重新初始化（版本横幅、SIM、PDP、AT 通道重建、BT 固件重下载）。</li>
<li><b>字段级解码</b>需 CATStudio + 同版本 MDB；本脚本只到容器层与文本层。</li>
</ul></section>
<footer>cat-log-parse / catlog.py + report.py</footer></div>
<script>
const A=__AXIS__,V=__VOL__,T=__TXT__,WA=__WAXIS__,WV=__WVOL__,WT=__WTXT__;
const c1=echarts.init(document.getElementById('c1'));
c1.setOption({grid:{left:52,right:18,top:26,bottom:44},tooltip:{trigger:'axis'},
 xAxis:{type:'category',data:A,boundaryGap:false,axisLabel:{color:'#8695a9',fontSize:10,interval:Math.floor(A.length/14)},axisLine:{lineStyle:{color:'#dde5ef'}}},
 yAxis:{type:'value',name:'条/秒',nameTextStyle:{color:'#8695a9',fontSize:10},axisLabel:{color:'#8695a9',fontSize:10},splitLine:{lineStyle:{color:'#f0f3f8'}}},
 series:[{type:'line',data:V,smooth:.25,symbol:'none',lineStyle:{width:1.2,color:'#2f6fd0'},
  areaStyle:{color:new echarts.graphic.LinearGradient(0,0,0,1,[{offset:0,color:'rgba(47,111,208,.28)'},{offset:1,color:'rgba(47,111,208,0)'}])},
  markArea:__MARKS__,markPoint:__POINTS__}]});
const c2=echarts.init(document.getElementById('c2'));
c2.setOption({grid:{left:52,right:52,top:34,bottom:40},tooltip:{trigger:'axis'},
 legend:{data:['总记录','含文本行'],right:0,top:0,itemWidth:10,itemHeight:8,textStyle:{color:'#6b7b91',fontSize:11}},
 xAxis:{type:'category',data:WA,axisLabel:{color:'#8695a9',fontSize:9.5,interval:Math.max(0,Math.floor(WA.length/16))},axisLine:{lineStyle:{color:'#dde5ef'}}},
 yAxis:[{type:'value',name:'总记录',nameTextStyle:{color:'#8695a9',fontSize:10},axisLabel:{color:'#8695a9',fontSize:10},splitLine:{lineStyle:{color:'#f0f3f8'}}},
        {type:'value',name:'文本行',nameTextStyle:{color:'#8695a9',fontSize:10},axisLabel:{color:'#8695a9',fontSize:10},splitLine:{show:false}}],
 series:[{name:'总记录',type:'bar',data:WV,barWidth:'62%',itemStyle:{color:p=>p.value===0?'#e6c3bf':'#2f6fd0',borderRadius:[2,2,0,0]}},
         {name:'含文本行',type:'line',yAxisIndex:1,data:WT,smooth:.2,symbol:'circle',symbolSize:3,lineStyle:{width:1.6,color:'#e08a20'},itemStyle:{color:'#e08a20'}}]});
window.addEventListener('resize',()=>{c1.resize();c2.resize()});
</script></body></html>"""


def write_html(path, log, d, title, wlo, whi):
    sp = lambda k: log.stamp_k(k)  # noqa: E731
    axis = [sp(k) for k in d["axis"]]
    vol = [d["per_sec"].get(k, 0) for k in d["axis"]]
    txt = [d["text_sec"].get(k, 0) for k in d["axis"]]
    w_axis = [sp(k) for k in range(wlo, whi + 1)]
    w_vol = [d["per_sec"].get(k, 0) for k in range(wlo, whi + 1)]
    w_txt = [d["text_sec"].get(k, 0) for k in range(wlo, whi + 1)]
    marks = [{"xAxis": sp(a), "itemStyle": {"color": "rgba(200,57,43,.13)"},
              "label": {"show": True, "position": "insideTop", "color": "#c8392b", "fontSize": 10,
                        "formatter": "%d 秒空洞" % (b - a - 1)}} for a, b, _, _ in d["gaps"][:6]]
    mark_areas = [[{"xAxis": sp(a)}, {"xAxis": sp(b)}] for a, b, _, _ in d["gaps"][:6]]
    points = [{"name": "重启", "coord": [sp(k), max(d["per_sec"].values())], "value": "重启",
               "itemStyle": {"color": "#c8392b"}, "label": {"color": "#fff", "fontSize": 10}}
              for k, _, _ in d["restarts"][:6]]
    rows = "\n".join(
        '<tr class="%s"><td class="t">%s</td><td class="r">%d</td><td>%s</td></tr>'
        % ("hot" if re.search(r"CP_SDK|Xmodem|Cfun|sim_inserted|reset bt mgr", r["text"], re.I) else "",
           sp(r["abs"]), r["i"], r["text"][:180].replace("<", "&lt;")) for r in d["events"])

    html = (HTML.replace("__TITLE__", title)
                .replace("__ICL__", os.path.basename(log.icl_path))
                .replace("__ILD__", os.path.basename(log.ild_path))
                .replace("__SPAN__", "%s – %s" % (sp(d["first"]), sp(d["last"])))
                .replace("__NREC__", "{:,}".format(log.n))
                .replace("__NTXT__", "{:,}".format(d["text_total"]))
                .replace("__PCT__", "%.1f" % (100.0 * d["text_total"] / max(log.n, 1)))
                .replace("__GAPV__", ("%d 秒" % (d["gaps"][0][1] - d["gaps"][0][0] - 1)) if d["gaps"] else "0")
                .replace("__GAPS__", ("%s → %s" % (sp(d["gaps"][0][0]), sp(d["gaps"][0][1]))) if d["gaps"] else "时间轴连续")
                .replace("__GCLS__", "bad" if d["gaps"] else "")
                .replace("__NRST__", str(len(d["restarts"])))
                .replace("__RSTS__", ("tick %d → %d" % (d["restarts"][0][1], d["restarts"][0][2])) if d["restarts"] else "无复位")
                .replace("__RCLS__", "bad" if d["restarts"] else "")
                .replace("__WLO__", sp(wlo)).replace("__WHI__", sp(whi))
                .replace("__ROWS__", rows)
                .replace("__AXIS__", json.dumps(axis, ensure_ascii=False))
                .replace("__VOL__", json.dumps(vol))
                .replace("__TXT__", json.dumps(txt))
                .replace("__WAXIS__", json.dumps(w_axis, ensure_ascii=False))
                .replace("__WVOL__", json.dumps(w_vol))
                .replace("__WTXT__", json.dumps(w_txt))
                .replace("__MARKS__", json.dumps({"silent": True, "data": mark_areas}, ensure_ascii=False))
                .replace("__POINTS__", json.dumps(points, ensure_ascii=False)))
    open(path, "w", encoding="utf-8").write(html)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("icl"); ap.add_argument("ild")
    ap.add_argument("--hour", type=int, default=None)
    ap.add_argument("--window", default=None, help="关注窗口 HH:MM-HH:MM（带 --hour 时）或 MM:SS-MM:SS")
    ap.add_argument("-o", "--out-dir", default=".")
    ap.add_argument("--title", default="CAT日志解析")
    a = ap.parse_args()

    log = CatLog(a.icl, a.ild, a.hour)
    try:
        if a.window:
            p = [x for x in re.split(r"[-~]", a.window) if x.strip()]
            a1 = [int(x) for x in re.findall(r"\d+", p[0])]
            b1 = [int(x) for x in re.findall(r"\d+", p[1])]
            base = (a.hour or 0) * 3600
            if a.hour is not None:
                wlo = a1[0] * 3600 + a1[1] * 60 + (a1[2] if len(a1) > 2 else 0)
                whi = b1[0] * 3600 + b1[1] * 60 + (b1[2] if len(b1) > 2 else 59)
            else:
                wlo = a1[0] * 60 + (a1[1] if len(a1) > 1 else 0)
                whi = b1[0] * 60 + (b1[1] if len(b1) > 1 else 59)
        else:
            wlo = whi = None
        d = collect(log, wlo, whi) if wlo is not None else collect(log, -1, -1)
        if wlo is None:
            wlo, whi = d["first"], min(d["last"], d["first"] + 60)
            d = collect(log, wlo, whi)
        os.makedirs(a.out_dir, exist_ok=True)
        xp = os.path.join(a.out_dir, a.title + ".xlsx")
        hp = os.path.join(a.out_dir, a.title + ".html")
        nrow = write_xlsx(xp, log, d, a.title, wlo, whi)
        write_html(hp, log, d, a.title, wlo, whi)
        print("xlsx: %s（窗口文本 %d 行）" % (xp, nrow))
        print("html: %s" % hp)
        print("空洞 %d 处 / tick 复位 %d 次 / 关键事件 %d 条" % (len(d["gaps"]), len(d["restarts"]), len(d["events"])))
    finally:
        log.close()


if __name__ == "__main__":
    main()
