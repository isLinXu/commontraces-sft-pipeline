#!/usr/bin/env python3
"""生成难度分层交互式可视化仪表盘 difficulty_dashboard.html（纯自包含 SVG/JS，无外部依赖）。
所有数字均从 difficulty.json 动态推导，数据刷新后重跑即可。"""
import json, os, html, math

BASE = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(os.path.join(BASE, "difficulty.json"), encoding="utf-8"))
# index 侧信号（若存在则使用，否则优雅降级）
idx_rows = [json.loads(l) for l in open(os.path.join(BASE, "index.jsonl"), encoding="utf-8")]
from collections import Counter as _C
_hs = _C(r["harness"] for r in idx_rows)
HARNESS_UNSURE = {h: round(sum(1 for r in idx_rows if r["harness"] == h and r["outcome"] == "unsure") / n * 100, 1)
                  for h, n in _hs.most_common(8)}
GEK_N = _hs.get("gek", 0)
SYN_N = sum(1 for r in idx_rows if r.get("model") == "<synthetic>")
ASSIGN_N = sum(1 for r in idx_rows if "Complete the assignment" in (r.get("title") or ""))
GEK_WINDOW = ""
if GEK_N:
    import datetime
    _g = sorted(r["published"] for r in idx_rows if r["harness"] == "gek")
    GEK_WINDOW = (datetime.datetime.fromtimestamp(_g[0]).strftime("%m-%d %H:%M") + " → " +
                  datetime.datetime.fromtimestamp(_g[-1]).strftime("%m-%d %H:%M"))
levels = d["level_names"]
st = d["level_stats"]
colors = ["var(--c1)", "var(--c2)", "var(--c3)", "var(--c4)", "var(--c5)"]
oc = {"worked": "var(--c7)", "partly": "var(--c3)", "failed": "var(--c8)", "unsure": "var(--c6)"}


def pct(x, nd=1):
    return f"{x:.{nd}f}"


# ---- 动态派生指标 ----
total = d["total"]
l1, l2, l3, l4, l5 = (st[lv] for lv in levels)
low_share = round((l1["count"] + l2["count"]) / total * 100, 1)
low_bytes = round((l1["total_bytes"] + l2["total_bytes"]) / sum(s["total_bytes"] for s in st.values()) * 100, 1)
high_share = round((l4["count"] + l5["count"]) / total * 100, 1)
high_bytes = round((l4["total_bytes"] + l5["total_bytes"]) / sum(s["total_bytes"] for s in st.values()) * 100, 1)
max_bytes_share = max(s["bytes_share"] for s in st.values())
l5_share = l5["share"]
corr = d["correlations"]
worked_corr = corr["score_vs_outcome_worked"]
decided_corr = corr["score_vs_decided"]
best_worked = max(levels, key=lambda lv: st[lv]["worked_rate"])
best_worked_val = st[best_worked]["worked_rate"]


def chart_volume():
    mx = max(max(s["share"], s["bytes_share"]) for s in st.values())
    rows = []
    for i, lv in enumerate(levels):
        s = st[lv]
        rows.append(
            f'<div class="vrow"><div class="vlbl">{lv}</div>'
            f'<div class="vtrack">'
            f'<div class="vbar" style="width:{s["share"]/mx*100:.1f}%;background:{colors[i]}" title="条数占比 {s["share"]}%"></div>'
            f'<div class="vbar b2" style="width:{s["bytes_share"]/mx*100:.1f}%;background:{colors[i]};opacity:.35" title="文本占比 {s["bytes_share"]}%"></div>'
            f'</div><div class="vnum"><b>{s["share"]}%</b> <span class="muted">/ {s["bytes_share"]}%</span></div></div>')
    return "\n".join(rows)


def chart_outcome():
    rows = []
    for lv in levels:
        p = d["outcome_pct"][lv]
        segs = "".join(
            f'<div class="seg" style="width:{p.get(k,0):.2f}%;background:{oc[k]}" title="{k} {p.get(k,0)}%"></div>'
            for k in ["worked", "partly", "failed", "unsure"])
        rows.append(
            f'<div class="orow"><div class="olbl">{lv}</div><div class="ostack">{segs}</div>'
            f'<div class="onum">worked <b>{p.get("worked",0)}%</b> · unsure {p.get("unsure",0)}%</div></div>')
    return "\n".join(rows)


