#!/usr/bin/env python3
"""按难度对 commontraces 分层分析，输出 difficulty.json。

难度定义：
  核心分层使用 steps（步骤数）——官方元数据，最稳健，五档：
    L1 轻量 2-10 / L2 常规 11-30 / L3 中等 31-100 / L4 复杂 101-300 / L5 极复杂 301+
  同时计算复合难度分 D（0-100），融合 4 个维度的对数标准化：
    steps(35%) + tool_calls(25%) + user_turns(20%) + log(bytes)(20%)
  用于校验分层与散点可视化。
"""
import collections
import json
import math
import os
import re
import statistics

from quality_rules import BATCH_RE, EXCERPT_RE, TOPICS

BASE = os.path.dirname(os.path.abspath(__file__))
rows = [json.loads(l) for l in open(os.path.join(BASE, "index.jsonl"), encoding="utf-8")]

LEVELS = [
    ("L1 轻量", 2, 10),
    ("L2 常规", 11, 30),
    ("L3 中等", 31, 100),
    ("L4 复杂", 101, 300),
    ("L5 极复杂", 301, 10**9),
]

TOPIC_RE = [(name, re.compile(pat, re.I)) for name, pat in TOPICS]


def level_of(steps):
    for name, lo, hi in LEVELS:
        if lo <= steps <= hi:
            return name
    return LEVELS[-1][0]


