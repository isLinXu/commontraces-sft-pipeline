# commontraces 干净子集数据卡

来源：commontraces.org（CC0-1.0），截至 2026-12-25 的索引快照（全量 4719 条），
经 `export_clean.py` 筛选出 L2+L3 共 892 条，再经 `normalize.py` 规范化为训练友好格式。

## 文件结构

```
commontraces/
  clean_subset/                原始子集（892 条 / 146.9 MB）
    index.jsonl                892 行索引
    L2_index.jsonl / L3_index.jsonl
    traces/                    892 个原始 JSONL
    manifest.json              筛选规则与丢弃计数
  normalized/                  规范化产物
    sft.jsonl                  892 行 = {id, messages, metadata}，训练入口
    traces/<id>.json           每条完整结构（含 stats / session / reasoning）
    summary.json               全量统计
  l3_slices/                   L3 再切分（395 条）
    by_topic/*.jsonl           13 个主题切片
    by_model_top.jsonl         模型 >= 10 条的 279 条
    l3_le_32k.jsonl            306 条（估算 token <= 32k）
    l3_le_64k.jsonl            377 条
    l3_long.jsonl              18 条（> 64k，长程）
    slices.json                切片清单
```

## 规模

| 层 | 条数 | 累计字符 | 估算 token(chars/4) | 中位 token | 消息数 | 工具调用 |
|---|---|---|---|---|---|---|
| L2 常规 (11–30 步) | 497 | 9.0M | 2.26M | 1,961 | 9,445 | 3,589 |
| L3 中等 (31–100 步) | 395 | 33.8M | 8.44M | 15,430 | 23,176 | 11,363 |
| 合计 | 892 | 42.8M | 10.70M | 5,103 | 32,621 | 14,952 |

## 筛选规则（详见 clean_subset/manifest.json）

层级 ∈ {L2, L3}；非节选片段；非程序化批量模板；outcome ∈ {worked, partly}；
模型非合成/未知；正文可解析且至少 1 条 message。
丢弃：unsure/failed 638、批量模板 172、合成模型 42、节选 9。

## 规范化说明

- `messages[].role` ∈ system/user/assistant/tool；tool 结果保留为 `role=tool` 消息，
  toolCalls 的 `arguments` 解析为 dict（无法解析时保留原串，共 757 处）。
- assistant 的 `reasoningContent` 保存为 `reasoning` 字段（sft.jsonl 中为省体积省略）。
- `attachments`（含 bas64 图片）不进入 sft.jsonl，只计数（196 处）。
- tool 消息 content 超 20000 字符截断并标注。
- 9 处 data URI 命中均为源码里的合法字符串，非泄漏，已保留。

## 使用建议

- 基线与快速实验用 `L2_index.jsonl`（单条 < 2k token，干净、worked 占 85.7%）。
- 训练主体用 `l3_le_64k.jsonl`（377 条，覆盖 95% L3）；`l3_long.jsonl` 单独按预算抽样。
- 主题采样看 `l3_slices/by_topic/`，最大类 Git 与协作 75、测试与质量 45、前端与界面 43。
- 所有数据 CC0-1.0，可自由使用；若涉及作者撤回的 trace，重新运行 `export_clean.py`
  + `normalize.py` 可重建剔除。
