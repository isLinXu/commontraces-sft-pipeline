---
license: cc0-1.0
language:
- en
task_categories:
- text-generation
pretty_name: commontraces raw traces mirror
tags:
- agent-trajectories
- tool-use
- sft
- cc0
---

# commontraces 原始轨迹每日镜像

本数据集是 [commontraces.org](https://commontraces.org/download-data) 原始轨迹的**每日增量镜像**，由 `isLinXu/commontraces-sft-pipeline` 的自动流水线同步。原始数据来源为 CC0-1.0，本镜像仅供复现与二次清洗使用。

- **清洗后 SFT Parquet**：[gatilin/commontraces-sft-parquet](https://huggingface.co/datasets/gatilin/commontraces-sft-parquet)
- **流水线代码与 GitHub Pages**：[isLinXu/commontraces-sft-pipeline](https://github.com/isLinXu/commontraces-sft-pipeline) · <https://islinxu.github.io/commontraces-sft-pipeline/>

## 目录结构

| 路径 | 说明 |
|---|---|
| `index.jsonl` | 上游全量索引（每日刷新，含 `id`、`title`、`outcome`、`harness`、`model`、`steps`、`bytes` 等） |
| `traces/<id>.jsonl` | 单条轨迹原始 JSONL（`session` + `message`，`message.toolCalls` 记录工具调用） |
| `LAST_SYNC.json` | 最近一次本地同步与重建状态摘要 |
| `RAW_MIRROR.json` | 本镜像最近一次上传状态（新增/变更/清理数量） |

## 同步机制

1. 本地每日 09:00（北京时间）运行 `commontraces/pipeline.sh`：
   - `sync.py` 按索引 `bytes` 校验并增量拉取上游 traces（绕开 CDN 缓存、分批清理下架文件）；
   - 全量重建难度分层、质量漏斗、细桶、关系工作流、健康度与学科专题仪表盘；
   - 按 `quality_rules.py` 导出干净子集、规范化 SFT、重建训练用 Parquet；
   - `publish.py` 同步代码与产物到 GitHub，触发 Actions 校验并发布清洗后数据集。
2. 随后 `scripts/mirror_raw_hf.py` 按文件大小比对远端清单，仅上传新增/变更的 `traces/*.jsonl` 与 `index.jsonl`，分批 `create_commit` 并启用 `hf_transfer` 加速；可选 `--prune` 清理上游下架文件。

## 注意事项

- 原始轨迹**未经过质量过滤**：包含 `unsure` / `failed` 标注、批量模板、合成模型样本与未修复的工具调用配对，**不建议直接用于 SFT 训练**。
- 请使用 `gatilin/commontraces-sft-parquet` 或按 `QUALITY_FUNNEL.md` 中的规则自行过滤。
- 数据体量约 14 GB、约 1.9 万个文件，按文件增量同步；历史版本保存在 HF commit 历史中。

## 许可

源数据遵循 CC0-1.0，详见 [commontraces.org](https://commontraces.org/download-data)。
