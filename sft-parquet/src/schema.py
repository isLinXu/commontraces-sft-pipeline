"""Hugging Face Parquet 的 Arrow schema 定义。"""
import pyarrow as pa

TOOL_CALL_TYPE = pa.struct([
    pa.field("id", pa.string()),
    pa.field("type", pa.string()),
    pa.field("function", pa.struct([
        pa.field("name", pa.string()),
        pa.field("arguments", pa.string()),
    ])),
])

MESSAGE_TYPE = pa.struct([
    pa.field("role", pa.string()),
    pa.field("content", pa.string()),
    pa.field("tool_calls", pa.list_(TOOL_CALL_TYPE)),
    pa.field("tool_call_id", pa.string()),
])

SCHEMA = pa.schema([
    pa.field("id", pa.string()),
    pa.field("messages", pa.list_(MESSAGE_TYPE)),
    pa.field("level", pa.string()),
    pa.field("harness", pa.string()),
    pa.field("model", pa.string()),
    pa.field("outcome", pa.string()),
    pa.field("steps", pa.int64()),
    pa.field("est_tokens", pa.int64()),
    pa.field("n_messages", pa.int32()),
    pa.field("n_tool_calls", pa.int32()),
    pa.field("source_url", pa.string()),
])


def to_row(rec_id: str, messages, meta: dict, est_tokens: int) -> dict:
    return {
        "id": rec_id,
        "messages": messages,
        "level": meta.get("level"),
        "harness": meta.get("harness"),
        "model": meta.get("model"),
        "outcome": meta.get("outcome"),
        "steps": int(meta.get("steps") or 0),
        "est_tokens": int(est_tokens),
        "n_messages": len(messages),
        "n_tool_calls": sum(len(m.get("tool_calls") or []) for m in messages),
        "source_url": meta.get("url"),
    }