def chart_scatter():
    W, H = 660, 300
    pad = {"l": 44, "r": 18, "t": 16, "b": 34}
    iw, ih = W - pad["l"] - pad["r"], H - pad["t"] - pad["b"]
    max_steps = max(p["steps"] for p in d["scatter"]) or 7000
    lo, hi = 2, max(10, max_steps * 1.15)

    def sx(steps):
        return pad["l"] + (math.log10(max(2, steps)) - math.log10(lo)) / (math.log10(hi) - math.log10(lo)) * iw

    def sy(score):
        return pad["t"] + ih - score / 100 * ih

    grid = []
    for v in [0, 20, 40, 60, 80, 100]:
        y = sy(v)
        grid.append(f'<line x1="{pad["l"]}" y1="{y:.1f}" x2="{W-pad["r"]}" y2="{y:.1f}" stroke="var(--line)" stroke-width="0.6"/>'
                    f'<text x="{pad["l"]-8}" y="{y+3:.1f}" text-anchor="end" class="ax">{v}</text>')
    ticks = [v for v in [2, 10, 100, 1000, 10000] if v <= hi]
    for v in ticks:
        x = sx(v)
        grid.append(f'<line x1="{x:.1f}" y1="{pad["t"]}" x2="{x:.1f}" y2="{H-pad["b"]}" stroke="var(--line)" stroke-width="0.6"/>'
                    f'<text x="{x:.1f}" y="{H-pad["b"]+16}" text-anchor="middle" class="ax">{v}</text>')
    dots = []
    for p in d["scatter"]:
        ci = levels.index(p["level"])
        r = 3.2 if p["outcome"] == "worked" else 2.6
        title = (p.get("title") or "")[:120]
        dots.append(f'<circle cx="{sx(p["steps"]):.1f}" cy="{sy(p["score"]):.1f}" r="{r}" '
                    f'fill="{colors[ci]}" opacity="0.72" class="dot" '
                    f'data-tip="{html.escape(title)} | {p["steps"]}步 | {p["level"]} | {p["outcome"]} | {p["harness"]}"/>')
    return (f'<svg viewBox="0 0 {W} {H}" class="scatter" role="img" aria-label="难度散点图">'
            f'{"".join(grid)}{"".join(dots)}'
            f'<text x="{pad["l"]+iw/2}" y="{H-4}" text-anchor="middle" class="ax">steps（对数刻度）</text>'
            f'<text x="12" y="{pad["t"]+ih/2}" text-anchor="middle" class="ax" transform="rotate(-90 12 {pad["t"]+ih/2})">复合难度分 D</text>'
            f'</svg><div class="tip" id="tip"></div>')


def chart_heatmap():
    topics = sorted({t for m in d["topic_matrix"].values() for t in m},
                    key=lambda t: -sum(d["topic_matrix"][lv].get(t, 0) for lv in levels))[:12]
    maxv = max(d["topic_matrix"][lv].get(t, 0) for lv in levels for t in topics) or 1
    out = ['<table class="heat"><thead><tr><th>主题</th>' + "".join(f'<th>{lv}</th>' for lv in levels) + '</tr></thead><tbody>']
    for t in topics:
        cells = []
        for lv in levels:
            v = d["topic_matrix"][lv].get(t, 0)
            alpha = 0.08 + 0.85 * (v / maxv) ** 0.7
            cells.append(f'<td style="background:color-mix(in srgb, var(--c1) {alpha*100:.0f}%, transparent)" title="{t} · {lv}: {v} 条">{v}</td>')
        out.append(f'<tr><td class="hname">{t}</td>{"".join(cells)}</tr>')
    out.append('</tbody></table>')
    return "".join(out)


