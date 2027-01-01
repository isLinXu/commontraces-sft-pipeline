#!/usr/bin/env python3
"""从 clean_subset/manifest.json 与 quality_rules.py 生成 GitHub Pages 漏斗门户与结构化数据。

输出：
  docs/index.html              # 门户页：漏斗规则、逐级统计、损耗分析、仪表盘入口
  docs/data/funnel.json        # 逐级漏斗统计（含派生比率）
  docs/data/quality_rules.json # 单一事实来源的规则元数据
"""
import argparse
import datetime as dt
import html
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DASHBOARDS = [
    ("deep_dashboard.html", "深度仪表盘 · 质量漏斗主视图",
     "15 档细桶、可开关 8 条清洗规则、漏斗/瀑布切换、全局联动筛选与样本浏览器", "★ 漏斗交互入口"),
    ("relation_dashboard.html", "关系与工作流",
     "框架 → 难度 → 结果 → 漏斗桑基流转、9×9 工具转移矩阵、2/3-gram motif、模型画像", ""),
    ("health_dashboard.html", "健康度与失效诊断",
     "错误归因、恢复能力、上下文膨胀曲线、效率前沿散点、诊断案例时间线", ""),
    ("domain_dashboard.html", "学科科研 · 前沿工程专题",
     "高置信学科/前沿工程/生产环境专题扫描、漏斗通过与剔除候选样本下钻（含 gek silicon 芯片 EDA 富矿）", "专题挖掘"),
    ("difficulty_dashboard.html", "难度分层概览",
     "L1–L5 难度分层、复合难度分 D、主题与工具类别分布", ""),
    ("commontraces_分析报告.html", "全量语料分析报告",
     "早期 2,968 条语料的归纳总结与基础统计（历史快照）", ""),
]


def load_rules(ct_dir):
    sys.path.insert(0, ct_dir)
    import quality_rules as q
    out = []
    for r in q.FUNNEL_RULES:
        item = {"key": r["k"], "name": r["name"], "category": r["cat"], "enabled": r["on"]}
        if r["k"] == "too_long":
            item["param"] = 64000
        out.append(item)
    return out


