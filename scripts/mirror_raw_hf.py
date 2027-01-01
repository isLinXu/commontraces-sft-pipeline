#!/usr/bin/env python3
"""将每日拉取的 commontraces 原始 index.jsonl 与 traces/*.jsonl 幂等增量镜像到 Hugging Face。

GitHub 仓库不适合存放 14GB 原始 traces（软上限 1GB / 单文件 100MB），
因此原始数据在 HF 独立数据集仓库中镜像；清洗后 Parquet 仍由 publish_hf.py 发布。

特性：
  - 按远端文件 size 比对，只上传新增/变更文件（每日增量通常几十个）
  - 分批 create_commit（批量 LFS 上传 + 一次提交），避免每个文件产生一次 commit
  - 支持 hf_transfer 加速、有限重试与断点续传（重跑自动跳过已上传）
  - 输出 RAW_MIRROR.json 状态供 GitHub 与数据集卡引用

用法：
  python3 scripts/mirror_raw_hf.py --dry-run
  python3 scripts/mirror_raw_hf.py --limit 20          # 小批量试传
  python3 scripts/mirror_raw_hf.py --batch-size 150
"""
import argparse
import datetime as dt
import glob
import json
import os
import sys
import time

os.environ.setdefault("HF_XET_HIGH_PERFORMANCE", "1")

from huggingface_hub import (  # noqa: E402
    CommitOperationAdd,
    CommitOperationDelete,
    HfApi,
)

DEFAULT_REPO = "gatilin/commontraces-raw-mirror"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.dirname(ROOT)


