# 数据质量分析漏斗

面向 SFT 训练的 commontraces 轨迹清洗漏斗。本文说明规则设计、逐级损耗、可视化入口与口径一致性。

- 在线门户：[GitHub Pages · 数据质量分析漏斗](https://islinxu.github.io/commontraces-sft-pipeline/)
- 结构化数据：[`docs/data/funnel.json`](docs/data/funnel.json)、[`docs/data/quality_rules.json`](docs/data/quality_rules.json)
- 规则源码：[`pipeline/quality_rules.py`](pipeline/quality_rules.py)

## 1. 设计原则

1. **单一事实来源**：`pipeline/quality_rules.py` 定义 `FUNNEL_RULES`、`funnel_stages()`、`stage_of()` 与 token 估算；`export_clean.py`（干净子集）、`deep_viz.py`（交互漏斗）、`relation_data.py`（桑基流转）、`health_data.py`（健康度）、`scripts/render_pages.py`（Pages 门户）全部复用同一套口径，杜绝"导出与看板数字不一致"。
2. **顺序即语义**：规则按固定顺序串联，每一级只统计"在本级被剔除"的样本；因此前一级的剔除会影响后续级的可剔除池，总损耗不可简单按单规则命中数相加。
3. **默认保守、可配置**：默认开启 7 条规则，`failed` 默认关闭——失败轨迹包含真实工具报错与恢复路径，对诊断和错误恢复训练有价值；`deep_dashboard.html` 支持在前端即时开关规则、调整 `max_tok` 观察漏斗变化。
4. **token 口径统一**：`estimate_tokens = int(chars / 4 + 0.5)`，与分层、切片、Parquet 的 `est_tokens` 一致；构建 Parquet 时可通过 `--tokenizer` 切换为精确计数。

## 2. 规则明细

| # | key | 名称 | 类别 | 默认 | 判定依据 |
|---:|---|---|---|---|---|
| 1 | `excerpt` | 去节选片段 | 噪声 | 开 | 命中节选/截断标记，非完整会话 |
| 2 | `batch` | 去批量模板 | 噪声 | 开 | 批量重复模板（如 `Complete the assignment`、gek 批量任务） |
| 3 | `synthetic` | 去合成/未知模型 | 噪声 | 开 | `<synthetic>` 标记或未知模型标签 |
| 4 | `unsure` | 去无明确结论 | 标注 | 开 | 索引 `outcome == "unsure"` |
| 5 | `failed` | 去失败样本 | 标注 | **关** | 索引 `outcome == "failed"`；保留用于诊断 |
| 6 | `zero_tc` | 去零工具调用 | 结构 | 开 | 全序列无 `message.toolCalls`，不是 Agent 轨迹 |
| 7 | `too_long` | 限长 | 结构 | 开 | 估算 token > 64,000（导出 Parquet 时进一步按 32,768 过滤） |
| 8 | `short` | 去 L1 超短残片 | 结构 | 开 | `steps <= 10`，信息量过低 |
| 9 | `parse_ok` | 正文可解析 | 结构 | 开 | 导出阶段校验 JSONL 正文可解析（通常 0 剔除） |

<!-- AUTO_STATS_BEGIN -->
## 3. 逐级损耗（2027-01-01 01:46 UTC 自动更新）

原始 22,372 条 / 1,582,207,721 估算 token → 通过 **2,218 条 / 44,470,583 token（9.91%）**。

| 阶段 | 本级剔除 | 累计保留 | 总保留率 | 本级剔除率 | 累计 token |
|---|---:|---:|---:|---:|---:|
| 原始集 | — | 22,372 | 100.0% | — | 1,582,207,721 |
| 去节选片段 | −616 | 21,756 | 97.2% | 2.8% | 1,582,027,447 |
| 去批量模板 | −2,430 | 19,326 | 86.4% | 11.2% | 1,429,996,989 |
| 去合成/未知模型 | −1,578 | 17,748 | 79.3% | 8.2% | 1,361,607,308 |
| 去无明确结论 | **−14,199** | 3,549 | 15.9% | 80.0% | 194,792,349 |
| 去零工具调用 | −408 | 3,141 | 14.0% | 11.5% | 185,728,492 |
| 限长 | −697 | 2,444 | 10.9% | 22.2% | 46,491,210 |
| 去 L1 超短残片 | −226 | 2,218 | 9.9% | 9.2% | 44,470,583 |
| 正文可解析 | −0 | 2,218 | 9.9% | 0.0% | 44,470,583 |

每日最新数值以 [`docs/data/funnel.json`](docs/data/funnel.json) 与 Pages 门户为准。

## 4. 关键发现

- **最大损耗环节是 `unsure`（去无明确结论）**：单级剔除 14,199 条，占原始集 63.47%。源数据 `outcome` 标注并不等于"轨迹质量差"——大量含真实报错与恢复过程的轨迹被标成 `unsure`，筛选时必须结合错误信号与恢复能力判断，不能只看 `outcome`。
- **噪声集中污染**：节选片段、批量模板、合成/未知模型三类合计剔除 4,624 条（去节选片段 616 + 去批量模板 2,430 + 去合成/未知模型 1,578），占原始集 20.67%。
- **通过后分布**：L2 838 / L3 723 / L4 533 / L5 124；failed 26 / partly 467 / worked 1,725；Parquet 侧主要框架为 claude-code 490 / opencode 476 / codex 323（来自 `audit.json`，口径为过滤后 1,519 条）。
- **下游消费**：干净子集 2,218 条 → `normalize.py` → `sft-parquet/src/clean.py`（OpenAI `tool_calls` 规范化与 1:1 配对修复）→ 32,768 token 过滤后 1,519 条（train 1,442 / validation 77；超长剔除 699）→ [Hugging Face Parquet](https://huggingface.co/datasets/gatilin/commontraces-sft-parquet)。
<!-- AUTO_STATS_END -->

## 5. 可视化与下钻

| 入口 | 漏斗视角 |
|---|---|
| [Pages 漏斗门户](https://islinxu.github.io/commontraces-sft-pipeline/) | 静态逐级漏斗、规则表、损耗排序，每日自动刷新 |
| [深度仪表盘](https://islinxu.github.io/commontraces-sft-pipeline/dashboards/deep_dashboard.html) 第 7 模块 | **交互式**：勾选 7 条规则、调节 `max_tok`、切换漏斗/瀑布视图、按细桶下钻样本 |
| [关系与工作流](https://islinxu.github.io/commontraces-sft-pipeline/dashboards/relation_dashboard.html) | 桑基流转看框架/难度/结果如何流向"漏斗通过 vs 剔除"，模型画像含通过率 |
| [健康度与失效诊断](https://islinxu.github.io/commontraces-sft-pipeline/dashboards/health_dashboard.html) | 对比报错信号、恢复率、循环率与漏斗通过率的关系 |
| [难度分层概览](https://islinxu.github.io/commontraces-sft-pipeline/dashboards/difficulty_dashboard.html) | L1–L5 难度构成与主题分布 |

命令行下钻某条规则命中的样本：

```python
from quality_rules import stage_of, trace_features, read_trace
hits = stage_of(feats, "unsure", max_tok=64000)   # 返回单规则命中的特征列表
```

或在本地重算漏斗（不写文件）：

```bash
cd pipeline
python3 export_clean.py --dry-run
python3 export_clean.py --dry-run --off unsure     # 临时关闭 unsure 规则对比
python3 export_clean.py --dry-run --max-tok 32768  # 收紧限长
```

## 6. 局限与注意事项

- `chars/4` 为估算值，与具体模型 tokenizer 有偏差；精确控制训练长度时请传 `--tokenizer`。
- 顺序敏感：若调整规则顺序或开关，逐级 `drop` 会变化，需以最新 `funnel.json` 为准。
- 源语料来自公开社区上传，可能包含个人路径或命令输出；漏斗只做结构与噪声层面的清洗，使用前仍需按自身合规要求复核。
