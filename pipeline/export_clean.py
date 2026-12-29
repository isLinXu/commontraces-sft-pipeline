#!/usr/bin/env python3
"""按「数据质量漏斗」的默认规则导出干净子集。

规则口径与 deep_viz.py 的 FRULES / quality_rules.py 完全一致，顺序也一致：
  1. 去节选片段         notes 以 Selected / Code excerpt 等开头
  2. 去批量模板         gek swarm / Complete the assignment / Ralph loop 等
  3. 去合成/未知模型    <synthetic> / mixed / 空模型
  4. 去无明确结论       outcome = unsure
  5. 去失败样本         默认关（失败轨迹有诊断价值，可 --on failed 开启）
  6. 去零工具调用       toolCalls = 0
  7. 限长 <= 64k token  估算 token = round(正文字符数 / 4)，可由 --max-tok 调整
  8. 去 L1 超短残片     steps <= 10（仅保留 L2–L5 完整任务）
  9. 正文可解析         JSONL 可解析且至少 1 条 message（结构性保护）

每条规则都可单独开关（--off / --on），并可指定 --max-tok。
输出目录 clean_subset/（可用 --out 指定）：
  index.jsonl            入选 trace 的原始索引行
  L2_index.jsonl … L5_index.jsonl  按难度层拆分
  traces/*.jsonl         入选 trace 的原始 JSONL
  manifest.json          规则配置、逐级漏斗统计、层级画像

采用 staging 目录 + 原子换名，旧子集移入废纸篓，避免残留孤儿文件。
"""
import argparse
import collections
import json
import os
import shutil
import sys
import time

from quality_rules import FUNNEL_RULES, funnel_stages, trace_features, level_of

BASE = os.path.dirname(os.path.abspath(__file__))


def move_to_trash(path):
    """把旧输出目录移到系统废纸篓（可逆、不触发批量删除保护）。"""
    trash = os.path.expanduser("~/.Trash")
    if os.path.isdir(trash):
        name = os.path.basename(path.rstrip("/"))
        dest = os.path.join(trash, f"{name}_{int(time.time())}")
        try:
            os.rename(path, dest)
            return dest
        except OSError:
            pass
    dest = path + ".prev"
    if os.path.exists(dest):
        dest = f"{path}.prev_{int(time.time())}"
    os.rename(path, dest)
    return dest


