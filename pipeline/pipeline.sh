#!/bin/bash
# commontraces 每日一键刷新流水线
# 用法：
#   ./pipeline.sh            完整流程（含增量同步）
#   ./pipeline.sh --no-sync  跳过同步，仅用现有 traces/ 重建全部产物
set -euo pipefail
cd "$(dirname "$0")"

LOG=pipeline.log
NSYNC=0
[ "${1:-}" = "--no-sync" ] && NSYNC=1

run() {
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] >>> $*" | tee -a "$LOG"
  "$@" 2>&1 | tee -a "$LOG"
}

echo "=== $(date '+%Y-%m-%d %H:%M:%S') pipeline start (no-sync=$NSYNC) ===" | tee -a "$LOG"
[ "$NSYNC" -eq 0 ] && run python3 sync.py --workers 4
run python3 deep_data.py
run python3 difficulty.py
run python3 viz.py
run python3 deep_viz.py
run python3 relation_data.py
run python3 relation_viz.py
run python3 health_data.py
run python3 health_viz.py
run python3 export_clean.py
run python3 normalize.py
run python3 slice_l3.py
# 工作区完整时：重建 SFT Parquet、校验并自动发布（GitHub Actions 随后校验并同步到 Hugging Face）
if [ -d ../commontraces-sft-parquet ]; then
  run bash -c 'cd ../commontraces-sft-parquet && python3 -m src.cli && python3 -m src.verify'
fi
if [ -f ../commontraces-sft-pipeline/publish.py ]; then
  run python3 ../commontraces-sft-pipeline/publish.py
fi
echo "=== $(date '+%Y-%m-%d %H:%M:%S') pipeline done ===" | tee -a "$LOG"
