#!/bin/bash
# 从本地工作区同步代码到 GitHub 发布镜像（不含 traces / 数据集 / 大型 HTML）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
WORK="$(dirname "$ROOT")"
python3 - "$WORK" "$ROOT" <<'PY'
import glob, json, os, shutil, sys
work, root = sys.argv[1], sys.argv[2]
ct = os.path.join(work, "commontraces")
sp = os.path.join(work, "commontraces-sft-parquet")

# 1) pipeline 代码
pdir = os.path.join(root, "pipeline")
os.makedirs(pdir, exist_ok=True)
files = glob.glob(os.path.join(ct, "*.py")) + [
    os.path.join(ct, "pipeline.sh"), os.path.join(ct, "DATASHEET.md")]
for p in files:
    shutil.copy2(p, os.path.join(pdir, os.path.basename(p)))

# 2) sft-parquet 代码
sdir = os.path.join(root, "sft-parquet")
os.makedirs(sdir, exist_ok=True)
for name in ["config.json", "pyproject.toml", "README.md"]:
    shutil.copy2(os.path.join(sp, name), os.path.join(sdir, name))
for d in ["src", "tests"]:
    shutil.copytree(os.path.join(sp, d), os.path.join(sdir, d),
                    dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

# 3) 让独立项目的默认输入指向镜像内的 pipeline/normalized
cfg_path = os.path.join(sdir, "config.json")
with open(cfg_path, encoding="utf-8") as f:
    cfg = json.load(f)
cfg["input"]["sft_jsonl"] = "../pipeline/normalized/sft.jsonl"
with open(cfg_path, "w", encoding="utf-8") as f:
    json.dump(cfg, f, ensure_ascii=False, indent=2)
    f.write("\n")
print("synced:", len(files), "pipeline files + sft-parquet source")
PY
