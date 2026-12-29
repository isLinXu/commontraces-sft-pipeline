#!/usr/bin/env python3
"""提取「关系与微观轨迹」可视化所需数据，输出 relation_data.json。

包含：
  - sankey: harness → 难度层 → 结果 → 质量漏斗(通过/剔除) 的流转计数
  - transitions: 工具类别相邻转移矩阵（总体 + 按层）
  - motifs: 高频工具类别 2/3-gram 工作流模式（总体 + 按层）
  - models: Top 模型多维画像
  - cohorts: 按天 × 难度层 × 质量标记的演化
  - inspector: 分层分结果抽样的单条轨迹工具序列（压缩为 run-length）与首尾文本片段
"""
import collections
import datetime
import json
import os
import random
import statistics
import time

from quality_rules import (
    FUNNEL_RULES, TOOL_CAT_NAMES, estimate_tokens, flags_of, funnel_stages,
    level_of, tool_cat, trace_features,
)

BASE = os.path.dirname(os.path.abspath(__file__))
CAT_IDX = {c: i for i, c in enumerate(TOOL_CAT_NAMES)}


def rle(seq):
    out = []
    for x in seq:
        if out and out[-1][0] == x:
            out[-1][1] += 1
        else:
            out.append([x, 1])
    return out


def main():
    t0 = time.time()
    rows = [json.loads(l) for l in open(os.path.join(BASE, "index.jsonl"), encoding="utf-8")]
    feats = []
    seqs = {}          # id -> (cat_seq, role_rle, first_user, last_assistant)
    for i, r in enumerate(rows):
        path = os.path.join(BASE, "traces", os.path.basename(r["file"])[:-3])
        if not os.path.isfile(path):
            continue
        f = trace_features(r, path)
        cat_seq = []
        role_seq = []
        first_user = ""
        last_asst = ""
        try:
            for line in open(path, encoding="utf-8"):
                if not line.strip():
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if o.get("type") != "message":
                    continue
                m = o.get("message") or {}
                role = m.get("role") or ""
                role_seq.append(role)
                c = m.get("content")
                if isinstance(c, str):
                    if role == "user" and not first_user:
                        first_user = c.strip()[:220]
                    if role == "assistant" and c.strip():
                        last_asst = c.strip()[:220]
                for tc in (m.get("toolCalls") or []):
                    fn = (tc.get("function") or {}).get("name") or tc.get("name") or "?"
                    cat_seq.append(CAT_IDX[tool_cat(fn)])
        except Exception:
            pass
        f["_row"] = r
        f["_basename"] = os.path.basename(r["file"])[:-3]
        feats.append(f)
        seqs[f["id"]] = (cat_seq, rle(role_seq), first_user, last_asst)
        if (i + 1) % 3000 == 0:
            print(f"  {i+1}/{len(rows)}  {time.time()-t0:.1f}s", flush=True)

    # ---------- Sankey ----------
    stages, passed = funnel_stages(feats)
    pass_ids = {f["id"] for f in passed}
    hc = collections.Counter(f["h"] for f in feats)
    top_h = [h for h, _ in hc.most_common(12)]
    h_group = lambda h: h if h in top_h else "其他框架"
    lv_names = ["L1 轻量", "L2 常规", "L3 中等", "L4 复杂", "L5 极复杂"]
    lv_map = {"L1": "L1 轻量", "L2": "L2 常规", "L3": "L3 中等", "L4": "L4 复杂", "L5": "L5 极复杂"}
    oc_names = ["worked", "partly", "failed", "unsure"]
    sankey_links = []
    c1 = collections.Counter((h_group(f["h"]), lv_map[f["lv"]]) for f in feats)
    c2 = collections.Counter((lv_map[f["lv"]], f["o"] if f["o"] in oc_names else "other") for f in feats)
    c3 = collections.Counter((f["o"] if f["o"] in oc_names else "other",
                              "通过" if f["id"] in pass_ids else "剔除") for f in feats)
    for (a, b), v in c1.items():
        sankey_links.append({"s": "h:" + a, "t": "l:" + b, "v": v})
    for (a, b), v in c2.items():
        sankey_links.append({"s": "l:" + a, "t": "o:" + b, "v": v})
    for (a, b), v in c3.items():
        sankey_links.append({"s": "o:" + a, "t": "q:" + b, "v": v})
    sankey_cols = [
        {"col": 0, "nodes": [{"id": "h:" + h, "label": h, "v": sum(1 for f in feats if h_group(f["h"]) == h)} for h in top_h + ["其他框架"]]},
        {"col": 1, "nodes": [{"id": "l:" + l, "label": l, "v": sum(1 for f in feats if lv_map[f["lv"]] == l)} for l in lv_names]},
        {"col": 2, "nodes": [{"id": "o:" + o, "label": o, "v": sum(1 for f in feats if f["o"] == o)} for o in oc_names]},
        {"col": 3, "nodes": [{"id": "q:" + q, "label": "漏斗" + q,
                              "v": len(passed) if q == "通过" else len(feats) - len(passed)} for q in ["通过", "剔除"]]},
    ]

    # ---------- 工具类别转移矩阵 ----------
    K = len(TOOL_CAT_NAMES)
    def build_trans(sub):
        mat = [[0] * K for _ in range(K)]
        for f in sub:
            seq = seqs[f["id"]][0]
            for a, b in zip(seq, seq[1:]):
                mat[a][b] += 1
        return mat
    transitions = {"ALL": build_trans(feats)}
    for lv in ("L1", "L2", "L3", "L4", "L5"):
        transitions[lv] = build_trans([f for f in feats if f["lv"] == lv])

    # ---------- 工作流 motif ----------
    def build_motifs(sub, n):
        c = collections.Counter()
        for f in sub:
            seq = seqs[f["id"]][0]
            # 压缩连续同类调用，再取 n-gram，凸显「阶段」而非重复次数
            comp = [x[0] for x in rle(seq)]
            for i in range(len(comp) - n + 1):
                c[tuple(comp[i:i + n])] += 1
        return [{"seq": list(k), "n": v} for k, v in c.most_common(15)]
    motifs = {}
    for key, sub in [("ALL", feats)] + [(lv, [f for f in feats if f["lv"] == lv]) for lv in ("L1", "L2", "L3", "L4", "L5")]:
        motifs[key] = {"g2": build_motifs(sub, 2), "g3": build_motifs(sub, 3)}

    # ---------- 模型画像 ----------
    mc = collections.Counter(f["m"] for f in feats)
    models = []
    for m, cnt in mc.most_common(20):
        sub = [f for f in feats if f["m"] == m]
        steps = [f["s"] for f in sub]
        toks = [f["_est"] for f in sub]
        cats = set()
        for f in sub:
            cats.update(seqs[f["id"]][0])
        models.append({
            "m": m, "n": cnt,
            "lv": dict(collections.Counter(f["lv"] for f in sub)),
            "oc": dict(collections.Counter(f["o"] for f in sub)),
            "med_s": statistics.median(steps),
            "med_tok": statistics.median(toks),
            "worked": round(sum(1 for f in sub if f["o"] == "worked") / cnt * 100, 1),
            "decided": round(sum(1 for f in sub if f["o"] in ("worked", "partly", "failed")) / cnt * 100, 1),
            "pass_rate": round(sum(1 for f in sub if f["id"] in pass_ids) / cnt * 100, 1),
            "cat_div": len(cats),
            "h": dict(collections.Counter(f["h"] for f in sub).most_common(3)),
        })

    # ---------- 按天队列演化 ----------
    day = lambda ts: datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
    dc = collections.defaultdict(lambda: {"n": 0, "lv": collections.Counter(), "pass": 0, "batch": 0, "unsure": 0})
    for f in feats:
        d = day(f["pub"])
        x = dc[d]
        x["n"] += 1
        x["lv"][f["lv"]] += 1
        x["pass"] += f["id"] in pass_ids
        x["batch"] += "batch" in f["f"]
        x["unsure"] += f["o"] == "unsure"
    cohorts = [{"d": d, "n": x["n"], "lv": dict(x["lv"]), "pass": x["pass"],
                "batch": x["batch"], "unsure": x["unsure"]}
               for d, x in sorted(dc.items())]

    # ---------- 逐条索引（供前端全局联动重算 Sankey / 转移矩阵 / motif） ----------
    days = sorted(dc.keys())
    day_idx = {d: i for i, d in enumerate(days)}
    h_idx = {h: i for i, h in enumerate(top_h + ["其他框架"])}
    m_top = [m for m, _ in mc.most_common(20)]
    m_idx = {m: i for i, m in enumerate(m_top + ["其他模型"])}
    # flags bitmask: 1=excerpt 2=batch 4=synthetic 8=unsure
    flag_bit = {"excerpt": 1, "batch": 2, "synthetic": 4, "unsure": 8}
    flow = []
    seq_all = []
    for f in feats:
        mask = 0
        for k, b in flag_bit.items():
            if k in f["f"]:
                mask |= b
        flow.append([
            h_idx[h_group(f["h"])],
            ["L1", "L2", "L3", "L4", "L5"].index(f["lv"]),
            oc_names.index(f["o"]) if f["o"] in oc_names else 3,
            1 if f["id"] in pass_ids else 0,
            day_idx[day(f["pub"])],
            mask,
            m_idx.get(f["m"], 20),
            f["s"],
            f["_est"],
        ])
        seq_all.append(rle(seqs[f["id"]][0]))

    # ---------- 轨迹显微镜样本（分层分结果抽样） ----------
    random.seed(20261228)
    buckets = collections.defaultdict(list)
    for f in feats:
        buckets[(f["lv"], f["o"])].append(f)
    sample = []
    for key in sorted(buckets):
        arr = buckets[key]
        random.shuffle(arr)
        for f in arr[:14]:
            cat_seq, role_rle, first_user, last_asst = seqs[f["id"]]
            sample.append({
                "id": f["id"], "basename": f["_basename"], "t": f["t"], "n": f["n"],
                "h": f["h"], "m": f["m"], "o": f["o"], "s": f["s"], "lv": f["lv"],
                "pubDay": day(f["pub"]),
                "est": f["_est"], "f": f["f"], "pass": f["id"] in pass_ids,
                "cats": rle(cat_seq), "roles": role_rle,
                "first": first_user, "last": last_asst,
                "url": f["_row"].get("url"),
            })

    out = {
        "generated": int(time.time()),
        "total": len(feats),
        "cats": TOOL_CAT_NAMES,
        "levels": lv_names,
        "outcomes": oc_names,
        "funnel": stages,
        "sankey": {"cols": sankey_cols, "links": sankey_links},
        "transitions": transitions,
        "motifs": motifs,
        "models": models,
        "cohorts": cohorts,
        "inspector": sample,
        "h_names": top_h + ["其他框架"],
        "m_names": m_top + ["其他模型"],
        "days": days,
        "flow": flow,
        "seq": seq_all,
    }
    p = os.path.join(BASE, "relation_data.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print("wrote", p, round(os.path.getsize(p) / 1e6, 2), "MB in", round(time.time() - t0, 1), "s")
    print("sankey links", len(sankey_links), "inspector", len(sample), "models", len(models))


if __name__ == "__main__":
    main()
