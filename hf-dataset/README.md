---
license: cc0-1.0
task_categories:
- text-generation
language:
- en
- zh
size_categories:
- 1K<n<10K
tags:
- agent-trajectories
- tool-calling
- sft
- coding-agents
- openai-messages
configs:
- config_name: default
  data_files:
  - split: train
    path: data/train.parquet
  - split: validation
    path: data/validation.parquet
---

# commontraces SFT Parquet

清洗后的 Agent 工具调用轨迹，面向 SFT 训练，采用 OpenAI `messages` 结构化格式。

源数据来自 [commontraces.org](https://commontraces.org/download-data)，许可 **CC0-1.0**。构建流水线见 [github.com/isLinXu/commontraces-sft-pipeline](https://github.com/isLinXu/commontraces-sft-pipeline)。本数据卡由 GitHub Actions 每日自动发布时依据 `data/manifest.json` 更新。

## 数据规模

| Split | 条数 | 估算 token (chars/4) | 文件 |
|---|---:|---:|---|
| train | {{TRAIN_ROWS}} | {{TRAIN_TOKENS}} | `data/train.parquet` |
| validation | {{VAL_ROWS}} | {{VAL_TOKENS}} | `data/validation.parquet` |
| 合计 | {{TOTAL_ROWS}} | {{TOTAL_TOKENS}} | — |

分布：{{LEVEL_DIST}}；{{OUTCOME_DIST}}。
长度：p50 {{P50}}、p90 {{P90}}、上限 {{MAX_SEQ_LEN}} token（过滤 {{OVER_LEN}} 条超长样本）。
按难度层分层 95/5 切分，train/validation 无轨迹重叠。最近一次构建：{{BUILT_AT}}。

## Schema

| 列 | 类型 | 说明 |
|---|---|---|
| `id` | string | 原始 trace ID |
| `messages` | list\<struct\> | OpenAI chat 消息序列 |
| `level` | string | L1–L5 难度层 |
| `harness` / `model` / `outcome` | string | 来源框架 / 模型 / 结论 |
| `steps` | int64 | 索引步数 |
| `est_tokens` | int64 | 全序列估算 token |
| `n_messages` / `n_tool_calls` | int32 | 消息与工具调用数 |
| `source_url` | string | 原始轨迹链接 |

`messages[]` 结构：

```
{role: string, content: string,
 tool_calls: list<{id, type="function", function:{name, arguments(JSON 字符串)}}>,
 tool_call_id: string | null}
```

## 清洗流程

1. **上游质量漏斗**（`quality_rules.py`）：去节选片段、批量模板、合成/未知模型、`unsure`、零工具调用、超 64k token、L1 超短残片；保留 `failed` 供诊断。
2. **规范化**（`normalize.py`）：解析 `toolCalls.arguments`，剥离 base64 附件，tool 输出截断到 20,000 字符。
3. **训练友好清洗**（`sft-parquet/src/clean.py`）：
   - `tool_calls` 统一为 OpenAI function 格式，`arguments` 归一化为合法 JSON 字符串；非 JSON 原文包裹为 `{"input": "<原文>"}`。
   - 按 assistant 声明顺序重建稳定 ID `call_<hash>_<msg>_<call>`，与 `role=tool` 消息 1:1 配对；移除未回应调用与孤立工具消息；空 tool 输出补 `[empty tool result]`。
   - 多条 system 合并到首条，删除空 user/assistant 消息。
4. **长度过滤与切分**：按 `max_seq_len` 过滤，按难度层分层 95/5 切分。

完整修复与过滤计数见 `data/audit.json`，输入哈希、配置、schema 与文件哈希见 `data/manifest.json`，最近一次上游同步摘要见 `data/LAST_SYNC.json`。

## 加载示例

```python
from datasets import load_dataset

ds = load_dataset("gatilin/commontraces-sft-parquet")
print(ds["train"][0]["messages"][:3])
```

搭配 TRL `SFTTrainer` 时移除辅助列，仅保留 `messages`：

```python
from trl import SFTTrainer, SFTConfig

cols = [c for c in ds["train"].column_names if c != "messages"]
trainer = SFTTrainer(
    model=model,
    args=SFTConfig(output_dir="./ckpt", max_seq_length=32768),
    train_dataset=ds["train"].remove_columns(cols),
    eval_dataset=ds["validation"].remove_columns(cols),
)
trainer.train()
```

需使用支持聊天模板中 `tool_calls` 与 `tool` 角色的模型；若目标是普通对话模型，需先对工具轨迹做文本化处理。

## 局限

- token 数为 `chars/4` 估算值，与具体 tokenizer 存在偏差（构建时可通过 `--tokenizer` 使用精确计数）。
- 源语料中 `outcome` 标注不完整：大量含真实工具报错的轨迹标为 `unsure`，因此不能仅依赖 `outcome` 判断成败。
- 数据来自公开社区上传，可能包含未净化的个人路径或命令输出；使用前请按自身合规要求复核。

## 许可

源数据遵循 CC0-1.0，本数据集沿用相同许可。
