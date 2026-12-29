#!/usr/bin/env python3
"""上游哨兵：轻量拉取 commontraces 索引，与仓库内 LAST_SYNC.json 比对。"""
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAST = os.path.join(ROOT, "sft-parquet", "data", "LAST_SYNC.json")
INDEX_URL = "https://files.commontraces.org/exports/index.jsonl.gz"


def summary(text):
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(text + "\n")


def fetch_index():
    for attempt in range(1, 4):
        url = f"{INDEX_URL}?cb={int(time.time())}"
        try:
            out = subprocess.run(
                ["curl", "-fsS", "--compressed", "--max-time", "60", url],
                capture_output=True, check=True,
            ).stdout
            h = hashlib.sha256(out).hexdigest()
            n = sum(1 for line in out.splitlines() if line.strip())
            return {"index_rows": n, "index_sha256": h}
        except Exception as e:
            print(f"attempt {attempt} failed: {type(e).__name__}", flush=True)
            if attempt == 3:
                raise
            time.sleep(3 * attempt)


def main():
    up = fetch_index()
    last = {}
    if os.path.isfile(LAST):
        try:
            last = json.load(open(LAST, encoding="utf-8"))
        except Exception:
            pass
    delta = (up["index_rows"] - (last.get("index_rows") or 0)) if last.get("index_rows") else None
    diff = up["index_sha256"] != last.get("index_sha256")
    # 上游索引偶尔处于滚动生成或 CDN 旧缓存状态，行数倒退时不判定为"待同步"
    pending = diff and (delta is None or delta >= 0)
    unstable = diff and not pending
    result = {
        "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "upstream_rows": up["index_rows"],
        "upstream_sha256": up["index_sha256"],
        "last_synced_at": last.get("synced_at"),
        "last_synced_rows": last.get("index_rows"),
        "row_delta": delta,
        "local_sync_pending": pending,
        "upstream_index_unstable": unstable,
    }
    print(json.dumps(result, ensure_ascii=False))
    if unstable:
        summary(
            "## 上游变化哨兵\n\n"
            f"上游索引当前 **{up['index_rows']}** 条，少于本地上次同步的 {last.get('index_rows')} 条"
            f"（差 {delta} 条）。可能是上游正在滚动发布或 CDN 返回旧缓存，暂不判定为待同步。\n"
        )
    elif pending:
        summary(
            "## 上游变化哨兵\n\n"
            f"- 上游索引：**{up['index_rows']}** 条（上次同步 {last.get('index_rows')} 条，"
            f"变化 {delta if delta is not None else '未知'} 条）\n"
            f"- 上次本地同步：{last.get('synced_at') or '未知'}\n"
            "- 待本地 09:00 流水线执行增量同步后，自动推送 GitHub 并触发 Hugging Face 发布。\n"
        )
    else:
        summary(
            "## 上游变化哨兵\n\n"
            f"上游索引与本地同步记录一致（**{up['index_rows']}** 条），无需操作。\n"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