def main():
    ap = argparse.ArgumentParser(description="按质量漏斗默认规则导出干净子集")
    ap.add_argument("--out", default=os.path.join(BASE, "clean_subset"))
    ap.add_argument("--max-tok", type=int, default=64000, help="长度上限（估算 token），默认 64000")
    ap.add_argument("--off", action="append", default=[], choices=[r["k"] for r in FUNNEL_RULES],
                    help="关闭某条默认规则（可重复）")
    ap.add_argument("--on", action="append", default=[], choices=[r["k"] for r in FUNNEL_RULES],
                    help="开启某条默认关闭的规则（可重复）")
    ap.add_argument("--dry-run", action="store_true", help="仅打印漏斗统计，不写文件")
    args = ap.parse_args()

    enabled = {r["k"] for r in FUNNEL_RULES if r["on"]}
    enabled -= set(args.off)
    enabled |= set(args.on)

    rows = [json.loads(l) for l in open(os.path.join(BASE, "index.jsonl"), encoding="utf-8")]
    feats = []
    missing = 0
    for r in rows:
        path = os.path.join(BASE, "traces", os.path.basename(r["file"])[:-3])
        if not os.path.isfile(path):
            missing += 1
            continue
        f = trace_features(r, path)
        f["_row"] = r
        feats.append(f)

    stages, cur = funnel_stages(feats, enabled=enabled, max_tok=args.max_tok)
    # 结构保护：文件可解析且 >= 1 条 message
    before = len(cur)
    cur = [f for f in cur if f["_parse_ok"]]
    stages.append({"key": "parse_ok", "label": "正文可解析",
                   "kept": len(cur), "drop": before - len(cur),
                   "tok": sum(f["_est"] for f in cur)})

    n = len(rows)
    print(f"索引 {n} 条 · 正文缺失 {missing} 条 · 启用规则 {len(enabled)}/{len(FUNNEL_RULES)} · max_tok={args.max_tok}")
    for st in stages:
        pct = st["kept"] / n * 100 if n else 0
        print(f"  {st['label']:16s} -{st['drop']:6d} -> {st['kept']:6d} ({pct:5.1f}%)  {st['tok']/1e6:7.1f}M tok")

    sel = [f["_row"] for f in cur]
    for f in feats:
        f.pop("_row", None)

    if args.dry_run:
        return

    out = args.out
    staging = out + ".staging"
    if os.path.exists(staging):
        moved = move_to_trash(staging)
        print("旧 staging 已移出:", moved)
    os.makedirs(os.path.join(staging, "traces"), exist_ok=True)

    copied = []
    copy_errors = {}
    for r in sel:
        name = os.path.basename(r["file"])[:-3]
        try:
            with open(os.path.join(BASE, "traces", name), "rb") as src_f, \
                 open(os.path.join(staging, "traces", name), "wb") as dst_f:
                shutil.copyfileobj(src_f, dst_f)
            copied.append(r)
        except OSError as e:
            copy_errors[name] = str(e)
            print(f"  [跳过] {name}: {e}", flush=True)

    with open(os.path.join(staging, "index.jsonl"), "w", encoding="utf-8") as f:
        for r in copied:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    by_level = collections.Counter(level_of(r.get("steps") or 0) for r in copied)
    for lv in ("L2", "L3", "L4", "L5"):
        sub = [r for r in copied if level_of(r.get("steps") or 0) == lv]
        with open(os.path.join(staging, f"{lv}_index.jsonl"), "w", encoding="utf-8") as f:
            for r in sub:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    copied_ids = {r["id"] for r in copied}
    rule_cfg = [
        {"key": r["k"], "name": r["name"], "category": r["cat"], "enabled": r["k"] in enabled,
         "param": args.max_tok if r["k"] == "too_long" else None}
        for r in FUNNEL_RULES
    ]
    rule_cfg.append({"key": "parse_ok", "name": "正文可解析", "category": "结构", "enabled": True})
    manifest = {
        "generated": int(time.time()),
        "source_total": n,
        "funnel_passed": len(sel),
        "selected_total": len(copied),
        "selected_ratio": round(len(copied) / n * 100, 2) if n else 0,
        "total_bytes": sum(r["bytes"] for r in copied),
        "estimated_tokens": sum(f["_est"] for f in cur if f["id"] in copied_ids),
        "by_level": dict(by_level),
        "by_outcome": dict(collections.Counter(r.get("outcome") for r in copied)),
        "by_harness": dict(collections.Counter(r.get("harness") for r in copied).most_common(20)),
        "by_model": dict(collections.Counter(r.get("model") for r in copied).most_common(20)),
        "copy_errors": copy_errors,
        "rules": rule_cfg,
        "funnel": stages,
        "license": "CC0-1.0",
        "files": {
            "index.jsonl": f"{len(copied)} 行，入选 trace 的完整索引字段",
            "L2_index.jsonl": f"{by_level['L2']} 行",
            "L3_index.jsonl": f"{by_level['L3']} 行",
            "L4_index.jsonl": f"{by_level['L4']} 行",
            "L5_index.jsonl": f"{by_level['L5']} 行",
            "traces/": f"{len(copied)} 个原始 JSONL，文件名与索引 file 字段 basename 对应",
        },
    }
    with open(os.path.join(staging, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    if os.path.exists(out):
        moved = move_to_trash(out)
        print("旧子集已移出:", moved)
    os.rename(staging, out)
    print(f"已导出 {len(copied)} 条 / {manifest['total_bytes']/1e6:.1f} MB / {manifest['estimated_tokens']/1e6:.1f}M tok -> {out}")


if __name__ == "__main__":
    main()