def enrich(manifest, rules):
    stages = manifest["funnel"]
    raw = stages[0]["kept"]
    rule_map = {r["key"]: r for r in rules}
    enriched = []
    prev = raw
    for i, s in enumerate(stages):
        e = dict(s)
        e["step"] = i
        e["pass_rate_of_raw"] = round(s["kept"] / raw * 100, 2) if raw else 0
        e["drop_rate_of_prev"] = round(s["drop"] / prev * 100, 2) if prev else 0
        e["drop_rate_of_raw"] = round(s["drop"] / raw * 100, 2) if raw else 0
        if s["key"] in rule_map:
            e["category"] = rule_map[s["key"]]["category"]
            e["default_enabled"] = rule_map[s["key"]]["enabled"]
        else:
            e["category"] = "结构"
            e["default_enabled"] = True
        enriched.append(e)
        prev = s["kept"]
    drop_stages = [e for e in enriched if e["drop"] > 0]
    top = max(drop_stages, key=lambda e: e["drop"]) if drop_stages else None
    return {
        "generated": manifest.get("generated"),
        "generated_at": dt.datetime.fromtimestamp(manifest["generated"], dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        if manifest.get("generated") else "未知",
        "source_total": manifest.get("source_total", raw),
        "funnel_passed": manifest.get("funnel_passed", enriched[-1]["kept"]),
        "selected_ratio": manifest.get("selected_ratio", 0),
        "estimated_tokens": manifest.get("estimated_tokens", enriched[-1]["tok"]),
        "by_level": manifest.get("by_level", {}),
        "by_outcome": manifest.get("by_outcome", {}),
        "rules": rules,
        "stages": enriched,
        "top_drop": {"key": top["key"], "label": top["label"], "drop": top["drop"],
                     "drop_rate_of_raw": top["drop_rate_of_raw"]} if top else None,
        "single_source": "pipeline/quality_rules.py",
    }


def fmt(n):
    return f"{n:,}"


def render_html(data, built_at, sync=None, mirror=None, domain=None):
    e = html.escape
    sync = sync or {}
    mirror = mirror or {}
    domain = domain or {}
    stages = data["stages"]
    raw = stages[0]["kept"]
    kept = data["funnel_passed"]
    rule_stages = [s for s in stages if s["step"] > 0 and s["key"] != "parse_ok"]

    # 漏斗条
    funnel_rows = []
    max_w = 100.0
    for s in stages:
        pct = s["kept"] / raw * 100 if raw else 0
        w = max(8.0, pct)
        drop_txt = f"−{fmt(s['drop'])} <span class='muted'>({s['drop_rate_of_prev']:.1f}% 当级)</span>" if s["drop"] else "—"
        off = "" if s["default_enabled"] else " <span class='opt'>可选</span>"
        funnel_rows.append(f"""
        <div class="frow">
          <div class="ftrack"><div class="fbar" style="width:{w:.2f}%"></div></div>
          <div class="fmeta">
            <span class="fname">{e(s['label'])}{off}</span>
            <span class="fnum">{fmt(s['kept'])} <small>({pct:.1f}%)</small></span>
            <span class="fdrop">{drop_txt}</span>
          </div>
        </div>""")

    # 规则表：完整呈现 8 条规则（7 条默认开 + failed 默认关）
    stage_by_key = {s["key"]: s for s in stages}
    rule_rows = []
    for idx, r in enumerate(data["rules"], 1):
        s = stage_by_key.get(r["key"])
        param = ""
        if r["key"] == "too_long":
            param = "≤ 64,000 tok"
        elif r["key"] == "short":
            param = "steps ≤ 10"
        state = "<span class='pill on'>默认开</span>" if r["enabled"] else "<span class='pill off'>默认关</span>"
        drop_cell = f"−{fmt(s['drop'])}" if s else "—"
        kept_cell = fmt(s["kept"]) if s else "—"
        rate_cell = f"{s['pass_rate_of_raw']:.1f}%" if s else "—"
        rule_rows.append(
            f"<tr><td class='num'>{idx}</td><td><b>{e(r['name'])}</b> <code>{e(r['key'])}</code></td>"
            f"<td>{e(r['category'])}</td><td>{state}</td><td>{param or '—'}</td>"
            f"<td class='num drop'>{drop_cell}</td><td class='num'>{kept_cell}</td>"
            f"<td class='num'>{rate_cell}</td></tr>"
        )

    # 损耗瀑布
    drops = sorted([s for s in rule_stages if s["drop"] > 0], key=lambda x: -x["drop"])
    max_drop = drops[0]["drop"] if drops else 1
    wf_rows = []
    for s in drops:
        w = max(2.0, s["drop"] / max_drop * 100)
        wf_rows.append(f"""
        <div class="wrow">
          <div class="wlab">{e(s['label'])}</div>
          <div class="wtrack"><div class="wbar" style="width:{w:.2f}%"></div></div>
          <div class="wnum">−{fmt(s['drop'])} <small>({s['drop_rate_of_raw']:.1f}%)</small></div>
        </div>""")

    # 通过后分布
    lv = data["by_level"]
    lv_txt = " / ".join(f"{k} {fmt(v)}" for k, v in sorted(lv.items()))
    oc = data["by_outcome"]
    oc_txt = " / ".join(f"{k} {fmt(v)}" for k, v in sorted(oc.items()))
    top = data["top_drop"] or {"label": "—", "drop": 0, "drop_rate_of_raw": 0}

    # 同步状态条：镜像文件数取上传后远端实际数量，避免只用上传前快照少算当日新增
    pq = sync.get("parquet_counts") or {}
    mirror_files = mirror.get("remote_files_after")
    if mirror_files is None:
        mirror_files = ((mirror.get("remote_files") or 0)
                        + (mirror.get("uploaded_files") or 0)
                        - (mirror.get("pruned_files") or 0))
    status_items = [
        ("最近同步", e(sync.get("synced_at") or "未知")),
        ("上游索引", fmt(sync["index_rows"]) if sync.get("index_rows") else "—"),
        ("本地 traces", fmt(sync["local_traces"]) if sync.get("local_traces") else "—"),
        ("HF 原始镜像", f"{fmt(mirror_files)} 文件" if mirror_files else "—"),
        ("SFT Parquet", f"{fmt(pq.get('train', 0))} / {fmt(pq.get('validation', 0))} 行" if pq else "—"),
    ]
    status_html = "".join(
        f"<span class='sitem'><em>{k}</em><b>{v}</b></span>" for k, v in status_items)

    # 专题挖掘摘要
    dom_groups = domain.get("groups") or {}
    dom_rows = []
    for gname in ["科研与学科", "前沿工程", "生产环境工程"]:
        g = dom_groups.get(gname)
        if not g:
            continue
        dom_rows.append(
            f"<tr><td><b>{e(gname)}</b></td><td class='num'>{fmt(g['total'])}</td>"
            f"<td class='num'>{g['share_of_corpus']:.1f}%</td>"
            f"<td class='num'>{fmt(g['passed'])}</td>"
            f"<td class='num'>{g['pass_rate']:.1f}%</td>"
            f"<td>{e(' · '.join((g.get('domains') or [])[:5]))}</td></tr>"
        )
    dom_table = (
        "<div class='panel' style='overflow-x:auto'><table>"
        "<thead><tr><th>专题组</th><th class='num'>高置信命中</th><th class='num'>占语料</th>"
        "<th class='num'>漏斗通过</th><th class='num'>通过率</th><th>细分方向</th></tr></thead>"
        f"<tbody>{''.join(dom_rows)}</tbody></table></div>"
        if dom_rows else "<div class='panel sub'>暂无专题扫描数据</div>"
    )

    cards = []
    for fn, title, desc, badge in DASHBOARDS:
        link = "dashboards/" + fn
        b = f"<span class='badge'>{e(badge)}</span>" if badge else ""
        cards.append(f"""
        <a class="card" href="{link}">
          <div class="ctitle">{e(title)} {b}</div>
          <div class="cdesc">{e(desc)}</div>
          <div class="clink">打开仪表盘 →</div>
        </a>""")

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>commontraces 数据质量分析漏斗</title>
<style>
:root{{--bg:#0d1117;--panel:#161b22;--panel2:#1c2330;--line:#30363d;--txt:#e6edf3;--mut:#8b949e;--a:#58a6ff;--g:#3fb950;--o:#d29922;--r:#f85149;--c:#39c5cf}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--txt);font:14px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}}
.wrap{{max-width:1120px;margin:0 auto;padding:32px 20px 64px}}
header{{border-bottom:1px solid var(--line);padding-bottom:20px;margin-bottom:26px}}
h1{{margin:0 0 8px;font-size:28px;letter-spacing:.3px}}
h2{{font-size:19px;margin:38px 0 14px;padding-left:10px;border-left:3px solid var(--a)}}
.sub{{color:var(--mut);font-size:13px}}
a{{color:var(--a);text-decoration:none}} a:hover{{text-decoration:underline}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}}
.kpi{{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:16px 18px}}
.kpi .k{{color:var(--mut);font-size:12px}}
.kpi .v{{font-size:26px;font-weight:650;margin-top:4px;font-variant-numeric:tabular-nums}}
.kpi .d{{color:var(--mut);font-size:12px;margin-top:4px}}
.panel{{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:18px 20px;margin-top:14px}}
.frow{{margin:9px 0}}
.ftrack{{height:26px;background:var(--panel2);border-radius:5px;overflow:hidden}}
.fbar{{height:100%;background:linear-gradient(90deg,#1f6feb,#39c5cf);border-radius:5px}}
.fmeta{{display:flex;gap:14px;align-items:baseline;margin-top:3px;font-size:12px}}
.fname{{min-width:210px;font-weight:600}}
.fnum{{min-width:150px;font-variant-numeric:tabular-nums;color:var(--g)}}
.fdrop{{color:var(--r);font-variant-numeric:tabular-nums}}
.muted{{color:var(--mut)}}
.opt{{font-size:11px;color:var(--o);border:1px solid var(--o);border-radius:4px;padding:0 4px;margin-left:4px}}
table{{width:100%;border-collapse:collapse;font-size:13px}}
th,td{{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left}}
th{{color:var(--mut);font-weight:600;font-size:12px;background:var(--panel2)}}
td.num,th.num{{text-align:right;font-variant-numeric:tabular-nums}}
td.drop{{color:var(--r)}}
code{{background:var(--panel2);padding:1px 5px;border-radius:4px;font-size:11px;color:var(--c)}}
.pill{{font-size:11px;padding:1px 7px;border-radius:10px}}
.pill.on{{background:rgba(63,185,80,.15);color:var(--g)}}
.pill.off{{background:rgba(210,153,34,.15);color:var(--o)}}
.wrow{{display:flex;align-items:center;gap:12px;margin:8px 0;font-size:12px}}
.wlab{{width:180px;flex:none;text-align:right}}
.wtrack{{flex:1;height:18px;background:var(--panel2);border-radius:4px;overflow:hidden}}
.wbar{{height:100%;background:linear-gradient(90deg,#f85149,#d29922);border-radius:4px}}
.wnum{{width:150px;flex:none;font-variant-numeric:tabular-nums;color:var(--r)}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}}
.card{{display:block;background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:16px 18px;color:var(--txt)}}
.card:hover{{border-color:var(--a);text-decoration:none}}
.ctitle{{font-weight:650;font-size:15px;margin-bottom:6px}}
.cdesc{{color:var(--mut);font-size:12px;min-height:38px}}
.clink{{color:var(--a);font-size:12px;margin-top:10px}}
.badge{{font-size:10px;background:rgba(88,166,255,.16);color:var(--a);border-radius:4px;padding:2px 6px;vertical-align:middle}}
.note{{background:rgba(88,166,255,.08);border:1px solid rgba(88,166,255,.3);border-radius:8px;padding:12px 16px;font-size:13px;color:var(--txt)}}
.statusbar{{display:flex;flex-wrap:wrap;gap:18px;background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:12px 18px;margin-bottom:22px;font-size:12px}}
.sitem{{display:flex;flex-direction:column;gap:2px}}
.sitem em{{font-style:normal;color:var(--mut)}}
.sitem b{{font-weight:600;font-variant-numeric:tabular-nums;color:var(--c)}}
footer{{margin-top:40px;padding-top:18px;border-top:1px solid var(--line);color:var(--mut);font-size:12px}}
</style>
</head>
<body>
<div class="wrap">
<header>
  <h1>commontraces 数据质量分析漏斗</h1>
  <div class="sub">源数据：<a href="https://commontraces.org/download-data">commontraces.org</a>（CC0-1.0） ·
    口径单一来源：<code>pipeline/quality_rules.py</code> · 最近更新：{e(data['generated_at'])} · 页面生成：{e(built_at)}</div>
</header>

<div class="statusbar">{status_html}</div>

<div class="kpis">
  <div class="kpi"><div class="k">原始轨迹</div><div class="v">{fmt(raw)}</div><div class="d">索引全量本地轨迹</div></div>
  <div class="kpi"><div class="k">漏斗通过</div><div class="v" style="color:var(--g)">{fmt(kept)}</div><div class="d">通过率 {data['selected_ratio']:.2f}%</div></div>
  <div class="kpi"><div class="k">最大单一损耗</div><div class="v" style="color:var(--r)">−{fmt(top['drop'])}</div><div class="d">{e(top['label'])} · 占原始 {top['drop_rate_of_raw']:.1f}%</div></div>
  <div class="kpi"><div class="k">保留估算 token</div><div class="v">{fmt(data['estimated_tokens'])}</div><div class="d">chars/4 口径</div></div>
</div>

<h2>1. 逐级漏斗</h2>
<div class="panel">
  <div class="sub" style="margin-bottom:10px">按 <code>quality_rules.py</code> 的固定顺序依次执行；条形宽度 = 相对原始集的保留比例。</div>
  {''.join(funnel_rows)}
</div>

<h2>2. 规则与逐级损耗明细</h2>
<div class="panel" style="overflow-x:auto">
<table>
<thead><tr><th class="num">#</th><th>规则</th><th>类别</th><th>默认</th><th>参数</th><th class="num">本级剔除</th><th class="num">累计保留</th><th class="num">总保留率</th></tr></thead>
<tbody>{''.join(rule_rows)}</tbody>
</table>
</div>

<h2>3. 损耗来源排序</h2>
<div class="panel">
  <div class="sub" style="margin-bottom:10px">按单级剔除条数降序；「去无明确结论」与「去批量模板」合计贡献主要损耗。</div>
  {''.join(wf_rows)}
</div>

<div class="note" style="margin-top:14px">
  <b>口径一致性</b>：本页数字直接来自 <code>clean_subset/manifest.json</code>，与
  <a href="https://huggingface.co/datasets/gatilin/commontraces-sft-parquet">Hugging Face Parquet 数据集</a>、
  <code>deep_dashboard.html</code> 交互漏斗、<code>relation_dashboard.html</code> 桑基流转共同复用
  <code>quality_rules.py</code> 的单一事实来源。默认 7 条规则开启，<code>failed</code> 默认关闭（失败轨迹保留用于诊断）。
  通过后分布：{e(lv_txt)}；结果构成：{e(oc_txt)}。
</div>

<h2>4. 学科科研 · 前沿工程专题挖掘</h2>
<div class="sub" style="margin-bottom:10px">基于标题、notes 与首条用户消息的高置信短语扫描；学科/前沿工程在通用漏斗中通过率偏低，其中 <code>gek swarm pijl-silicon</code> 1,721 条为真实芯片 EDA 协作但被批量规则剔除，详见专题仪表盘。</div>
{dom_table}

<h2>5. 交互式可视化仪表盘</h2>
<div class="cards">{''.join(cards)}</div>

<h2>6. 数据与研究入口</h2>
<div class="panel">
  <div class="sub" style="margin-bottom:8px">结构化统计与可直接用于 SFT 训练的数据集：</div>
  <div>
    <a href="https://huggingface.co/datasets/gatilin/commontraces-sft-parquet">Hugging Face · 清洗后 SFT Parquet</a> ·
    <a href="https://huggingface.co/datasets/gatilin/commontraces-raw-mirror">Hugging Face · 每日原始 traces 镜像</a> ·
    <a href="https://github.com/isLinXu/commontraces-sft-pipeline">GitHub · 完整流水线与自动发布</a>
    <br><br>
    <a href="data/funnel.json">funnel.json</a> ·
    <a href="data/quality_rules.json">quality_rules.json</a> ·
    <a href="data/domain_scan.json">domain_scan.json</a>
  </div>
</div>

<footer>
  由 GitHub Actions 随每日增量同步自动更新 ·
  代码与流水线：<a href="https://github.com/isLinXu/commontraces-sft-pipeline">isLinXu/commontraces-sft-pipeline</a> ·
  漏斗设计说明：<a href="https://github.com/isLinXu/commontraces-sft-pipeline/blob/main/QUALITY_FUNNEL.md">QUALITY_FUNNEL.md</a> ·
  结构化数据：<a href="data/funnel.json">funnel.json</a> / <a href="data/quality_rules.json">quality_rules.json</a> / <a href="data/domain_scan.json">domain_scan.json</a>
</footer>
</div>
</body>
</html>
"""


def render_quality_funnel_md(data, parquet_dir):
    """按漏斗与 Parquet 实时统计刷新 QUALITY_FUNNEL.md 第 3–4 节，消除静态快照过时。"""
    doc_path = os.path.join(ROOT, "QUALITY_FUNNEL.md")
    if not os.path.isfile(doc_path):
        return False
    with open(doc_path, encoding="utf-8") as f:
        doc = f.read()
    begin, end = "<!-- AUTO_STATS_BEGIN -->", "<!-- AUTO_STATS_END -->"
    if begin not in doc or end not in doc:
        return False
    stages = data["stages"]
    raw, last = stages[0], stages[-1]
    top = data["top_drop"] or {"label": "—", "key": "—", "drop": 0, "drop_rate_of_raw": 0.0}
    noise_keys = {"excerpt", "batch", "synthetic"}
    noise_rows = [s for s in stages if s["key"] in noise_keys]
    noise_drop = sum(s["drop"] for s in noise_rows)
    noise_names = " + ".join(f"{s['label']} {fmt(s['drop'])}" for s in noise_rows)
    noise_ratio = noise_drop / raw["kept"] * 100 if raw["kept"] else 0.0
    p_manifest, p_audit = {}, {}
    mp, ap = os.path.join(parquet_dir, "manifest.json"), os.path.join(parquet_dir, "audit.json")
    if os.path.isfile(mp):
        p_manifest = json.load(open(mp, encoding="utf-8"))
    if os.path.isfile(ap):
        p_audit = json.load(open(ap, encoding="utf-8"))
    cnt = p_manifest.get("counts", {})
    hdist = p_audit.get("harness_dist", {})
    top_h = " / ".join(f"{k} {fmt(v)}" for k, v in sorted(hdist.items(), key=lambda x: -x[1])[:3])
    lv = " / ".join(f"{k} {fmt(v)}" for k, v in sorted(data["by_level"].items()))
    oc = " / ".join(f"{k} {fmt(v)}" for k, v in sorted(data["by_outcome"].items()))
    rows = []
    for s in stages:
        drop = "—" if s["step"] == 0 else (
            "0" if s["drop"] == 0 else
            (f"**−{fmt(s['drop'])}**" if s["key"] == top.get("key") else f"−{fmt(s['drop'])}"))
        rate = "—" if s["step"] == 0 else f"{s['drop_rate_of_prev']:.1f}%"
        rows.append(
            f"| {s['label']} | {drop} | {fmt(s['kept'])} | {s['pass_rate_of_raw']:.1f}% | {rate} | {fmt(s['tok'])} |"
        )
    block = f"""## 3. 逐级损耗（{data.get('generated_at') or '最新'} 自动更新）

原始 {fmt(raw['kept'])} 条 / {fmt(raw['tok'])} 估算 token → 通过 **{fmt(last['kept'])} 条 / {fmt(last['tok'])} token（{last['pass_rate_of_raw']:.2f}%）**。

| 阶段 | 本级剔除 | 累计保留 | 总保留率 | 本级剔除率 | 累计 token |
|---|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

每日最新数值以 [`docs/data/funnel.json`](docs/data/funnel.json) 与 Pages 门户为准。

## 4. 关键发现

- **最大损耗环节是 `{top.get('key') or '—'}`（{top.get('label') or '—'}）**：单级剔除 {fmt(top['drop'])} 条，占原始集 {top['drop_rate_of_raw']:.2f}%。源数据 `outcome` 标注并不等于"轨迹质量差"——大量含真实报错与恢复过程的轨迹被标成 `unsure`，筛选时必须结合错误信号与恢复能力判断，不能只看 `outcome`。
- **噪声集中污染**：节选片段、批量模板、合成/未知模型三类合计剔除 {fmt(noise_drop)} 条（{noise_names}），占原始集 {noise_ratio:.2f}%。
- **通过后分布**：{lv}；{oc}；Parquet 侧主要框架为 {top_h}（来自 `audit.json`，口径为过滤后 {fmt(cnt.get('kept', 0))} 条）。
- **下游消费**：干净子集 {fmt(last['kept'])} 条 → `normalize.py` → `sft-parquet/src/clean.py`（OpenAI `tool_calls` 规范化与 1:1 配对修复）→ 32,768 token 过滤后 {fmt(cnt.get('kept', 0))} 条（train {fmt(cnt.get('train', 0))} / validation {fmt(cnt.get('validation', 0))}；超长剔除 {fmt((cnt.get('filtered') or {}).get('over_max_seq_len', 0))}）→ [Hugging Face Parquet](https://huggingface.co/datasets/gatilin/commontraces-sft-parquet)。"""
    i, j = doc.index(begin) + len(begin), doc.index(end)
    new_doc = doc[:i] + "\n" + block + "\n" + doc[j:]
    if new_doc != doc:
        with open(doc_path, "w", encoding="utf-8") as f:
            f.write(new_doc)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default=os.path.dirname(ROOT), help="工作区根目录（含 commontraces/）")
    ap.add_argument("--docs", default=os.path.join(ROOT, "docs"))
    args = ap.parse_args()

    ct = os.path.join(args.work, "commontraces")
    manifest = json.load(open(os.path.join(ct, "clean_subset", "manifest.json"), encoding="utf-8"))
    rules = load_rules(ct)
    data = enrich(manifest, rules)
    os.makedirs(os.path.join(args.docs, "data"), exist_ok=True)
    with open(os.path.join(args.docs, "data", "funnel.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    with open(os.path.join(args.docs, "data", "quality_rules.json"), "w", encoding="utf-8") as f:
        json.dump({"rules": rules, "single_source": "pipeline/quality_rules.py"}, f, ensure_ascii=False, indent=2)
        f.write("\n")
    domain_src = os.path.join(ct, "domain_scan.json")
    if os.path.isfile(domain_src):
        with open(domain_src, "rb") as fi, open(os.path.join(args.docs, "data", "domain_scan.json"), "wb") as fo:
            for chunk in iter(lambda: fi.read(1 << 20), b""):
                fo.write(chunk)
    def read_json(path):
        if os.path.isfile(path):
            try:
                return json.load(open(path, encoding="utf-8"))
            except Exception:
                return {}
        return {}

    sync = read_json(os.path.join(ROOT, "sft-parquet", "data", "LAST_SYNC.json"))
    mirror = read_json(os.path.join(ROOT, "sft-parquet", "data", "RAW_MIRROR.json"))
    domain = read_json(os.path.join(args.docs, "data", "domain_scan.json"))
    built_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    with open(os.path.join(args.docs, "index.html"), "w", encoding="utf-8") as f:
        f.write(render_html(data, built_at, sync, mirror, domain))
    render_quality_funnel_md(data, os.path.join(ROOT, "sft-parquet", "data"))
    print(json.dumps({"status": "ok", "raw": data["source_total"], "passed": data["funnel_passed"],
                      "top_drop": data["top_drop"], "docs": args.docs}, ensure_ascii=False))


if __name__ == "__main__":
    main()
