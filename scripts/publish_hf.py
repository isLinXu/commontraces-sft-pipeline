#!/usr/bin/env python3
"""幂等上传 Parquet 数据集到 Hugging Face Hub（供 GitHub Actions / 本地兜底调用）。

通过比对远端与本地 data/manifest.json 的内容哈希决定是否上传，避免每日无变化重传。
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import sys
import time

from huggingface_hub import CommitOperationAdd, HfApi

DEFAULT_REPO = "gatilin/commontraces-sft-parquet"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def summary(text):
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(text + "\n")


def render_card(data_dir, card_path):
    """按 manifest.json 与 Parquet 统计动态填充数据卡，避免每日数字过时。"""
    with open(card_path, encoding="utf-8") as f:
        tpl = f.read()
    m = json.load(open(os.path.join(data_dir, "manifest.json"), encoding="utf-8"))
    c, t = m.get("counts", {}), m.get("tokens", {})
    vals = {
        "TRAIN_ROWS": f"{c.get('train', 0):,}",
        "VAL_ROWS": f"{c.get('validation', 0):,}",
        "TOTAL_ROWS": f"{c.get('kept', 0):,}",
        "TRAIN_TOKENS": f"{t.get('train_total', 0):,}",
        "VAL_TOKENS": f"{t.get('validation_total', 0):,}",
        "TOTAL_TOKENS": f"{t.get('kept_total', 0):,}",
        "P50": f"{t.get('p50', 0):,}",
        "P90": f"{t.get('p90', 0):,}",
        "MAX_SEQ_LEN": f"{t.get('max_seq_len', 0):,}",
        "OVER_LEN": f"{(c.get('filtered') or {}).get('over_max_seq_len', 0):,}",
        "BUILT_AT": dt.datetime.fromtimestamp(m["generated"], dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        if m.get("generated") else "未知",
        "LEVEL_DIST": "详见 manifest",
        "OUTCOME_DIST": "详见 manifest",
    }
    try:
        import pyarrow.parquet as pq
        import collections
        lv, oc = collections.Counter(), collections.Counter()
        for name in ("train.parquet", "validation.parquet"):
            tb = pq.read_table(os.path.join(data_dir, name), columns=["level", "outcome"])
            lv.update(tb.column("level").to_pylist())
            oc.update(tb.column("outcome").to_pylist())
        vals["LEVEL_DIST"] = " / ".join(f"{k} {v:,}" for k, v in sorted(lv.items()))
        vals["OUTCOME_DIST"] = " / ".join(f"{k} {v:,}" for k, v in sorted(oc.items()))
    except Exception as e:
        print(f"card stats fallback: {type(e).__name__}", flush=True)
    for k, v in vals.items():
        tpl = tpl.replace("{{" + k + "}}", v)
    return tpl


def remote_file(api, repo, filename, retries=3):
    for i in range(1, retries + 1):
        try:
            p = api.hf_hub_download(repo_id=repo, filename=filename,
                                    repo_type="dataset", force_download=True)
            with open(p, "rb") as f:
                return f.read()
        except Exception:
            if i == retries:
                return None
            time.sleep(2 * i)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=DEFAULT_REPO)
    ap.add_argument("--data-dir", default=os.path.join(ROOT, "sft-parquet", "data"))
    ap.add_argument("--card", default=os.path.join(ROOT, "hf-dataset", "README.md"))
    args = ap.parse_args()

    api = HfApi()
    local_manifest = os.path.join(args.data_dir, "manifest.json")
    if not os.path.isfile(local_manifest):
        raise FileNotFoundError(local_manifest)
    local_hash = sha256_file(local_manifest)
    remote_manifest = remote_file(api, args.repo, "data/manifest.json")
    remote_hash = sha256_bytes(remote_manifest) if remote_manifest else None
    if remote_hash == local_hash:
        files = api.list_repo_files(repo_id=args.repo, repo_type="dataset")
        if "data/train.parquet" in files and "data/validation.parquet" in files:
            # 数据集主体未变时仍需同步状态小文件，避免 RAW_MIRROR.json 等停留在旧快照
            status_files = ["LAST_SYNC.json", "RAW_MIRROR.json", "audit.json"]
            ops = []
            for name in status_files:
                local_p = os.path.join(args.data_dir, name)
                if not os.path.isfile(local_p):
                    continue
                with open(local_p, "rb") as f:
                    local_b = f.read()
                remote_b = remote_file(api, args.repo, "data/" + name)
                if remote_b != local_b:
                    ops.append(CommitOperationAdd(path_in_repo="data/" + name,
                                                  path_or_fileobj=local_b))
            if ops:
                api.create_commit(repo_id=args.repo, repo_type="dataset", operations=ops,
                                  commit_message="chore: sync upstream status files")
                out = {"status": "sync-status-updated", "manifest_sha256": local_hash,
                       "files": [op.path_in_repo for op in ops],
                       "repo": args.repo, "url": f"https://huggingface.co/datasets/{args.repo}"}
                print(json.dumps(out, ensure_ascii=False))
                summary(f"**Hugging Face 数据集主体未变**，仅更新 `{', '.join(op.path_in_repo for op in ops)}`（manifest `{local_hash[:12]}`）")
                return 0
            out = {"status": "up-to-date", "manifest_sha256": local_hash,
                   "repo": args.repo, "url": f"https://huggingface.co/datasets/{args.repo}"}
            print(json.dumps(out, ensure_ascii=False))
            summary(f"**Hugging Face 数据集已是最新**：`{args.repo}` · manifest `{local_hash[:12]}`（跳过上传）")
            return 0

    err = None
    commit = None
    for attempt in range(1, 4):
        try:
            res = api.upload_folder(
                repo_id=args.repo,
                repo_type="dataset",
                folder_path=args.data_dir,
                path_in_repo="data",
                commit_message=f"chore: daily dataset sync {dt.datetime.now().strftime('%Y-%m-%d %H:%M')}",
            )
            commit = res.oid
            if os.path.isfile(args.card):
                api.upload_file(
                    repo_id=args.repo,
                    repo_type="dataset",
                    path_or_fileobj=render_card(args.data_dir, args.card).encode("utf-8"),
                    path_in_repo="README.md",
                    commit_message="docs: sync dataset card",
                )
            err = None
            break
        except Exception as e:
            err = e
            print(f"attempt {attempt} failed: {type(e).__name__}: {str(e)[:180]}", flush=True)
            if attempt < 3:
                time.sleep(3 * attempt)

    if err:
        raise err

    out = {"status": "uploaded", "manifest_sha256": local_hash,
           "commit": commit, "repo": args.repo,
           "url": f"https://huggingface.co/datasets/{args.repo}"}
    print(json.dumps(out, ensure_ascii=False))
    summary(f"**Hugging Face 数据集已更新**：`{args.repo}` · commit `{commit}` · manifest `{local_hash[:12]}`")
    return 0


if __name__ == "__main__":
    sys.exit(main())
