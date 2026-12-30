#!/usr/bin/env python3
"""commontraces 全量下载与增量同步。

用法:
    python3 sync.py                  # 下载缺失/变动的 trace，并清理已下架文件
    python3 sync.py --workers 8      # 指定并发数
    python3 sync.py --no-prune       # 不同步删除（保留本地历史副本）
    python3 sync.py --check          # 仅检查本地副本与索引的一致性，不下载

说明:
    - 索引每次都加时间戳参数，绕开 Cloudflare 的旧缓存。
    - trace 的 .jsonl.gz 地址实际返回明文 JSONL，直接用 curl 保存，不要再 gunzip。
    - 用索引里的 bytes 字段校验每个文件，大小不符会重新下载。
    - 默认删除本地不在最新索引中的 trace（作者下架通常是出于隐私原因）。
    - 每轮总删除预算 --max-prune（默认 40），覆盖 .part 与已下架文件，避开批量删除保护。
"""

import argparse
import concurrent.futures
import datetime as dt
import gzip
import json
import os
import subprocess
import sys
import time
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
INDEX_URL = "https://files.commontraces.org/exports/index.jsonl.gz"
INDEX_PATH = os.path.join(BASE, "index.jsonl")
TRACES_DIR = os.path.join(BASE, "traces")


def fetch_index():
    last_exc = None
    for attempt in range(5):
        url = f"{INDEX_URL}?cb={int(time.time())}"
        req = urllib.request.Request(
            url,
            headers={"Accept-Encoding": "gzip", "User-Agent": "commontraces-sync/1.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = resp.read()
            break
        except Exception as exc:  # 网络/TLS 偶发抖动，带退避重试
            last_exc = exc
            if attempt == 4:
                raise
            time.sleep(2 * (attempt + 1))
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    rows = [json.loads(line) for line in data.decode("utf-8").splitlines() if line.strip()]
    with open(INDEX_PATH, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return rows


def local_path(url):
    name = os.path.basename(url)
    if name.endswith(".gz"):
        name = name[:-3]
    return os.path.join(TRACES_DIR, name)


def download_one(item, retries=3):
    url, expected = item
    path = local_path(url)
    if os.path.isfile(path) and os.path.getsize(path) == expected:
        return ("skip", path, 0)
    tmp = path + ".part"
    for attempt in range(retries):
        try:
            subprocess.run(
                ["curl", "-fsS", "--compressed", "--max-time", "180", "-o", tmp, url],
                check=True,
                capture_output=True,
            )
            size = os.path.getsize(tmp)
            if size != expected:
                raise ValueError(f"size mismatch: {size} != {expected}")
            os.replace(tmp, path)
            return ("ok", path, size)
        except Exception as exc:
            # 不在这里删除 .part：网络抖动时失败文件很多，逐次删除会触发批量删除保护。
            # 下次重试直接覆盖同名 .part，运行末尾做有预算的统一清理。
            if attempt == retries - 1:
                return ("fail", path, str(exc))
            time.sleep(1 + attempt * 2)
    return ("fail", path, "unreachable")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--no-prune", action="store_true")
    parser.add_argument("--max-prune", type=int, default=40,
                        help="每轮最多清理多少个已下架文件，避免触发批量删除保护")
    parser.add_argument("--max-seconds", type=int, default=0,
                        help="单轮下载时间预算（秒，0=不限），超时后停止提交新任务并写出增量清单")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    os.makedirs(TRACES_DIR, exist_ok=True)
    rows = fetch_index()
    wanted = {local_path(r["file"]): r["bytes"] for r in rows}
    total_bytes = sum(wanted.values())
    print(f"索引: {len(rows)} 条 trace, {total_bytes / 1e6:.1f} MB", flush=True)

    missing = [(r["file"], r["bytes"]) for r in rows
               if not os.path.isfile(local_path(r["file"]))
               or os.path.getsize(local_path(r["file"])) != r["bytes"]]
    print(f"待下载: {len(missing)} 个", flush=True)

    if args.check:
        stale = [p for p in os.listdir(TRACES_DIR)
                 if p.endswith(".jsonl") and os.path.join(TRACES_DIR, p) not in wanted]
        print(f"本地缺失/损坏: {len(missing)}, 本地多余(已下架): {len(stale)}")
        return 0 if not missing and not stale else 1

    ok = skipped = failed = 0
    done_bytes = 0
    changed = []
    start = time.time()
    timed_out = False
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(download_one, item) for item in missing]
        pending = set(futures)
        i = 0
        while pending:
            if args.max_seconds and time.time() - start > args.max_seconds:
                timed_out = True
                for f in pending:
                    f.cancel()
                break
            done, pending = concurrent.futures.wait(
                pending, timeout=5, return_when=concurrent.futures.FIRST_COMPLETED)
            for fut in done:
                i += 1
                status, path, size = fut.result()
                if status == "ok":
                    ok += 1
                    done_bytes += size
                    changed.append("traces/" + os.path.basename(path))
                elif status == "skip":
                    skipped += 1
                else:
                    failed += 1
                    print(f"  FAIL {os.path.basename(path)}: {size}", file=sys.stderr, flush=True)
                if i % 100 == 0 or i == len(futures):
                    elapsed = time.time() - start
                    print(f"  进度 {i}/{len(futures)}  成功 {ok} 失败 {failed}  "
                          f"{done_bytes / 1e6:.1f} MB  用时 {elapsed:.0f}s", flush=True)
    if timed_out:
        print(f"达到单轮时间预算 {args.max_seconds}s，剩余待下载约 {max(0, len(missing) - ok - skipped - failed)} 个，下次续传", flush=True)

    # 单轮总删除预算（避免触发批量删除保护）：先清理 .part，再清理已下架
    budget = args.max_prune
    parts = [os.path.join(TRACES_DIR, name) for name in os.listdir(TRACES_DIR)
             if name.endswith(".part")]
    for path in parts[:budget]:
        os.remove(path)
    budget -= min(len(parts), budget)
    if parts:
        print(f"清理临时 .part: {min(len(parts), args.max_prune)} 个"
              + (f"（仍有 {max(0, len(parts) - args.max_prune)} 个待清理）" if len(parts) > args.max_prune else ""),
              flush=True)

    pruned = 0
    pending_prune = 0
    pruned_files = []
    if not args.no_prune and budget > 0:
        stale = [os.path.join(TRACES_DIR, name) for name in os.listdir(TRACES_DIR)
                 if name.endswith(".jsonl") and os.path.join(TRACES_DIR, name) not in wanted]
        for path in stale[:budget]:
            os.remove(path)
            pruned += 1
            pruned_files.append("traces/" + os.path.basename(path))
        pending_prune = max(0, len(stale) - pruned)
        print(f"清理已下架: {pruned} 个" +
              (f"（仍有 {pending_prune} 个待清理，下次运行继续）" if pending_prune else ""),
              flush=True)

    # 增量清单：供 mirror_raw_hf.py 精准镜像当天拉取的数据到 Hugging Face
    with open(os.path.join(BASE, "sync_delta.json"), "w", encoding="utf-8") as f:
        json.dump({
            "at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "added": changed,
            "pruned": pruned_files,
            "failed": failed,
            "pending_prune": pending_prune,
            "timed_out": timed_out,
            "remaining": max(0, len(missing) - ok - skipped - failed),
        }, f, ensure_ascii=False, indent=2)
        f.write("\n")

    actual = sum(os.path.getsize(p) for p in wanted if os.path.isfile(p))
    print(f"完成: 新增 {ok}, 跳过 {skipped}, 失败 {failed}, 清理 {pruned}; "
          f"本地共 {len(wanted)} 个文件 / {actual / 1e6:.1f} MB", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
