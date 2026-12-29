"""产出 Parquet 的独立一致性校验：schema、角色、工具调用配对、切分无重叠。"""
import json
import sys

import pyarrow.parquet as pq

from .config import Config, overrides_from_args, parse_args
from .schema import SCHEMA


def verify_parquet(path):
    t = pq.read_table(path)
    errors = []
    if t.schema != SCHEMA:
        errors.append(f"schema mismatch: {path}")
    ids = set()
    for row in t.to_pylist():
        rid = row["id"]
        if rid in ids:
            errors.append(f"duplicate id {rid}")
        ids.add(rid)
        declared, used = [], []
        for m in row["messages"]:
            if m["role"] not in ("system", "user", "assistant", "tool"):
                errors.append(f"{rid}: bad role {m['role']}")
            if m["role"] == "tool":
                used.append(m["tool_call_id"])
            for tc in (m.get("tool_calls") or []):
                if m["role"] != "assistant":
                    errors.append(f"{rid}: tool_calls on {m['role']}")
                fn = tc.get("function") or {}
                if not tc.get("id") or not fn.get("name") or not isinstance(fn.get("arguments"), str):
                    errors.append(f"{rid}: malformed tool_call")
                else:
                    try:
                        json.loads(fn["arguments"])
                    except Exception:
                        errors.append(f"{rid}: non-JSON arguments")
                    declared.append(tc["id"])
        if len(declared) != len(set(declared)) or len(used) != len(set(used)) or set(declared) != set(used):
            errors.append(f"{rid}: tool_call pairing mismatch ({len(declared)} vs {len(used)})")
    return len(ids), errors


def main(argv=None):
    args = parse_args(argv)
    # 校验仅依赖已产出的 Parquet，不要求原始 sft.jsonl 存在（便于云端 CI 独立校验）
    cfg = Config.load(args.config, overrides_from_args(args), require_input=False)
    tr, vr = cfg.out_path("train_file"), cfg.out_path("validation_file")
    n_tr, e_tr = verify_parquet(tr)
    n_vr, e_vr = verify_parquet(vr)
    a = pq.read_table(tr, columns=["id"])["id"].to_pylist()
    b = pq.read_table(vr, columns=["id"])["id"].to_pylist()
    overlap = set(a) & set(b)
    ok = not (e_tr or e_vr or overlap)
    print(json.dumps({"ok": ok, "train": n_tr, "validation": n_vr,
                      "overlap": len(overlap), "errors": (e_tr + e_vr)[:20]}, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
