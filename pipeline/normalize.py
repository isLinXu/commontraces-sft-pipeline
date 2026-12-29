#!/usr/bin/env python3
"""把 clean_subset 的 trace 规范化成训练友好格式，输出 normalized/。

对每条 trace 输出：
  normalized/traces/<trace_id>.json  {
    "id", "level", "harness", "model", "outcome", "steps", "bytes",
    "session": {name, harness, model},
    "messages": [ {role, content, reasoning?, tool_calls?: [{name,arguments}], tool_call_id?} ... ],
    "stats": {msgs, user_turns, assistant_turns, tool_msgs, tool_calls, chars, num_attachments}
  }
  normalized/sft.jsonl      单行 = {id, messages, metadata}，messages 为 SFT 风格（content 可含 tool 文本）
  normalized/summary.json   全量统计 + 每层/模型/工具分布

规则：
  - toolCalls.arguments：尝试 json.loads，成功则转成 dict 保留，失败保留原始字符串；
  - 推理内容与 attachments 不进 SFT 消息（attachments 只计数，避免 base64 膨胀）；
  - tool 消息保留 content 作为工具输出（截断到 20000 字符，超出标注）。
"""
import collections
import json
import os
import re
import sys

from quality_rules import level_of

BASE = os.path.dirname(os.path.abspath(__file__))
SUB = os.path.join(BASE, "clean_subset")
OUT = os.path.join(BASE, "normalized")
MAX_TOOL_CONTENT = 20000


def load_trace(path):
    session = None
    msgs = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        o = json.loads(line)
        t = o.get("type")
        if t == "session":
            session = o
        elif t == "message":
            msgs.append(o.get("message") or {})
    return session, msgs


def norm_tool_call(c):
    fn = c.get("function") or {}
    name = fn.get("name") or c.get("name") or "?"
    args = fn.get("arguments")
    if args is None:
        args = c.get("arguments")
    parsed = args
    if isinstance(args, str):
        try:
            parsed = json.loads(args)
        except Exception:
            parsed = args
    return {"name": name, "arguments": parsed}


def truncate(s):
    if s is None:
        return ""
    s = str(s)
    if len(s) > MAX_TOOL_CONTENT:
        return s[:MAX_TOOL_CONTENT] + f"\n...[truncated {len(s) - MAX_TOOL_CONTENT} chars]"
    return s


def main():
    os.makedirs(os.path.join(OUT, "traces"), exist_ok=True)
    os.makedirs(OUT, exist_ok=True)

    rows = [json.loads(l) for l in open(os.path.join(SUB, "index.jsonl"), encoding="utf-8")]
    summary = {
        "total": 0,
        "by_level": collections.Counter(),
        "by_harness": collections.Counter(),
        "by_model": collections.Counter(),
        "by_outcome": collections.Counter(),
        "tool_names": collections.Counter(),
        "messages_total": 0,
        "tool_calls_total": 0,
        "tool_msgs_total": 0,
        "attachments_total": 0,
        "chars_total": 0,
        "bad_arg_json": 0,
    }

    sft_path = os.path.join(OUT, "sft.jsonl")
    sft = open(sft_path, "w", encoding="utf-8")

    for r in rows:
        src = os.path.join(SUB, "traces", os.path.basename(r["file"])[:-3])
        session, msgs = load_trace(src)

        out_msgs = []
        n_att = 0
        for m in msgs:
            role = m.get("role")
            if role not in ("system", "user", "assistant", "tool"):
                continue
            content = m.get("content")
            if content is None:
                content = ""
            if not isinstance(content, str):
                content = json.dumps(content, ensure_ascii=False)
            rec = {"role": role}
            if role == "assistant":
                rec["content"] = content
                rc = m.get("reasoningContent")
                if rc:
                    rec["reasoning"] = rc
                tcs = m.get("toolCalls") or []
                if tcs:
                    normed = []
                    for c in tcs:
                        tc = norm_tool_call(c)
                        if isinstance(tc["arguments"], str):
                            summary["bad_arg_json"] += 1
                        summary["tool_names"][tc["name"]] += 1
                        normed.append(tc)
                    rec["tool_calls"] = normed
            elif role == "tool":
                rec["content"] = truncate(content)
                if m.get("toolCallId"):
                    rec["tool_call_id"] = m["toolCallId"]
            else:
                rec["content"] = content
            if m.get("attachments"):
                n_att += len(m["attachments"])
            out_msgs.append(rec)

        # metadata
        meta = {
            "id": r["id"],
            "level": level_of(r.get("steps") or 0),
            "harness": r.get("harness"),
            "model": r.get("model"),
            "outcome": r.get("outcome"),
            "steps": r.get("steps"),
            "bytes": r.get("bytes"),
            "published": r.get("published"),
            "title": r.get("title"),
            "notes": r.get("notes"),
            "url": r.get("url"),
            "license": r.get("license"),
        }
        stats = {
            "messages": len(out_msgs),
            "user_turns": sum(1 for x in out_msgs if x["role"] == "user"),
            "assistant_turns": sum(1 for x in out_msgs if x["role"] == "assistant"),
            "tool_msgs": sum(1 for x in out_msgs if x["role"] == "tool"),
            "tool_calls": sum(len(x.get("tool_calls", [])) for x in out_msgs),
            "chars": sum(len(x.get("content") or "") for x in out_msgs),
            "attachments": n_att,
        }
        rec_full = {
            "metadata": meta,
            "session": {k: session.get(k) for k in ("name", "harness", "model", "id")} if session else {},
            "messages": out_msgs,
            "stats": stats,
        }
        with open(os.path.join(OUT, "traces", r["id"] + ".json"), "w", encoding="utf-8") as f:
            json.dump(rec_full, f, ensure_ascii=False)

        # SFT flat: keep only messages (drop reasoning to keep compact) — content string
        sft_msgs = []
        for x in out_msgs:
            sm = {"role": x["role"], "content": x["content"]}
            if x["role"] == "assistant" and x.get("tool_calls"):
                sm["tool_calls"] = x["tool_calls"]
            if x["role"] == "tool" and x.get("tool_call_id"):
                sm["tool_call_id"] = x["tool_call_id"]
            sft_msgs.append(sm)
        sft.write(json.dumps({"id": r["id"], "messages": sft_msgs, "metadata": meta}, ensure_ascii=False) + "\n")

        summary["total"] += 1
        summary["by_level"][meta["level"]] += 1
        summary["by_harness"][meta["harness"]] += 1
        summary["by_model"][meta["model"]] += 1
        summary["by_outcome"][meta["outcome"]] += 1
        summary["messages_total"] += stats["messages"]
        summary["tool_calls_total"] += stats["tool_calls"]
        summary["tool_msgs_total"] += stats["tool_msgs"]
        summary["attachments_total"] += stats["attachments"]
        summary["chars_total"] += stats["chars"]

    sft.close()

    out = dict(summary)
    out["by_level"] = dict(summary["by_level"])
    out["by_harness"] = dict(summary["by_harness"].most_common(20))
    out["by_model"] = dict(summary["by_model"].most_common(20))
    out["by_outcome"] = dict(summary["by_outcome"])
    out["tool_names_top"] = dict(summary["tool_names"].most_common(25))
    with open(os.path.join(OUT, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=2)[:3000])


if __name__ == "__main__":
    main()
