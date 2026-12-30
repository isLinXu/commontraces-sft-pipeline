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
[ "$NSYNC" -eq 0 ] && run python3 sync.py --workers 4 --max-seconds 900
run python3 deep_data.py
run python3 difficulty.py
run python3 viz.py
run python3 deep_viz.py
run python3 relation_data.py
run python3 relation_viz.py
run python3 health_data.py
run python3 health_viz.py
run python3 domain_scan.py
run python3 domain_viz.py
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
# 将每日拉取的原始 traces 增量镜像到 Hugging Face，随后把镜像状态推送回 GitHub
if [ -f ../commontraces-sft-pipeline/scripts/mirror_raw_hf.py ]; then
  run python3 ../commontraces-sft-pipeline/scripts/mirror_raw_hf.py --delta --prune --batch-size 100 --threads 12 \
    || echo "[$(date '+%Y-%m-%d %H:%M:%S')] WARN raw mirror failed, see RAW_MIRROR.json" | tee -a "$LOG"
  if [ -f ../commontraces-sft-pipeline/publish.py ]; then
    run python3 ../commontraces-sft-pipeline/publish.py
  fi
fi
echo "=== $(date '+%Y-%m-%d %H:%M:%S') pipeline done ===" | tee -a "$LOG"