def sha256_file(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_local(work):
    ct = os.path.join(work, "commontraces")
    items = []
    idx = os.path.join(ct, "index.jsonl")
    if os.path.isfile(idx):
        items.append(("index.jsonl", idx))
    for p in sorted(glob.glob(os.path.join(ct, "traces", "*.jsonl"))):
        items.append(("traces/" + os.path.basename(p), p))
    return items


def remote_index(api, repo):
    out = {}
    info = api.dataset_info(repo_id=repo, files_metadata=True)
    for f in info.siblings:
        out[f.rfilename] = getattr(f, "size", None)
    return out


def main():
    ap = argparse.ArgumentParser(description="Mirror raw commontraces traces to Hugging Face")
    ap.add_argument("--repo", default=DEFAULT_REPO)
    ap.add_argument("--work", default=WORK)
    ap.add_argument("--batch-size", type=int, default=150)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--limit", type=int, default=0, help="Only upload the first N pending files")
    ap.add_argument("--since-days", type=int, default=0,
                    help="Only mirror traces modified within N days (0 = all; index.jsonl always included)")
    ap.add_argument("--delta", action="store_true",
                    help="Mirror only files listed in commontraces/sync_delta.json plus index.jsonl")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--prune", action="store_true", help="Delete remote traces missing locally")
    ap.add_argument("--retries", type=int, default=3)
    args = ap.parse_args()

    api = HfApi()
    try:
        api.dataset_info(args.repo)
    except Exception:
        if args.dry_run:
            print("repo does not exist yet (dry-run):", args.repo, flush=True)
            remote = {}
        else:
            api.create_repo(repo_id=args.repo, repo_type="dataset", private=False, exist_ok=True)
            print("created repo:", args.repo, flush=True)
            remote = {}
    else:
        remote = remote_index(api, args.repo)

    local = collect_local(args.work)
    local_map = {k: v for k, v in local}
    delta_path = os.path.join(args.work, "commontraces", "sync_delta.json")
    if args.delta and os.path.isfile(delta_path):
        delta = json.load(open(delta_path, encoding="utf-8"))
        keys = ["index.jsonl"] + [k for k in (delta.get("added") or []) if k in local_map]
        in_scope = [(k, local_map[k]) for k in dict.fromkeys(keys)]
        scope = "delta"
    else:
        cutoff = time.time() - args.since_days * 86400 if args.since_days > 0 else None
        in_scope = [(k, p) for k, p in local
                    if k == "index.jsonl" or cutoff is None or os.path.getmtime(p) >= cutoff]
        scope = "since_days" if cutoff else "full"
    pending = [(k, p, os.path.getsize(p)) for k, p in in_scope
               if remote.get(k) != os.path.getsize(p)]
    if args.limit:
        pending = pending[:args.limit]
    stale = sorted(k for k in remote if k.startswith("traces/") and k not in local_map)

    plan = {
        "repo": args.repo,
        "scope": scope,
        "since_days": args.since_days,
        "local_files": len(local),
        "local_bytes": sum(os.path.getsize(p) for _, p in local),
        "scope_files": len(in_scope),
        "remote_files": len(remote),
        "pending_files": len(pending),
        "pending_bytes": sum(s for _, _, s in pending),
        "stale_remote_files": len(stale),
        "dry_run": args.dry_run,
    }
    print("PLAN " + json.dumps(plan, ensure_ascii=False), flush=True)
    if args.dry_run:
        return 0

    # 先上传缺失/变更文件，再处理下架文件
    uploaded = 0
    uploaded_bytes = 0
    pruned = 0
    errors = []
    t0 = time.time()
    for i in range(0, len(pending), args.batch_size):
        batch = pending[i:i + args.batch_size]
        ops = [CommitOperationAdd(path_in_repo=k, path_or_fileobj=p) for k, p, _ in batch]
        nbytes = sum(s for _, _, s in batch)
        ok = False
        for attempt in range(1, args.retries + 1):
            try:
                res = api.create_commit(
                    repo_id=args.repo,
                    repo_type="dataset",
                    operations=ops,
                    commit_message=f"chore: mirror raw traces ({len(batch)} files, {nbytes/1e6:.1f} MB)",
                    num_threads=args.threads,
                )
                uploaded += len(batch)
                uploaded_bytes += nbytes
                ok = True
                print(f"BATCH_OK {i//args.batch_size + 1}/{(len(pending)+args.batch_size-1)//args.batch_size} "
                      f"files={len(batch)} bytes={nbytes} oid={res.oid[:12]} "
                      f"elapsed={time.time()-t0:.1f}s", flush=True)
                break
            except Exception as e:
                print(f"BATCH_RETRY {attempt}/{args.retries} batch={i//args.batch_size + 1} "
                      f"{type(e).__name__}: {str(e)[:180]}", flush=True)
                if attempt == args.retries:
                    errors.append({"batch": i // args.batch_size + 1,
                                   "error": f"{type(e).__name__}: {str(e)[:200]}"})
                else:
                    time.sleep(3 * attempt)
        if not ok:
            break

    if args.prune and stale and not errors:
        for i in range(0, len(stale), args.batch_size):
            batch = stale[i:i + args.batch_size]
            ops = [CommitOperationDelete(path_in_repo=k) for k in batch]
            try:
                api.create_commit(
                    repo_id=args.repo,
                    repo_type="dataset",
                    operations=ops,
                    commit_message=f"chore: remove {len(batch)} delisted traces",
                )
                pruned += len(batch)
            except Exception as e:
                errors.append({"prune_batch": i // args.batch_size + 1,
                               "error": f"{type(e).__name__}: {str(e)[:200]}"})
                break

    out_path = os.path.join(ROOT, "sft-parquet", "data", "RAW_MIRROR.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    status = dict(plan, status="ok" if not errors else "partial",
                  uploaded_files=uploaded, uploaded_bytes=uploaded_bytes,
                  pruned_files=pruned, errors=errors,
                  elapsed_sec=round(time.time() - t0, 1),
                  checked_at=dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                  url=f"https://huggingface.co/datasets/{args.repo}")

    # 同步状态文件并记录上传后远端实际文件数（供门户状态条准确展示）
    if not errors:
        try:
            after = remote_index(api, args.repo) if (uploaded or pruned) else remote
            state_files = [
                ("LAST_SYNC.json", os.path.join(ROOT, "sft-parquet", "data", "LAST_SYNC.json")),
                ("RAW_MIRROR.json", out_path),
                ("README.md", os.path.join(ROOT, "hf-dataset-raw", "README.md")),
            ]
            ops = [CommitOperationAdd(path_in_repo=name, path_or_fileobj=p)
                   for name, p in state_files if os.path.isfile(p)]
            after_names = set(after) | {op.path_in_repo for op in ops}
            status["remote_files_after"] = len(after_names)
            status["remote_traces_after"] = sum(1 for k in after_names if k.startswith("traces/"))

            def local_bytes(p):
                with open(p, "rb") as f:
                    return f.read()

            def remote_bytes(name):
                try:
                    p = api.hf_hub_download(repo_id=args.repo, filename=name,
                                            repo_type="dataset", force_download=True)
                    return local_bytes(p)
                except Exception:
                    return None

            need_commit = bool(uploaded or pruned) or any(
                os.path.isfile(p) and remote_bytes(name) != local_bytes(p)
                for name, p in state_files)
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(status, f, ensure_ascii=False, indent=2)
                f.write("\n")
            if ops and need_commit:
                api.create_commit(repo_id=args.repo, repo_type="dataset", operations=ops,
                                  commit_message="docs: sync mirror status and dataset card")
        except Exception as e:
            status["errors"].append({"status_file": str(e)[:200]})
            status["status"] = "partial"

    status.setdefault("remote_files_after",
                      plan["remote_files"] + uploaded - pruned)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(status, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("RESULT " + json.dumps(status, ensure_ascii=False), flush=True)
    return 0 if status["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
