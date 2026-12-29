# commontraces SFT Pipeline

从 [commontraces.org](https://commontraces.org/download-data)（CC0-1.0）增量同步全量 Agent 轨迹，经过质量漏斗清洗、难度分层、多维可视化诊断与消息规范化，最终导出为 Hugging Face Parquet 数据集，供 SFT 训练直接读取。

- **Hugging Face 数据集**：[gatilin/commontraces-sft-parquet](https://huggingface.co/datasets/gatilin/commontraces-sft-parquet)
- **许可证**：源数据 CC0-1.0；本仓库代码 MIT

## 目录结构

```
.
├── pipeline/                 # 同步、分析、漏斗、可视化、规范化全流程
│   ├── sync.py               # 增量同步（按 bytes 校验、并发下载、分批清理）
│   ├── quality_rules.py      # 难度层/主题/工具分类/质量漏斗的单一事实来源
│   ├── pipeline.sh           # 每日一键刷新入口
│   ├── analyze.py / report.py        # 全量语料概览报告
│   ├── difficulty.py / viz.py        # L1-L5 难度分层与概览仪表盘
│   ├── deep_data.py / deep_viz.py    # 15 细桶、漏斗交互、样本浏览器
│   ├── relation_data.py / relation_viz.py  # Sankey、转移矩阵、motif、轨迹显微镜
│   ├── health_data.py / health_viz.py      # 错误归因、恢复、上下文膨胀、失效诊断
│   ├── export_clean.py       # 漏斗规则导出干净子集
│   ├── normalize.py          # 规范化为 {id, messages, metadata}
│   ├── slice_l3.py           # L3 按主题/模型/token 预算切片
│   └── DATASHEET.md          # 干净子集数据卡
├── sft-parquet/              # 独立 Parquet 构建项目
│   ├── config.json           # 清洗/过滤/切分配置
│   ├── src/                  # clean / schema / build / cli / verify
│   ├── tests/                # 单元测试
│   └── README.md             # schema 与 TRL SFTTrainer 接入示例
├── hf-dataset/README.md      # Hugging Face 数据卡模板（发布时动态填充统计）
├── scripts/                  # GitHub Actions 执行脚本
│   ├── publish_hf.py         # 幂等上传 Parquet 与数据卡到 Hugging Face
│   └── check_upstream.py     # 上游索引变化哨兵
├── publish.py                # 本地每日发布器：同步代码+产物 → 提交推送 GitHub
├── sync_repo.sh              # 从本地工作区一键同步代码到本镜像
└── .github/workflows/
    ├── publish-dataset.yml   # push / 定时 / 手动触发：校验 Parquet 并发布到 HF
    └── upstream-watch.yml    # 每日定时检查上游索引是否有新增
```

## 每日自动发布链路

```text
本地 09:00 自动化
  └─ commontraces/pipeline.sh（13GB traces 增量同步 → 漏斗 → 规范化 → 重建 Parquet）
       └─ commontraces-sft-pipeline/publish.py（代码与 data/ 产物同步，有变化才 commit & push）
            └─ GitHub Actions: publish-dataset.yml
                 ├─ unittest + src.verify（schema / tool_call 配对 / 切分无重叠）
                 └─ scripts/publish_hf.py（比对远端 manifest 幂等上传，动态更新数据卡）
                      └─ gatilin/commontraces-sft-parquet

GitHub Actions: upstream-watch.yml（每日 10:00）
  └─ 轻量拉取上游 index.jsonl，与 data/LAST_SYNC.json 比对并在 Actions Summary 报告
```

全量原始 traces 约 13 GB，不适合每天在 GitHub Actions 里重复下载，因此增量同步留在本地；GitHub Actions 承担产物校验、幂等发布、定时兜底与上游哨兵。

### 配置

- GitHub Actions Secret：`HF_TOKEN`（具备 `gatilin/commontraces-sft-parquet` 写权限的 Hugging Face token）。
- 本地发布器使用本机已登录的 `git` 与 `huggingface_hub` 凭证。

### 手动触发

```bash
# 本地只推送代码与产物到 GitHub（由 Actions 完成校验与 HF 发布）
python3 publish.py
python3 publish.py --dry-run            # 预览变更文件

# Actions 失败时本地兜底直传 Hugging Face
python3 publish.py --push-hf

# 或在 GitHub 网页 Actions → "Publish dataset to Hugging Face" → Run workflow
```

## 从零复现

```bash
# 1. 拉取索引与全量 trace（也可直接运行 pipeline.sh 自动完成）
mkdir -p pipeline/traces
curl -fsS --compressed "https://files.commontraces.org/exports/index.jsonl.gz?cb=$(date +%s)" | gunzip > pipeline/index.jsonl
python3 -c 'import json; [print(json.loads(l)["file"]) for l in open("pipeline/index.jsonl")]' \
  | xargs -P 4 -n 1 sh -c 'curl -fsS --compressed --max-time 120 -o "pipeline/traces/$(basename "$0" .gz)" "$0"'

# 2. 全量刷新：同步 → 统计 → 可视化 → 漏斗导出 → 规范化 → 切片
cd pipeline && ./pipeline.sh

# 3. 构建 Hugging Face Parquet 数据集
cd ../sft-parquet
python3 -m pip install pyarrow
python3 -m src.cli
python3 -m src.verify
python3 -m unittest discover -s tests -v
```

每日定时刷新可直接调用 `pipeline/pipeline.sh`；若希望同步重建 Parquet，在其末尾追加 `python3 ../sft-parquet/src.cli`，随后运行 `python3 publish.py` 推送全部更新。

## 流程概览

```
index.jsonl + traces/*.jsonl
   │  sync.py（按 bytes 校验增量同步）
   ▼
quality_rules.py（漏斗单一口径：去节选/批量模板/合成/unsure、零工具、超长、L1 残片）
   ├─► 难度分层 L1–L5 + 4 套交互式诊断仪表盘
   ├─► export_clean.py → clean_subset/
   └─► normalize.py → normalized/sft.jsonl
                          │
                          ▼
                 sft-parquet/src/clean.py（OpenAI tool_calls 规范化 + 1:1 配对修复）
                          │
                          ▼
                 train.parquet / validation.parquet（95/5 分层切分，zstd）
```

## 同步本地改动

在工作区根目录执行 `python3 commontraces-sft-pipeline/publish.py`，即可刷新代码与 Parquet 产物、生成同步摘要并推送到本仓库（自动排除 traces、JSONL 与大型 HTML 产物）。仅同步代码不提交时执行 `./commontraces-sft-pipeline/sync_repo.sh`。
