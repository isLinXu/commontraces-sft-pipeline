"""主构建流程：输入 JSONL → 清洗修复 → 过滤 → 分层切分 → 输出 Parquet。"""
import collections
import hashlib
import json
import os
import random
import statistics
import time

import pyarrow as pa
import pyarrow.parquet as pq

from .clean import clean_record, estimate_tokens, load_tokenizer
from .schema import SCHEMA, to_row


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def percentile(vals, q):
    if not vals:
        return 0
    s = sorted(vals)
    k = min(len(s) - 1, int((len(s) - 1) * q))
    return s[k]


def stratified_split(rows, val_ratio, seed, stratify_by="level"):
    """按指定列分层切分，保证 train/val 不重叠且难度层分布一致。"""
    rng = random.Random(seed)
    if val_ratio <= 0 or len(rows) < 2:
        return rows, []
    groups = collections.defaultdict(list)
    for r in rows:
        groups[r.get(stratify_by) or "unknown"].append(r)
    train, val = [], []
    for k in sorted(groups):
        arr = groups[k]
        rng.shuffle(arr)
        nv = max(1, round(len(arr) * val_ratio)) if len(arr) >= 2 else 0
        nv = min(nv, len(arr) - 1)
        val.extend(arr[:nv])
        train.extend(arr[nv:])
    rng.shuffle(train)
    rng.shuffle(val)
    return train, val


def build(cfg):
    t0 = time.time()
    os.makedirs(cfg.output_dir, exist_ok=True)
    tokenizer = load_tokenizer(cfg.filter.get("tokenizer"))
    fcfg = cfg.filter
    ccfg = cfg.clean
    max_len = int(fcfg.get("max_seq_len") or 32768)
    min_msgs = int(fcfg.get("min_messages") or 2)
    max_msgs = int(fcfg.get("max_messages") or 0)
    levels = set(fcfg.get("levels") or [])
    outcomes = set(fcfg.get("outcomes") or [])

    audit = collections.Counter()
    reasons = collections.Counter()
    lengths = []
    rows = []

    with open(cfg.input_path, encoding="utf-8") as fin:
        for line in fin:
            if not line.strip():
                continue
            audit["input_records"] += 1
            try:
                rec = json.loads(line)
            except Exception:
                reasons["bad_json"] += 1
                continue
            meta = rec.get("metadata") or {}
            if levels and meta.get("level") not in levels:
                reasons["level_excluded"] += 1
                continue
            if outcomes and meta.get("outcome") not in outcomes:
                reasons["outcome_excluded"] += 1
                continue

            res = clean_record(rec, ccfg)
            for k, v in res["audit"].items():
                audit[k] += v
            if not res["ok"]:
                reasons["clean_" + res["reason"]] += 1
                continue
            msgs = res["messages"]
            if len(msgs) < min_msgs:
                reasons["too_few_messages"] += 1
                continue
            if max_msgs and len(msgs) > max_msgs:
                reasons["too_many_messages"] += 1
                continue
            est = estimate_tokens(msgs, tokenizer)
            lengths.append(est)
            if est > max_len:
                reasons["over_max_seq_len"] += 1
                audit["over_len_tokens"] += est
                continue
            rows.append(to_row(str(rec.get("id") or ""), msgs, meta, est))

    train, val = stratified_split(
        rows, float(cfg.split.get("val_ratio", 0.05)),
        int(cfg.split.get("seed", 42)), cfg.split.get("stratify_by", "level"),
    )

    train_path, val_path = cfg.out_path("train_file"), cfg.out_path("validation_file")
    pq.write_table(pa.Table.from_pylist(train, schema=SCHEMA), train_path, compression="zstd")
    pq.write_table(pa.Table.from_pylist(val, schema=SCHEMA), val_path, compression="zstd")

    manifest = {
        "generated": int(time.time()),
        "input": os.path.relpath(cfg.input_path, cfg.root),
        "input_sha256": sha256_file(cfg.input_path),
        "config": cfg.raw,
        "schema": {f.name: str(f.type) for f in SCHEMA},
        "counts": {
            "input": audit["input_records"],
            "kept": len(rows), "train": len(train), "validation": len(val),
            "filtered": dict(reasons),
        },
        "tokens": {
            "mode": "tokenizer" if tokenizer is not None else "chars/4",
            "max_seq_len": max_len,
            "p50": percentile(lengths, 0.5), "p90": percentile(lengths, 0.9),
            "p99": percentile(lengths, 0.99), "max": max(lengths) if lengths else 0,
            "kept_total": sum(r["est_tokens"] for r in rows),
            "train_total": sum(r["est_tokens"] for r in train),
            "validation_total": sum(r["est_tokens"] for r in val),
        },
        "files": {
            "train": {"path": os.path.basename(train_path), "rows": len(train),
                      "bytes": os.path.getsize(train_path), "sha256": sha256_file(train_path)},
            "validation": {"path": os.path.basename(val_path), "rows": len(val),
                           "bytes": os.path.getsize(val_path), "sha256": sha256_file(val_path)},
        },
        "elapsed_sec": round(time.time() - t0, 2),
    }
    audit_out = {
        "clean_repairs": {k: v for k, v in sorted(audit.items()) if k != "input_records" and not k.startswith("over_len")},
        "reject_reasons": dict(reasons),
        "level_dist": dict(collections.Counter(r["level"] for r in rows)),
        "outcome_dist": dict(collections.Counter(r["outcome"] for r in rows)),
        "harness_dist": dict(collections.Counter(r["harness"] for r in rows)),
        "median_messages": statistics.median([r["n_messages"] for r in rows]) if rows else 0,
        "median_tool_calls": statistics.median([r["n_tool_calls"] for r in rows]) if rows else 0,
    }
    with open(cfg.out_path("manifest_file"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    with open(cfg.out_path("audit_file"), "w", encoding="utf-8") as f:
        json.dump(audit_out, f, ensure_ascii=False, indent=2)
    return manifest, audit_out
