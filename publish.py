#!/usr/bin/env python3
"""本地每日发布器：同步代码与最新 Parquet 产物到 GitHub 镜像并推送。

GitHub Actions 在 push 后接管校验与 Hugging Face 数据集发布。

用法：
  python3 publish.py                 # 有变化才 commit + push
  python3 publish.py --dry-run       # 只报告将变更的文件，不提交
  python3 publish.py --push-hf       # 额外本地兜底上传 HF（Actions 失败时使用）
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(ROOT)
STATE = os.path.join(ROOT, ".publish_state.json")
IGNORE_DIRS = {".git", "__pycache__", ".pytest_cache"}
IGNORE_FILES = {".publish_state.json", ".DS_Store"}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def line_count(path):
    if not os.path.isfile(path):
        return None
    n = 0
    with open(path, "rb") as f:
        for _ in f:
            n += 1
    return n


def snapshot(root):
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS]
        for fn in filenames:
            if fn in IGNORE_FILES or fn.endswith(".pyc"):
                continue
            p = os.path.join(dirpath, fn)
            rel = os.path.relpath(p, root)
            out[rel] = sha256_file(p)
    return out


def collect_sync_summary():
    """从本地工作区采集本次同步摘要，写入 LAST_SYNC.json 供 Actions 与哨兵比对。"""
    ct = os.path.join(WORK, "commontraces")
    sp = os.path.join(WORK, "commontraces-sft-parquet")
    idx = os.path.join(ct, "index.jsonl")
    traces_dir = os.path.join(ct, "traces")
    sft = os.path.join(ct, "normalized", "sft.jsonl")
    clean_idx = os.path.join(ct, "clean_subset", "index.jsonl")
    manifest_path = os.path.join(sp, "data", "manifest.json")
    manifest = {}
    if os.path.isfile(manifest_path):
        try:
            manifest = json.load(open(manifest_path, encoding="utf-8"))
        except Exception:
            pass
    summary = {
        "synced_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "index_rows": line_count(idx),
        "index_sha256": sha256_file(idx) if os.path.isfile(idx) else None,
        "local_traces": len([f for f in os.listdir(traces_dir) if f.endswith(".jsonl")])
        if os.path.isdir(traces_dir) else 0,
        "funnel_passed": line_count(clean_idx),
        "sft_rows": line_count(sft),
        "parquet_counts": (manifest.get("counts") or {}),
        "parquet_tokens": (manifest.get("tokens") or {}),
    }
    return summary


def copy_artifacts():
    src = os.path.join(WORK, "commontraces-sft-parquet", "data")
    dst = os.path.join(ROOT, "sft-parquet", "data")
    os.makedirs(dst, exist_ok=True)
    names = ["train.parquet", "validation.parquet", "manifest.json", "audit.json", "RAW_MIRROR.json"]
    copied = []
    for name in names:
        p = os.path.join(src, name)
        if os.path.isfile(p):
            with open(p, "rb") as fi, open(os.path.join(dst, name), "wb") as fo:
                for chunk in iter(lambda: fi.read(1 << 20), b""):
                    fo.write(chunk)
            copied.append(name)
    summary = collect_sync_summary()
    with open(os.path.join(dst, "LAST_SYNC.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return copied, summary


def copy_pages():
    """刷新 GitHub Pages 的仪表盘副本与数据质量漏斗门户。"""
    import glob
    import subprocess
    ct = os.path.join(WORK, "commontraces")
    dash = os.path.join(ROOT, "docs", "dashboards")
    os.makedirs(dash, exist_ok=True)
    copied = []
    for p in sorted(glob.glob(os.path.join(ct, "*.html"))):
        dst = os.path.join(dash, os.path.basename(p))
        with open(p, "rb") as fi, open(dst, "wb") as fo:
            for chunk in iter(lambda: fi.read(1 << 20), b""):
                fo.write(chunk)
        copied.append(os.path.basename(p))
    res = subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts", "render_pages.py"),
         "--work", WORK, "--docs", os.path.join(ROOT, "docs")],
        capture_output=True, text=True, check=True,
    )
    print(res.stdout.strip())
    return copied


def run(cmd, check=True):
    return subprocess.run(cmd, cwd=ROOT, check=check, capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser(description="Publish daily commontraces updates to GitHub")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--push-hf", action="store_true", help="Also push dataset to HF locally")
    ap.add_argument("--message", default=None)
    args = ap.parse_args()

    sync_sh = os.path.join(ROOT, "sync_repo.sh")
    if not args.dry_run:
        res = run(["bash", sync_sh])
        print(res.stdout.strip())
    copied, summary = copy_artifacts()
    dashboards = copy_pages()

    before = {}
    if os.path.isfile(STATE):
        try:
            before = json.load(open(STATE, encoding="utf-8")).get("files", {})
        except Exception:
            pass
    after = snapshot(ROOT)
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    removed = sorted(k for k in before if k not in after)
    status = {
        "artifacts": copied,
        "dashboards": dashboards,
        "index_rows": summary["index_rows"],
        "local_traces": summary["local_traces"],
        "funnel_passed": summary["funnel_passed"],
        "sft_rows": summary["sft_rows"],
        "changed_files": changed,
        "removed_files": removed,
        "pushed": False,
    }
    if not changed and not removed:
        print(json.dumps(dict(status, status="no-changes"), ensure_ascii=False))
        return 0

    if args.dry_run:
        print(json.dumps(dict(status, status="dry-run"), ensure_ascii=False))
        return 0

    ts = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    msg = args.message or f"chore: daily sync {ts} (traces={summary['local_traces']}, sft={summary['sft_rows']})"
    run(["git", "add", "-A"])
    if run(["git", "diff", "--cached", "--quiet"], check=False).returncode != 0:
        run(["git", "commit", "-q", "-m", msg])
    run(["git", "push", "origin", "main"])
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump({"files": after, "last_push": ts}, f, ensure_ascii=False, indent=2)
    status["pushed"] = True
    status["status"] = "pushed"
    status["commit_message"] = msg
    print(json.dumps(status, ensure_ascii=False))

    if args.push_hf:
        pub = os.path.join(ROOT, "scripts", "publish_hf.py")
        res = subprocess.run([sys.executable, pub], cwd=ROOT)
        return res.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