def chart_harness():
    allh = {k: sum(st[lv]["harness"].get(k, 0) for lv in levels) for k in {k for lv in levels for k in st[lv]["harness"]}}
    hs = [h for h, _ in sorted(allh.items(), key=lambda x: -x[1])[:8]]
    out = ['<table class="mtx"><thead><tr><th>框架</th>' + "".join(f'<th>{lv}</th>' for lv in levels) + '</tr></thead><tbody>']
    for h in hs:
        vals = [st[lv]["harness"].get(h, 0) for lv in levels]
        mx = max(vals) or 1
        cells = "".join(f'<td><div class="cellbar"><div style="width:{v/mx*100:.0f}%"></div></div><span>{v}</span></td>' for v in vals)
        out.append(f'<tr><td class="hname">{h}</td>{cells}</tr>')
    out.append('</tbody></table>')
    return "".join(out)


def table_levels():
    rows = []
    for i, lv in enumerate(levels):
        s = st[lv]
        rows.append(
            f'<tr><td><span class="pill" style="background:{colors[i]}"></span><b>{lv}</b>'
            f'<div class="muted" style="font-size:11.5px">{s["median_steps"]:.0f} 步 · {s["median_tool_calls"]:.0f} 次工具调用 · {s["median_bytes"]/1024:.0f} KB</div></td>'
            f'<td>{s["count"]:,}<div class="muted" style="font-size:11.5px">{s["share"]}% 条数 / {s["bytes_share"]}% 文本</div></td>'
            f'<td>{s["worked_rate"]}%<div class="muted" style="font-size:11.5px">failed {s["failed_rate"]}% · 有结论 {s["decided_rate"]}%</div></td>'
            f'<td>{s["excerpt"]} 节选 / {s["batch"]} 批量<div class="muted" style="font-size:11.5px">notes 覆盖 {s["has_notes"]} · 含图 {s["pictures"]}</div></td>'
            f'<td>{"、".join(k for k, _ in list(d["level_models"][lv].items())[:3])}</td></tr>')
    return "\n".join(rows)


# 模型维度：各层头部模型可视化
def chart_models():
    from collections import Counter
    models = Counter()
    for lv in levels:
        for m, n in d["level_models"][lv].items():
            models[m] += n
    top = [m for m, _ in models.most_common(12)]
    out = ['<table class="mtx"><thead><tr><th>模型</th>' + "".join(f'<th>{lv}</th>' for lv in levels) + '</tr></thead><tbody>']
    for m in top:
        vals = [d["level_models"][lv].get(m, 0) for lv in levels]
        mx = max(vals) or 1
        cells = "".join(f'<td><div class="cellbar" style="background:var(--c2)"><div style="width:{v/mx*100:.0f}%;background:var(--c2)"></div></div><span>{v}</span></td>' for v in vals)
        out.append(f'<tr><td class="hname" title="{html.escape(m)}">{html.escape(m[:32])}</td>{cells}</tr>')
    out.append('</tbody></table>')
    return "".join(out)


def score_hist():
    order = ["0-20", "20-40", "40-60", "60-80", "80-100"]
    mx = max(d["score_buckets"].values())
    return "".join(
        f'<div class="hrow"><div class="hlbl">{k}</div><div class="htrack"><div class="hbar" style="width:{d["score_buckets"].get(k,0)/mx*100:.1f}%"></div></div><div class="hnum">{d["score_buckets"].get(k,0)}</div></div>'
        for k in order)


def chart_unsure():
    """各 harness 的 unsure 占比（横条）。"""
    rows = []
    for h, v in HARNESS_UNSURE.items():
        rows.append(
            f'<div class="hrow" style="margin:8px 0"><div class="hlbl" style="width:96px">{h}</div>'
            f'<div class="htrack" style="height:12px"><div class="hbar" style="width:{v:.1f}%;background:var(--c6)"></div></div>'
            f'<div class="hnum" style="width:56px">{v:.1f}%</div>'
            f'<div class="hnum muted" style="width:56px">{_hs[h]:,} 条</div></div>')
    return "".join(rows)


