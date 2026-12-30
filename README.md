# commontraces SFT Pipeline

从 [commontraces.org](https://commontraces.org/download-data)（CC0-1.0）增量同步全量 Agent 轨迹，经过质量漏斗清洗、难度分层、多维可视化诊断与消息规范化，最终导出为 Hugging Face Parquet 数据集，供 SFT 训练直接读取。

- **GitHub Pages**：[数据质量分析漏斗与可视化门户](https://islinxu.github.io/commontraces-sft-pipeline/)
- **Hugging Face · 清洗后 SFT 数据集**：[gatilin/commontraces-sft-parquet](https://huggingface.co/datasets/gatilin/commontraces-sft-parquet)
- **Hugging Face · 每日原始 traces 镜像**：[gatilin/commontraces-raw-mirror](https://huggingface.co/datasets/gatilin/commontraces-raw-mirror)
- **漏斗设计说明**：[QUALITY_FUNNEL.md](QUALITY_FUNNEL.md)
- **许可证**：源数据 CC0-1.0；本仓库代码 MIT

## 目录结构

```
.
├── pipeline/                 # 同步、分析、漏斗、可视化、规范化全流程
│   ├── sync.py               # 增量同步（按 bytes 校验、并发下载、分批清理、输出 sync_delta.json）
│   ├── sync_delta.json       # 本次同步新增/下架清单，供原始 traces 精准镜像
│   ├── quality_rules.py      # 难度层/主题/工具分类/质量漏斗的单一事实来源
│   ├── pipeline.sh           # 每日一键刷新入口
│   ├── analyze.py / report.py        # 全量语料概览报告
│   ├── difficulty.py / viz.py        # L1-L5 难度分层与概览仪表盘
│   ├── deep_data.py / deep_viz.py    # 15 细桶、漏斗交互、样本浏览器
│   ├── relation_data.py / relation_viz.py  # Sankey、转移矩阵、motif、轨迹显微镜
│   ├── health_data.py / health_viz.py      # 错误归因、恢复、上下文膨胀、失效诊断
│   ├── domain_scan.py / domain_viz.py      # 学科科研 / 前沿工程 / 生产环境专题扫描与下钻
│   ├── export_clean.py       # 漏斗规则导出干净子集
│   ├── normalize.py          # 规范化为 {id, messages, metadata}
│   ├── slice_l3.py           # L3 按主题/模型/token 预算切片
│   └── DATASHEET.md          # 干净子集数据卡
├── sft-parquet/              # 独立 Parquet 构建项目与每日同步状态
│   ├── config.json           # 清洗/过滤/切分配置
│   ├── src/                  # clean / schema / build / cli / verify
│   ├── tests/                # 单元测试
│   ├── data/LAST_SYNC.json   # 最近一次同步/重建状态
│   ├── data/RAW_MIRROR.json  # 最近一次原始 traces 镜像状态
│   └── README.md             # schema 与 TRL SFTTrainer 接入示例
├── hf-dataset/README.md      # SFT 数据集卡模板（发布时动态填充统计）
├── hf-dataset-raw/README.md  # 原始 traces 镜像数据卡
├── scripts/                  # GitHub Actions 与页面生成脚本
│   ├── publish_hf.py         # 幂等上传清洗后 Parquet 与数据卡到 Hugging Face
│   ├── mirror_raw_hf.py      # 幂等增量镜像 14GB 原始 traces 到 Hugging Face
│   ├── check_sync_health.py  # 核对 GitHub / 双 HF 仓库的同步一致性
│   ├── check_upstream.py     # 上游索引变化哨兵
│   └── render_pages.py       # 从漏斗清单与 quality_rules.py 生成 Pages 门户
├── docs/                     # GitHub Pages 站点（main/docs 自动发布）
│   ├── index.html            # 数据质量漏斗门户（规则、逐级统计、损耗、仪表盘入口）
│   ├── dashboards/           # 6 套交互式诊断仪表盘副本
│   └── data/                 # funnel.json / quality_rules.json / domain_scan.json
├── QUALITY_FUNNEL.md         # 漏斗设计、规则与口径一致性说明
├── publish.py                # 本地每日发布器：同步代码+产物+Pages → 提交推送 GitHub
├── sync_repo.sh              # 从本地工作区一键同步代码到本镜像
└── .github/workflows/
    ├── publish-dataset.yml   # push / 定时 / 手动触发：校验 Parquet 并发布到 HF
    ├── upstream-watch.yml    # 每日定时检查上游索引是否有新增
    └── sync-health.yml       # 每日复核 GitHub / HF 双仓库同步状态
```

## 数据质量分析漏斗

漏斗的单一事实来源是 [`pipeline/quality_rules.py`](pipeline/quality_rules.py)：`export_clean.py`、`deep_viz.py`、`relation_data.py`、`health_data.py` 与 GitHub Pages 门户全部复用同一套规则与顺序，避免导出口径与可视化漂移。

| # | 规则 | 类别 | 默认 | 说明 |
|---:|---|---|---|---|
| 1 | `excerpt` 去节选片段 | 噪声 | 开 | 剔除截断/节选式轨迹 |
| 2 | `batch` 去批量模板 | 噪声 | 开 | 剔除 `Complete the assignment`、gek 批量模板等 |
| 3 | `synthetic` 去合成/未知模型 | 噪声 | 开 | 剔除 `<synthetic>` 与未知模型标记 |
| 4 | `unsure` 去无明确结论 | 标注 | 开 | 剔除 `outcome=unsure` |
| 5 | `failed` 去失败样本 | 标注 | **关** | 失败轨迹含真实报错与恢复模式，保留作诊断 |
| 6 | `zero_tc` 去零工具调用 | 结构 | 开 | 无 `toolCalls` 的纯对话残片 |
| 7 | `too_long` 限长 | 结构 | 开 | 估算 token > 64,000（`chars/4`） |
| 8 | `short` 去 L1 超短残片 | 结构 | 开 | `steps <= 10` |

逐级统计（2026-12-30 快照，每日随同步自动更新；最新值见 [Pages 漏斗门户](https://islinxu.github.io/commontraces-sft-pipeline/) 与 [`docs/data/funnel.json`](docs/data/funnel.json)）：

| 阶段 | 本级剔除 | 累计保留 | 占总保留率 | 估算 token |
|---|---:|---:|---:|---:|
| 原始集 | — | 18,799 | 100.0% | 1,298,443,425 |
| 去节选片段 | −616 | 18,183 | 96.7% | 1,298,263,151 |
| 去批量模板 | −2,430 | 15,753 | 83.8% | 1,146,232,693 |
| 去合成/未知模型 | −1,578 | 14,175 | 75.4% | 1,077,843,012 |
| 去无明确结论 | **−10,842** | 3,333 | 17.7% | 178,777,211 |
| 去零工具调用 | −299 | 3,034 | 16.1% | 174,185,503 |
| 限长 ≤64k | −630 | 2,404 | 12.8% | 45,112,072 |
| 去 L1 超短残片 | −226 | **2,178** | **11.6%** | 43,091,445 |
| 正文可解析 | 0 | 2,178 | 11.6% | 43,091,445 |

**关键结论**：最大单一损耗是 `unsure`（−10,842，占原始集 57.7%），其次为批量模板（−2,430）与合成/未知模型（−1,578）。源数据 `outcome` 标注不可靠——大量含真实工具报错的轨迹被标为 `unsure`，因此筛选训练数据时不能只看 `outcome`；详细设计与下钻方法见 [QUALITY_FUNNEL.md](QUALITY_FUNNEL.md)。

## 可视化仪表盘（GitHub Pages）

站点由 `main` 分支的 `docs/` 目录自动构建，随每日同步刷新：[https://islinxu.github.io/commontraces-sft-pipeline/](https://islinxu.github.io/commontraces-sft-pipeline/)

门户首页汇集**每日同步状态条**（上游索引、本地 traces、HF 原始镜像、Parquet 行数）、漏斗逐级统计与损耗排序、学科科研/前沿工程专题摘要、6 套仪表盘导航与结构化数据下载入口；所有看板与 `docs/data/*.json` 均由 `publish.py` 每日自动刷新。

| 仪表盘 | 内容 |
|---|---|
| [漏斗门户](https://islinxu.github.io/commontraces-sft-pipeline/) | 漏斗规则、逐级统计、损耗排序、仪表盘导航 |
| [深度仪表盘](https://islinxu.github.io/commontraces-sft-pipeline/dashboards/deep_dashboard.html) | **可交互漏斗**：开关 8 条规则、调 `max_tok`、漏斗/瀑布切换、15 细桶、样本浏览器 |
| [关系与工作流](https://islinxu.github.io/commontraces-sft-pipeline/dashboards/relation_dashboard.html) | 框架 → 难度 → 结果 → 漏斗桑基流转、9×9 工具转移矩阵、motif、模型画像 |
| [健康度与失效诊断](https://islinxu.github.io/commontraces-sft-pipeline/dashboards/health_dashboard.html) | 错误归因、恢复能力、上下文膨胀曲线、效率前沿、诊断案例时间线 |
| [学科科研 · 前沿工程专题](https://islinxu.github.io/commontraces-sft-pipeline/dashboards/domain_dashboard.html) | 高置信学科/前沿工程/生产环境专题扫描与候选样本下钻（含 gek silicon 芯片 EDA 富矿） |
| [难度分层概览](https://islinxu.github.io/commontraces-sft-pipeline/dashboards/difficulty_dashboard.html) | L1–L5 分层、复合难度分 D、主题与工具类别分布 |
| [全量语料分析报告](https://islinxu.github.io/commontraces-sft-pipeline/dashboards/commontraces_分析报告.html) | 早期语料归纳总结（历史快照） |

## 每日自动发布链路

```text
本地 09:00 自动化
  └─ commontraces/pipeline.sh（14GB traces 增量同步 → 漏斗 → 6 套可视化 → 规范化 → 重建 Parquet）
       ├─ commontraces-sft-pipeline/publish.py（同步代码、data/ 产物与 docs/ 门户+仪表盘，有变化才 commit & push）
       │    ├─ GitHub Pages（main/docs）：漏斗门户与 6 套交互仪表盘自动更新
       │    └─ GitHub Actions: publish-dataset.yml
       │         ├─ unittest + src.verify（schema / tool_call 配对 / 切分无重叠）+ Pages 产物校验
       │         └─ scripts/publish_hf.py（比对远端 manifest 幂等上传，动态更新数据卡）
       │              └─ gatilin/commontraces-sft-parquet（清洗后 SFT Parquet）
       ├─ scripts/mirror_raw_hf.py --delta --prune（按 sync_delta.json 精准上传当日新增/变更 traces，并清理下架文件）
       │    └─ gatilin/commontraces-raw-mirror（index.jsonl + traces/*.jsonl + 同步状态）
       └─ publish.py（把 RAW_MIRROR.json 状态推回 GitHub）

GitHub Actions 定时哨兵
  ├─ upstream-watch.yml（每日 10:00）：轻量拉取上游 index.jsonl，与 LAST_SYNC.json 比对
  └─ sync-health.yml（每日 10:15）：核对本地同步新鲜度、HF 原始镜像索引一致性与镜像状态
```

GitHub 仓库不适合存放 14 GB / 近 2 万个原始 trace 文件（软上限 1 GB、单文件 100 MB），因此采用三层分工：**GitHub** 保存工作流代码、状态与 Pages，**HF 原始镜像**保存每日拉取的原始 traces，**HF SFT 数据集**保存清洗后 Parquet。`sync.py` 每次同步都会写出 `sync_delta.json`（新增/下架清单），镜像器据此只传当天真正新增的文件，避免全量比对；原始拉取与重建仍留在本地执行，云端负责校验、发布与健康哨兵。首次全量历史补传受网络上行带宽限制（约 0.9 MB/s），可独立后台断点续传，不阻塞每日增量同步。

### 配置

- GitHub Actions Secret：`HF_TOKEN`（具备 `gatilin/commontraces-sft-parquet` 与 `gatilin/commontraces-raw-mirror` 写权限的 Hugging Face token）。
- 本地发布器使用本机已登录的 `git` 与 `huggingface_hub` 凭证（`HF_XET_HIGH_PERFORMANCE=1` 加速上传）。

### 手动触发

```bash
# 本地只推送代码与产物到 GitHub（由 Actions 完成校验与 HF 发布）
python3 publish.py
python3 publish.py --dry-run            # 预览变更文件

# Actions 失败时本地兜底直传清洗后 Parquet
python3 publish.py --push-hf

# 单独镜像当日拉取的原始 traces（按 sync_delta.json；可先 dry-run 预览）
python3 scripts/mirror_raw_hf.py --delta --prune --dry-run
python3 scripts/mirror_raw_hf.py --delta --prune --batch-size 100 --threads 12

# 断点续传全量历史 traces（后台运行，受上行带宽限制，可随时中断重跑）
python3 scripts/mirror_raw_hf.py --batch-size 100 --threads 12

# 或在 GitHub 网页 Actions → "Publish dataset to Hugging Face" / "Daily sync health" → Run workflow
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

每日定时刷新可直接调用 `pipeline/pipeline.sh`，它会自动完成增量同步、全量重建、Parquet 构建、`publish.py` 推送 GitHub、原始 traces 镜像到 HF，以及把镜像状态推回 GitHub。

## 流程概览

```
index.jsonl + traces/*.jsonl
   │  sync.py（按 bytes 校验增量同步）
   ▼
quality_rules.py（漏斗单一口径：去节选/批量模板/合成/unsure、零工具、超长、L1 残片）
   ├─► 难度分层 L1–L5 + 6 套交互式诊断仪表盘（含学科专题）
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

在工作区根目录执行 `python3 commontraces-sft-pipeline/publish.py`，即可刷新代码、Parquet 产物、漏斗门户与 6 套仪表盘并推送到本仓库（自动排除 14GB traces、JSONL 与大型中间数据）；随后执行 `python3 commontraces-sft-pipeline/scripts/mirror_raw_hf.py` 增量镜像原始数据。仅同步代码不提交时执行 `./commontraces-sft-pipeline/sync_repo.sh`。
