# commontraces-sft-parquet

把 commontraces 的规范化 Agent 轨迹自动清洗、修复并导出为 Hugging Face Parquet 数据集，供 SFT 训练直接读取。

输入：`../commontraces/normalized/sft.jsonl`（由 `export_clean.py` → `normalize.py` 生成，默认采用数据质量漏斗规则）。
输出：`data/train.parquet`、`data/validation.parquet`、`data/manifest.json`、`data/audit.json`。

## 快速开始

```bash
cd commontraces-sft-parquet
python3 -m pip install pyarrow
python3 -m src.cli              # 按 config.json 构建
python3 -m src.verify           # 独立校验 schema、工具调用配对、切分无重叠
python3 -m unittest discover -s tests -v
```

常用覆盖参数：

```bash
python3 -m src.cli --max-seq-len 65536 --val-ratio 0.05 --seed 42
python3 -m src.cli --levels L2,L3 --output-dir data/l2l3
python3 -m src.cli --tokenizer /path/to/local/tokenizer   # 精确 token 计数
```

## Parquet Schema

| 列 | 类型 | 说明 |
|---|---|---|
| `id` | string | 原始 trace ID |
| `messages` | list\<struct\> | OpenAI chat 消息序列，见下 |
| `level` | string | L1–L5 难度层 |
| `harness` / `model` / `outcome` | string | 来源框架、模型、结论（辅助筛选列） |
| `steps` | int64 | 索引中的步数 |
| `est_tokens` | int64 | 清洗后全序列估算 token |
| `n_messages` / `n_tool_calls` | int32 | 消息与工具调用数 |
| `source_url` | string | 原始轨迹链接 |

`messages[]` 结构：

```
{role: string, content: string,
 tool_calls: list<{id, type="function", function:{name, arguments(JSON 字符串)}}>,
 tool_call_id: string | null}
```

## 清洗与修复规则

1. **tool_calls 规范化**：兼容 `{name, arguments}` 与 OpenAI `function` 结构；`arguments` 统一为合法 JSON 字符串。非 JSON 原文（如 `text(await tools.exec_command(...))`）默认包裹为 `{"input": "<原文>"}`，可通过 `clean.raw_arguments_policy` 改为 `keep` 或 `drop`。
2. **稳定 ID 与 1:1 配对**：按 `call_<hash(trace_id)>_<msg_idx>_<call_idx>` 生成稳定 `id`，忽略上游不一致的 `toolCallId`，按 assistant 声明顺序重建与 `role=tool` 消息的配对；未回应的调用默认移除，孤立工具消息默认丢弃。
3. **空消息与超长文本**：删除空 user/assistant 消息；空 tool 结果补 `[empty tool result]` 以维持配对；tool 输出超 `max_tool_content_chars`（默认 20000）截断并标注。
4. **system 归一化**：多条 system 合并到首条；`clean.drop_system` 可整体移除。
5. **长度过滤与分层切分**：按 `filter.max_seq_len`（默认 32768）过滤超长样本；按 `level` 分层 95/5 切分，保证 train/val 无轨迹重叠且难度分布一致。

所有修复与过滤计数都记录在 `data/audit.json`，输入哈希、配置、schema 与产出文件哈希记录在 `data/manifest.json`。

## 训练接入示例（TRL SFTTrainer）

```python
from datasets import load_dataset
from trl import SFTTrainer, SFTConfig

ds = load_dataset("parquet", data_files={
    "train": "data/train.parquet",
    "validation": "data/validation.parquet",
})
# 若模型 chat template 不接受空 tool_calls 字段，可先移除空值
def tidy_messages(messages):
    out = []
    for m in messages:
        x = {"role": m["role"], "content": m["content"]}
        if m["tool_calls"]:
            x["tool_calls"] = m["tool_calls"]
        if m["tool_call_id"]:
            x["tool_call_id"] = m["tool_call_id"]
        out.append(x)
    return out

ds = ds.map(lambda b: {"messages": tidy_messages(b["messages"])})
# 辅助列不参与训练
cols = [c for c in ds["train"].column_names if c != "messages"]
trainer = SFTTrainer(
    model=model,
    args=SFTConfig(output_dir="./ckpt", max_seq_length=32768),
    train_dataset=ds["train"].remove_columns(cols),
    eval_dataset=ds["validation"].remove_columns(cols),
)
trainer.train()
```

> 需选择支持 tool calling / chat template 中 `tool_calls` 与 `tool` 角色的模型（如 Qwen2.5/3-Coder、Llama-3.x-Instruct 等）。若目标是普通对话模型，需先把工具轨迹文本化再训练。

## 当前一次构建结果（默认配置）

- 输入 1,838 条 → 保留 1,256 条（train 1,193 / val 63），过滤 582 条超 32,768 token。
- 估算 token 总量 14.07M，p50 = 16,731、p90 = 71,437。
- 分布：L2 619 / L3 508 / L4 122 / L5 7；worked 978 / partly 259 / failed 19。
- 修复统计见 `data/audit.json`，独立校验 0 错误、0 重叠。
