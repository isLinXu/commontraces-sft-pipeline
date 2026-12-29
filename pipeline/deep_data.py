#!/usr/bin/env python3
"""逐条提取精简特征供深度可视化交互下钻，输出 deep_data.json。
不含正文，仅元数据 + 统计 + 工具类别 + 质量标记，约 3-5 MB。
规则口径统一由 quality_rules.py 提供。
"""
import json
import os
import time

from quality_rules import FINE_BINS, TOOL_CAT_NAMES, trace_features

BASE = os.path.dirname(os.path.abspath(__file__))


def main():
    t0 = time.time()
    rows = [json.loads(l) for l in open(os.path.join(BASE, "index.jsonl"), encoding="utf-8")]
    recs = []
    for i, r in enumerate(rows):
        path = os.path.join(BASE, "traces", os.path.basename(r["file"])[:-3])
        if not os.path.isfile(path):
            continue
        f = trace_features(r, path)
        f.pop("_parse_ok", None)
        f.pop("_est", None)
        recs.append(f)
        if (i + 1) % 2000 == 0:
            print(f"  {i+1}/{len(rows)}  {time.time()-t0:.1f}s", flush=True)

    out = {
        "generated": int(time.time()),
        "total": len(recs),
        "fine_bins": [b[0] for b in FINE_BINS],
        "cats": TOOL_CAT_NAMES,
        "recs": recs,
    }
    p = os.path.join(BASE, "deep_data.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print("wrote", p, round(os.path.getsize(p) / 1e6, 2), "MB in", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()