def main():
    recs = []
    for r in rows:
        path = os.path.join(BASE, "traces", os.path.basename(r["file"])[:-3])
        tool_calls = user_turns = messages = 0
        tools = collections.Counter()
        if os.path.isfile(path):
            for line in open(path, encoding="utf-8"):
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                if obj.get("type") != "message":
                    continue
                msg = obj.get("message") or {}
                role = msg.get("role")
                messages += 1
                if role == "user":
                    user_turns += 1
                calls = msg.get("toolCalls") or []
                tool_calls += len(calls)
                for c in calls:
                    tools[(c.get("function") or {}).get("name") or c.get("name") or "?"] += 1
        text = (r.get("title") or "") + " " + (r.get("notes") or "")
        hits = [name for name, pat in TOPIC_RE if pat.search(text)]
        recs.append({
            "id": r["id"], "title": r["title"], "harness": r.get("harness") or "unknown",
            "model": r.get("model") or "unknown", "outcome": r.get("outcome") or "unknown",
            "steps": r.get("steps") or 0, "bytes": r.get("bytes") or 0,
            "pictures": r.get("pictures") or 0, "published": r["published"],
            "tool_calls": tool_calls, "user_turns": user_turns, "messages": messages,
            "topics": hits, "primary_topic": hits[0] if hits else "其他/未分类",
            "is_excerpt": bool(EXCERPT_RE.search(r.get("notes") or "")),
            "is_batch": bool(BATCH_RE.search(text)),
            "has_notes": bool(r.get("notes")),
            "top_tools": tools.most_common(3),
            "level": level_of(r.get("steps") or 0),
        })

    # 复合难度分：对四个维度取 log1p 后按全样本 min-max 归一
    dims = {
        "steps": [math.log1p(x["steps"]) for x in recs],
        "tool_calls": [math.log1p(x["tool_calls"]) for x in recs],
        "user_turns": [math.log1p(x["user_turns"]) for x in recs],
        "bytes": [math.log1p(x["bytes"]) for x in recs],
    }
    weights = {"steps": .35, "tool_calls": .25, "user_turns": .20, "bytes": .20}
    norm = {}
    for k, vals in dims.items():
        lo, hi = min(vals), max(vals)
        norm[k] = [(v - lo) / (hi - lo) if hi > lo else 0 for v in vals]
    for i, rec in enumerate(recs):
        rec["score"] = round(100 * sum(weights[k] * norm[k][i] for k in weights), 1)

    # 分层统计
    levels = collections.defaultdict(list)
    for rec in recs:
        levels[rec["level"]].append(rec)

    def summarize(rs):
        n = len(rs)
        def med(key): return round(statistics.median(x[key] for x in rs), 1)
        return {
            "count": n, "share": round(n / len(recs) * 100, 1),
            "total_bytes": sum(x["bytes"] for x in rs),
            "bytes_share": round(sum(x["bytes"] for x in rs) / sum(x["bytes"] for x in recs) * 100, 1),
            "median_steps": med("steps"), "median_tool_calls": med("tool_calls"),
            "median_user_turns": med("user_turns"), "median_bytes": med("bytes"),
            "median_score": med("score"),
            "outcome": dict(collections.Counter(x["outcome"] for x in rs).most_common()),
            "harness": dict(collections.Counter(x["harness"] for x in rs).most_common(8)),
            "topics": dict(collections.Counter(t for x in rs for t in x["topics"]).most_common(10)),
            "excerpt": sum(1 for x in rs if x["is_excerpt"]),
            "batch": sum(1 for x in rs if x["is_batch"]),
            "has_notes": sum(1 for x in rs if x["has_notes"]),
            "pictures": sum(1 for x in rs if x["pictures"]),
            "worked_rate": round(sum(1 for x in rs if x["outcome"] == "worked") / n * 100, 1) if n else 0,
            "failed_rate": round(sum(1 for x in rs if x["outcome"] == "failed") / n * 100, 1) if n else 0,
            "decided_rate": round(sum(1 for x in rs if x["outcome"] in ("worked", "partly", "failed")) / n * 100, 1) if n else 0,
        }

    level_stats = {name: summarize(levels[name]) for name, _, _ in LEVELS}
    # 每层的模型 top6
    level_models = {name: dict(collections.Counter(x["model"] for x in levels[name]).most_common(8))
                    for name, _, _ in LEVELS}
    # 每层 × 主题矩阵（主标签）
    matrix = {}
    for name, _, _ in LEVELS:
        matrix[name] = dict(collections.Counter(x["primary_topic"] for x in levels[name]).most_common(14))
    # 难度分层 × 结果（百分比）
    outcome_pct = {}
    for name, _, _ in LEVELS:
        c = collections.Counter(x["outcome"] for x in levels[name])
        n = len(levels[name])
        outcome_pct[name] = {k: round(v / n * 100, 1) for k, v in c.items()}
    # 散点抽样（每层最多 60 点，便于前端绘图）
    scatter = []
    for name, _, _ in LEVELS:
        rs = sorted(levels[name], key=lambda x: x["score"])
        step = max(1, len(rs) // 60)
        for x in rs[::step][:60]:
            scatter.append({"id": x["id"], "level": name, "steps": x["steps"],
                            "score": x["score"], "tool_calls": x["tool_calls"],
                            "outcome": x["outcome"], "harness": x["harness"],
                            "title": x["title"][:70]})
    # 代表样本（每层 worked 与 failed 各取几条）
    examples = {}
    for name, _, _ in LEVELS:
        rs = levels[name]
        examples[name] = {
            "worked": [{"title": x["title"][:90], "steps": x["steps"], "model": x["model"]}
                       for x in rs if x["outcome"] == "worked"][:3],
            "failed": [{"title": x["title"][:90], "steps": x["steps"], "model": x["model"]}
                       for x in rs if x["outcome"] == "failed"][:3],
        }
    # 质量标记与难度交叉
    quality = {
        "excerpt_by_level": {name: sum(1 for x in levels[name] if x["is_excerpt"]) for name, _, _ in LEVELS},
        "batch_by_level": {name: sum(1 for x in levels[name] if x["is_batch"]) for name, _, _ in LEVELS},
    }
    # 复合难度分相关分析
    def corr(a, b):
        ma, mb = statistics.mean(a), statistics.mean(b)
        num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
        den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
        return round(num / den, 3) if den else 0
    corr_data = {
        "score_vs_steps": corr([x["score"] for x in recs], [math.log1p(x["steps"]) for x in recs]),
        "score_vs_tool_calls": corr([x["score"] for x in recs], [math.log1p(x["tool_calls"]) for x in recs]),
        "score_vs_bytes": corr([x["score"] for x in recs], [math.log1p(x["bytes"]) for x in recs]),
        "score_vs_outcome_worked": corr([x["score"] for x in recs], [1 if x["outcome"] == "worked" else 0 for x in recs]),
        "score_vs_decided": corr([x["score"] for x in recs], [1 if x["outcome"] in ("worked", "partly", "failed") else 0 for x in recs]),
    }

    out = {
        "total": len(recs), "level_names": [x[0] for x in LEVELS],
        "level_stats": level_stats, "level_models": level_models,
        "topic_matrix": matrix, "outcome_pct": outcome_pct,
        "quality": quality, "correlations": corr_data,
        "scatter": scatter, "examples": examples,
        "score_buckets": dict(collections.Counter(
            "0-20" if x["score"] < 20 else "20-40" if x["score"] < 40 else
            "40-60" if x["score"] < 60 else "60-80" if x["score"] < 80 else "80-100"
            for x in recs)),
    }
    with open(os.path.join(BASE, "difficulty.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("total:", len(recs))
    for name, _, _ in LEVELS:
        s = level_stats[name]
        print(f"  {name}: {s['count']:4d} ({s['share']:4.1f}%) bytes={s['bytes_share']:4.1f}% "
              f"med_steps={s['median_steps']:5.0f} med_tools={s['median_tool_calls']:5.0f} "
              f"worked={s['worked_rate']:4.1f}% failed={s['failed_rate']:4.1f}% "
              f"decided={s['decided_rate']:4.1f}% excerpt={s['excerpt']} batch={s['batch']}")
    print("correlations:", corr_data)


if __name__ == "__main__":
    main()