def insights():
    items = []
    items.append(f"<b>L1 轻量层需谨慎</b>：{l1['count']:,} 条中 {l1['excerpt']} 条是节选片段，中位 {l1['median_tool_calls']:.0f} 次工具调用，worked 仅 {l1['worked_rate']}%。")
    items.append(f"<b>{best_worked} 的 worked 率最高</b>（{best_worked_val}%），是当前标注最\"有结论\"的层，适合做基线。")
    items.append(f"<b>L3–L5 是能力训练场</b>：合计 {l3['count']+l4['count']+l5['count']:,} 条，承载 {round(l3['bytes_share']+l4['bytes_share']+l5['bytes_share'],1)}% 文本，中位工具调用 {l3['median_tool_calls']:.0f}→{l5['median_tool_calls']:.0f} 次。")
    items.append(f"<b>长会话的标注口径偏低</b>：L3 的 unsure 达 {d['outcome_pct']['L3 中等'].get('unsure',0)}%、有结论仅 {l3['decided_rate']}%——多数长会话被标为 unsure，评估时不宜直接当失败率。")
    items.append(f"<b>难度与成功弱相关</b>（D 与 worked 相关 {worked_corr}），长会话更考验持续执行与上下文管理，宜按层分别报告。")
    items.append(f"<b>批量模板仍存在</b>：L3 含 {l3['batch']} 条、L5 含 {l5['batch']} 条程序化批量样本，需单独剔除或降权。")
    if GEK_N:
        items.append(f"<b>新 harness <code>gek</code> 集中涌入</b>：{GEK_N} 条（{GEK_WINDOW}），<b>全部 unsure</b>，标题多为「gek swarm … agent」——属于程序化批量评测样本，训练前应整批剔除或降权。")
    if ASSIGN_N:
        items.append(f"<b>「Complete the assignment」模板 {ASSIGN_N} 条</b>：集中在 <code>pi</code>（该 harness unsure 达 {HARNESS_UNSURE.get('pi', 0)}%），同样属于批量生成型。")
    if SYN_N:
        items.append(f"<b>合成模型 {SYN_N} 条</b>（<code>&lt;synthetic&gt;</code>），无法归因到具体模型，建议单列。")
    return "".join(f"<li>{x}</li>" for x in items)


legend_levels = "".join(f'<span class="lg"><i style="background:{colors[i]}"></i>{levels[i]}</span>' for i in range(5))

