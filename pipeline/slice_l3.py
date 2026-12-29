#!/usr/bin/env python3
"""按主题 / 模型 / token 预算对 L3 再切分，输出 l3_slices/。

产物：
  l3_slices/by_topic/<topic>.jsonl      L3 按主主题拆分（13 类）
  l3_slices/by_model_top.jsonl          模型 >= 10 条的 L3 子集
  l3_slices/l3_le_32k.jsonl             L3 且估算 token <= 32k
  l3_slices/l3_le_64k.jsonl             L3 且估算 token <= 64k
  l3_slices/l3_long.jsonl               L3 且估算 token > 64k（长程样本，训练注意预算）
  l3_slices/slices.json                 切片清单与统计
"""
import collections
import json
import os
import re

from quality_rules import topic_of as _topic_of

BASE = os.path.dirname(os.path.abspath(__file__))
SFT = os.path.join(BASE, "normalized", "sft.jsonl")
OUT = os.path.join(BASE, "l3_slices")


def topic_of(meta):
    return _topic_of((meta.get("title") or "") + " " + (meta.get("notes") or ""))


def write_jsonl(path, recs):
    with open(path, "w", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main():
    os.makedirs(os.path.join(OUT, "by_topic"), exist_ok=True)
    rows = [json.loads(l) for l in open(SFT, encoding="utf-8")]
    # 加 chars 便于长度判断
    for d in rows:
        d["metadata"]["chars"] = sum(len(m.get("content") or "") for m in d["messages"])

    l3 = [d for d in rows if d["metadata"]["level"] == "L3"]
    slices = {"l3_total": len(l3), "topics": {}, "budgets": {}, "models": {}}
    by_topic = collections.defaultdict(list)
    for d in l3:
        by_topic[topic_of(d["metadata"])].append(d)
    for t, recs in sorted(by_topic.items(), key=lambda x: -len(x[1])):
        fn = os.path.join(OUT, "by_topic", re.sub(r"[^\w\u4e00-\u9fff]+", "_", t) + ".jsonl")
        write_jsonl(fn, recs)
        slices["topics"][t] = {"count": len(recs), "file": os.path.relpath(fn, OUT)}

    def est_tok(d): return d["metadata"]["chars"] // 4
    bud = {
        "l3_le_32k": [d for d in l3 if est_tok(d) <= 32000],
        "l3_le_64k": [d for d in l3 if est_tok(d) <= 64000],
        "l3_long": [d for d in l3 if est_tok(d) > 64000],
    }
    for k, recs in bud.items():
        write_jsonl(os.path.join(OUT, k + ".jsonl"), recs)
        slices["budgets"][k] = {"count": len(recs), "file": k + ".jsonl",
                                "nonzero_chars": sum(d["metadata"]["chars"] for d in recs)}

    mc = collections.Counter(d["metadata"]["model"] for d in l3)
    top_models = [m for m, n in mc.most_common() if n >= 10]
    top_recs = [d for d in l3 if d["metadata"]["model"] in top_models]
    write_jsonl(os.path.join(OUT, "by_model_top.jsonl"), top_recs)
    slices["models"] = {"threshold": 10, "count": len(top_recs),
                        "models": {m: mc[m] for m in top_models}}

    with open(os.path.join(OUT, "slices.json"), "w", encoding="utf-8") as f:
        json.dump(slices, f, ensure_ascii=False, indent=2)
    print(json.dumps(slices, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
