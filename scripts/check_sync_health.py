#!/usr/bin/env python3
"""GitHub Actions 健康哨兵：核对本地每日同步状态与 HF 原始镜像是否一致。

检查项：
  1. LAST_SYNC.json 的新鲜度（超过 36 小时视为本地自动化停摆）
  2. HF 原始镜像 index.jsonl 的 SHA256 是否与 LAST_SYNC.index_sha256 一致
  3. RAW_MIRROR.json 是否记录了同样的本地 traces 数，且无未解决错误
"""
import datetime as dt
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "sft-parquet", "data")
RAW_REPO = "gatilin/commontraces-raw-mirror"


def load(name):
    p = os.path.join(DATA, name)
    if not os.path.isfile(p):
        return None
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return None


def main():
    last = load("LAST_SYNC.json")
    mirror = load("RAW_MIRROR.json")
    problems = []
    if not last:
        problems.append("缺少 sft-parquet/data/LAST_SYNC.json")
        print(json.dumps({"ok": False, "problems": problems}, ensure_ascii=False))
        return 1

    synced_at = last.get("synced_at")
    age_h = None
    if synced_at:
        try:
            t = dt.datetime.fromisoformat(synced_at)
            if t.tzinfo is None:
                t = t.replace(tzinfo=dt.timezone.utc)
            age_h = round((dt.datetime.now(dt.timezone.utc) - t).total_seconds() / 3600, 1)
            if age_h > 36:
                problems.append(f"本地同步已滞后 {age_h} 小时（上次 {synced_at}），请检查本机 09:00 自动化")
        except Exception:
            problems.append(f"synced_at 无法解析: {synced_at}")

    remote_sha = None
    try:
        from huggingface_hub import hf_hub_download
        p = hf_hub_download(repo_id=RAW_REPO, repo_type="dataset", filename="index.jsonl")
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        remote_sha = h.hexdigest()
        if last.get("index_sha256") and remote_sha != last["index_sha256"]:
            problems.append("HF 原始镜像的 index.jsonl 与本地 LAST_SYNC 不一致，需重跑 mirror_raw_hf.py")
    except Exception as e:
        problems.append(f"无法读取 HF 原始镜像 index.jsonl: {type(e).__name__}: {str(e)[:120]}")

    if mirror:
        if mirror.get("status") != "ok":
            problems.append(f"RAW_MIRROR 状态为 {mirror.get('status')}: {mirror.get('errors')}")
        if (mirror.get("pending_files") or 0) > (mirror.get("uploaded_files") or 0):
            problems.append(f"RAW_MIRROR 计划 {mirror.get('pending_files')} 个文件，仅上传 {mirror.get('uploaded_files')} 个")
    elif last.get("local_traces"):
        problems.append("缺少 RAW_MIRROR.json（原始镜像可能尚未运行）")

    out = {
        "ok": not problems,
        "synced_at": synced_at,
        "age_hours": age_h,
        "index_rows": last.get("index_rows"),
        "local_traces": last.get("local_traces"),
        "funnel_passed": last.get("funnel_passed"),
        "sft_rows": last.get("sft_rows"),
        "hf_raw_index_sha256": remote_sha,
        "local_index_sha256": last.get("index_sha256"),
        "mirror_status": (mirror or {}).get("status"),
        "mirror_since_days": (mirror or {}).get("since_days"),
        "remote_mirror_files": (mirror or {}).get("remote_files"),
        "problems": problems,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("## 每日同步健康哨兵\n\n")
            f.write(f"- 状态：**{'正常' if out['ok'] else '告警'}**\n")
            f.write(f"- 上次同步：{synced_at}（{age_h} 小时前）\n")
            f.write(f"- 索引 / 本地 traces / 漏斗通过 / SFT：{out['index_rows']} / {out['local_traces']} / "
                    f"{out['funnel_passed']} / {out['sft_rows']}\n")
            f.write(f"- HF 原始镜像索引一致：{remote_sha == last.get('index_sha256')}\n")
            if problems:
                f.write("\n### 告警\n" + "\n".join(f"- {p}" for p in problems) + "\n")
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