doc = f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>commontraces 难度分层可视化</title><style>
:root{{--bg:#0f1115;--card:#181b22;--card2:#1e222b;--fg:#e8eaf0;--muted:#9aa3b2;--line:#2c323e;
--c1:#4f8cff;--c2:#2ec4b6;--c3:#f59e0b;--c4:#a78bfa;--c5:#f472b6;--c6:#64748b;--c7:#22c55e;--c8:#ef4444;}}
@media (prefers-color-scheme: light){{:root{{--bg:#f6f7f9;--card:#fff;--card2:#f1f3f7;--fg:#1a1d24;--muted:#606a7a;--line:#e2e6ed;}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:14px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Segoe UI",sans-serif}}
.wrap{{max-width:1120px;margin:0 auto;padding:34px 24px 80px}}h1{{font-size:27px;font-weight:600;margin:0 0 6px}}h2{{font-size:17px;font-weight:600;margin:32px 0 12px;padding-left:11px;border-left:3px solid var(--c1)}}
h3{{font-size:13.5px;font-weight:600;margin:0 0 10px}}.sub,.muted{{color:var(--muted)}}.sub{{margin-bottom:24px}}
.grid{{display:grid;gap:14px}}.g2{{grid-template-columns:repeat(2,1fr)}}.g3{{grid-template-columns:repeat(3,1fr)}}.g4{{grid-template-columns:repeat(4,1fr)}}
@media(max-width:800px){{.g2,.g3,.g4{{grid-template-columns:1fr}}}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px}}
.kpi .n{{font-size:24px;font-weight:600}}.kpi .t{{color:var(--muted);font-size:12px}}.kpi .d{{color:var(--c2);font-size:11.5px;margin-top:3px}}
.legend{{display:flex;flex-wrap:wrap;gap:14px;font-size:12px;color:var(--muted);margin-top:8px}}.lg{{display:inline-flex;align-items:center;gap:5px}}.lg i{{width:9px;height:9px;border-radius:2px;display:inline-block}}
.vrow{{display:flex;align-items:center;gap:10px;margin:9px 0}}.vlbl{{width:74px;flex:none;font-size:12.5px}}
.vtrack{{flex:1;height:22px;background:var(--card2);border-radius:5px;position:relative}}
.vbar{{height:10px;border-radius:4px;position:absolute;top:1px;left:0}}.vbar.b2{{top:11px}}
.vnum{{width:118px;flex:none;text-align:right;font-size:12px;font-variant-numeric:tabular-nums}}
.orow{{display:flex;align-items:center;gap:10px;margin:12px 0}}.olbl{{width:74px;flex:none;font-size:12.5px}}
.ostack{{flex:1;display:flex;height:16px;border-radius:6px;overflow:hidden}}.seg{{height:100%}}
.onum{{width:175px;flex:none;text-align:right;font-size:11.5px;color:var(--muted)}}
.scatter{{width:100%;height:auto;display:block}}.ax{{fill:var(--muted);font-size:10px}}.dot{{cursor:pointer}}
.tip{{min-height:20px;font-size:12px;color:var(--muted);margin-top:6px}}
table{{width:100%;border-collapse:collapse;font-size:12.5px}}th,td{{padding:8px 9px;border-bottom:1px solid var(--line);text-align:center}}
th{{color:var(--muted);font-weight:500;font-size:11.5px}}td.hname{{text-align:left;font-weight:500}}
.heat td{{font-variant-numeric:tabular-nums}}.mtx td{{font-variant-numeric:tabular-nums}}
.cellbar{{height:7px;background:var(--card2);border-radius:4px;overflow:hidden;margin-bottom:2px}}.cellbar div{{height:100%;background:var(--c1)}}
.pill{{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;vertical-align:middle}}
.hrow{{display:flex;align-items:center;gap:10px;margin:6px 0}}.hlbl{{width:58px;flex:none;font-size:12px;color:var(--muted)}}
.htrack{{flex:1;height:10px;background:var(--card2);border-radius:5px;overflow:hidden}}.hbar{{height:100%;background:var(--c4)}}
.hnum{{width:44px;text-align:right;font-size:12px}}
.note{{background:var(--card2);border-left:3px solid var(--c3);padding:12px 16px;border-radius:0 8px 8px 0;margin:14px 0;font-size:13px}}
code{{background:var(--card2);padding:1px 5px;border-radius:4px;font-size:12px}}
</style></head><body><div class="wrap">
<h1>commontraces 难度分层可视化</h1>
<div class="sub">全量 {total:,} 条轨迹 · 分层依据 steps（五档）+ 复合难度分 D（steps 35% / 工具调用 25% / 用户轮次 20% / 文本量 20%，对数归一至 0–100）· 数据截至 2026-12-26</div>

<div class="grid g4">
<div class="card kpi"><div class="n">{total:,}</div><div class="t">条轨迹</div><div class="d">5 档难度 · L1 轻量 → L5 极复杂</div></div>
<div class="card kpi"><div class="n">{corr['score_vs_steps']}</div><div class="t">D 与 log(steps) 相关</div><div class="d">与工具调用 {corr['score_vs_tool_calls']} · 文本量 {corr['score_vs_bytes']}</div></div>
<div class="card kpi"><div class="n">{l5['bytes_share']}%</div><div class="t">L5 承载的文本占比</div><div class="d">仅占 {l5['share']}% 的轨迹条数</div></div>
<div class="card kpi"><div class="n">{worked_corr}</div><div class="t">D 与 worked 相关</div><div class="d">难度越高≠越容易成功</div></div>
</div>

<h2>1. 分层规模与文本量：极度长尾</h2>
<div class="card">
<h3>条数占比（实色） vs 文本量占比（半透明）</h3>
{chart_volume()}
<div class="legend">{legend_levels}</div>
<p class="muted" style="font-size:12.5px;margin:12px 0 0">L1 + L2 合计占 {low_share}% 的条数，却只贡献 {low_bytes}% 的文本；L4 + L5 占 {high_share}% 的条数，却贡献 <b>{high_bytes}%</b> 的文本。按 token 训练时，权重分布与按条数统计完全不同。</p></div>

<h2>2. 难度 × 结果：中等难度反而最容易标注成功</h2>
<div class="card">{chart_outcome()}
<div class="legend"><span class="lg"><i style="background:var(--c7)"></i>worked</span><span class="lg"><i style="background:var(--c3)"></i>partly</span><span class="lg"><i style="background:var(--c8)"></i>failed</span><span class="lg"><i style="background:var(--c6)"></i>unsure</span></div>
<p class="muted" style="font-size:12.5px;margin:12px 0 0">本次增量里大批样本为无明确结论（unsure 占 {d['outcome_pct'][levels[0]].get('unsure',0)}% 以上），各层 worked 率均明显低于上一版；unsure 占比偏高意味着「未标注结论」而非「失败」，评估时需按层分别看 worked/failed。</p></div>

<h2>3. 难度分布全景（散点：steps × 复合难度分）</h2>
<div class="card">{chart_scatter()}
<div class="legend">{legend_levels}<span class="muted">· 鼠标悬停查看样本（每层抽样最多 60 点）</span></div></div>

<h2>4. 分层 × 主题热力图</h2>
<div class="card">{chart_heatmap()}
<p class="muted" style="font-size:12.5px;margin:10px 0 0">颜色越深表示该主题在该难度层越多。当前各层均以「其他/未分类」为主（含大量短残片与未命名任务）；「模型与 AI 工程」在 L4/L5 更突出，Git 与协作、脚本与自动化、构建与部署等工程主题随难度上升占比提升。</p></div>

<h2>5. 分层 × 框架分布</h2>
<div class="card">{chart_harness()}
<div style="margin-top:14px"><h3>各 harness 的 unsure 占比（越高越需警惕标注口径）</h3>{chart_unsure()}</div>
<p class="muted" style="font-size:12.5px;margin:10px 0 0">unsure 占比在不同 harness 间差异巨大（<code>gek</code> 100%、<code>pi</code> {HARNESS_UNSURE.get('pi',0)}% vs <code>omp</code> 0%、<code>copilot-cli</code> 低），说明 outcome 口径与 harness 强相关，跨 harness 直接比较 worked 率并不公平。</p></div>

<h2>6. 分层 × 头部模型分布</h2>
<div class="card">{chart_models()}
<p class="muted" style="font-size:12.5px;margin:10px 0 0">近年增量里 <code>gek</code> 等新 harness 与 moonshotai/kimi 等新模型大量进入；模型名较长时悬停看全称。</p></div>

<h2>7. 各层画像总览</h2>
<div class="card"><table><thead><tr><th>层级 / 典型规模</th><th>条数与文本</th><th>结果表现</th><th>数据质量标记</th><th>常见模型</th></tr></thead>
<tbody>{table_levels()}</tbody></table></div>

<div class="grid g2" style="margin-top:14px">
<div class="card"><h3>复合难度分 D 分布</h3>{score_hist()}</div>
<div class="card"><h3>关键分层洞察</h3>
<ul style="margin:6px 0 0;padding-left:19px;font-size:13px">{insights()}</ul></div></div>

<div class="note"><b>分层使用建议</b>：做 SFT/评测时，建议以 <code>L2</code> 作为干净基线，<code>L3–L5</code> 按 token 预算采样并剔除 <code>is_batch</code> 模板批，<code>L1</code> 仅保留 <code>notes</code> 非节选的样本；报告指标时按层分层呈现，避免被 L1 的 2 步残片与 L5 的批量超长样本拉偏。</div>
<div class="sub" style="margin-top:30px">计算脚本：<code>difficulty.py</code> · 结构化数据：<code>difficulty.json</code> · 可视化：<code>viz.py</code></div>
</div>
<script>
document.querySelectorAll('.dot').forEach(function(el){{
  el.addEventListener('mouseenter',function(){{document.getElementById('tip').textContent=el.getAttribute('data-tip');}});
  el.addEventListener('mouseleave',function(){{document.getElementById('tip').textContent='';}});
}});
</script></body></html>'''

out = os.path.join(BASE, "difficulty_dashboard.html")
with open(out, "w", encoding="utf-8") as f:
    f.write(doc)
print("wrote", out, len(doc), "chars")

print("\n=== 主题分层 top ===")
for lv in levels:
    top = list(d["topic_matrix"][lv].items())[:5]
    print(lv, top)
