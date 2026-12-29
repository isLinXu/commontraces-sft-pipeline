"""消息序列清洗与 OpenAI 工具调用修复。

输入为 normalized/sft.jsonl 的一条记录；输出统一 schema 的消息列表与审计计数。
核心保证：每条 role=tool 消息都有唯一且已声明的 tool_call_id，
每个 assistant.tool_calls 条目都是 OpenAI function 格式且 arguments 为合法 JSON 字符串。
"""
import collections
import hashlib
import json
from typing import Any, Dict, List, Optional, Tuple

VALID_ROLES = ("system", "user", "assistant", "tool")


def _json_compact(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def _short_hash(s: str) -> str:
    return hashlib.sha1((s or "").encode("utf-8")).hexdigest()[:8]


def normalize_arguments(args: Any, policy: str, audit: collections.Counter) -> Optional[str]:
    """把 tool call 参数统一为 JSON 字符串；policy 决定非 JSON 原文的去留。"""
    if args is None:
        audit["arguments_empty"] += 1
        return "{}"
    if isinstance(args, str):
        s = args.strip()
        if not s:
            audit["arguments_empty"] += 1
            return "{}"
        try:
            obj = json.loads(s)
            audit["normalized_arguments"] += 1
            return _json_compact(obj)
        except Exception:
            if policy == "wrap":
                audit["wrapped_raw_arguments"] += 1
                return _json_compact({"input": s})
            if policy == "keep":
                audit["kept_raw_arguments"] += 1
                return s
            audit["dropped_raw_arguments"] += 1
            return None
    try:
        audit["normalized_arguments"] += 1
        return _json_compact(args)
    except Exception:
        audit["dropped_raw_arguments"] += 1
        return None


def _extract_call(c: Dict[str, Any], policy: str, audit: collections.Counter) -> Optional[Tuple[str, str]]:
    """兼容 {name, arguments} 与 OpenAI {function:{name, arguments}} 两种形态。"""
    if not isinstance(c, dict):
        audit["dropped_unnamed_call"] += 1
        return None
    fn = c.get("function") if isinstance(c.get("function"), dict) else {}
    name = fn.get("name") or c.get("name") or ""
    if not name or not isinstance(name, str):
        audit["dropped_unnamed_call"] += 1
        return None
    args = fn.get("arguments") if "arguments" in fn else c.get("arguments")
    norm = normalize_arguments(args, policy, audit)
    if norm is None:
        return None
    return name, norm


def clean_record(rec: Dict[str, Any], cfg: Dict[str, Any]) -> Dict[str, Any]:
    """返回 {ok, reason, messages, audit}。"""
    audit: collections.Counter = collections.Counter()
    rid = str(rec.get("id") or "")
    prefix = "call_" + _short_hash(rid)
    policy = cfg.get("raw_arguments_policy", "wrap")
    max_tool_chars = int(cfg.get("max_tool_content_chars") or 20000)
    drop_system = bool(cfg.get("drop_system", False))
    merge_system = bool(cfg.get("merge_consecutive_system", True))
    drop_unanswered = bool(cfg.get("drop_unanswered_tool_calls", True))
    drop_orphan = bool(cfg.get("drop_orphan_tool_messages", True))

    raw = rec.get("messages") or []
    if not isinstance(raw, list) or not raw:
        return {"ok": False, "reason": "no_messages", "messages": [], "audit": dict(audit)}

    msgs: List[Dict[str, Any]] = []
    for m in raw:
        if not isinstance(m, dict):
            audit["dropped_bad_role"] += 1
            continue
        role = m.get("role")
        if role not in VALID_ROLES:
            audit["dropped_bad_role"] += 1
            continue
        c = m.get("content")
        if c is None:
            c = ""
        elif not isinstance(c, str):
            try:
                c = _json_compact(c)
                audit["serialized_content"] += 1
            except Exception:
                c = str(c)
                audit["serialized_content"] += 1
        if role == "tool" and len(c) > max_tool_chars:
            c = c[:max_tool_chars] + f"\n...[truncated {len(c) - max_tool_chars} chars]"
            audit["truncated_tool_content"] += 1
        rec_m: Dict[str, Any] = {"role": role, "content": c,
                                 "tool_calls": [], "tool_call_id": None}
        if role == "assistant":
            for c_raw in (m.get("toolCalls") or m.get("tool_calls") or []):
                pair = _extract_call(c_raw, policy, audit)
                if pair is None:
                    continue
                rec_m["tool_calls"].append({"name": pair[0], "arguments": pair[1]})
        elif role == "tool":
            rec_m["tool_call_id"] = m.get("tool_call_id") or m.get("toolCallId")
        msgs.append(rec_m)

    # ---- system 消息归一化 ----
    if drop_system:
        before = len(msgs)
        msgs = [m for m in msgs if m["role"] != "system"]
        audit["dropped_system"] += before - len(msgs)
    else:
        sys_msgs = [m for m in msgs if m["role"] == "system"]
        if len(sys_msgs) > 1:
            merged = "\n\n".join(m["content"] for m in sys_msgs if m["content"].strip())
            msgs = [m for m in msgs if m["role"] != "system"]
            msgs.insert(0, {"role": "system", "content": merged,
                            "tool_calls": [], "tool_call_id": None})
            audit["merged_system"] += len(sys_msgs) - 1

    # ---- 分配稳定 tool_call id ----
    expected_ids: List[str] = []
    call_owner: Dict[str, int] = {}
    for mi, m in enumerate(msgs):
        if m["role"] != "assistant":
            continue
        for ci, tc in enumerate(m["tool_calls"]):
            cid = f"{prefix}_{mi}_{ci}"
            tc["id"] = cid
            tc["type"] = "function"
            tc["function"] = {"name": tc.pop("name"), "arguments": tc.pop("arguments")}
            expected_ids.append(cid)
            call_owner[cid] = mi
    expected_set = set(expected_ids)

    # ---- tool_call_id 配对修复 ----
    # 上游 harness 的 toolCallId 与新生成的规范 ID 不同，因此按 assistant 声明顺序
    # 重建 1:1 配对；若输入本身已带规范 ID 则优先精确匹配。
    pending = collections.deque(expected_ids)
    repaired: List[Dict[str, Any]] = []
    for m in msgs:
        role = m["role"]
        if role != "tool":
            repaired.append(m)
            continue
        if not pending:
            audit["dropped_orphan_tool"] += 1
            continue
        tid = m["tool_call_id"]
        if tid in expected_set:
            if tid == pending[0]:
                chosen = pending.popleft()
            elif tid in pending:
                audit["reordered_tool_call_id"] += 1
                chosen = tid
                pending.remove(chosen)
            else:
                audit["repaired_tool_call_id"] += 1
                chosen = pending.popleft()
        else:
            audit["repaired_tool_call_id"] += 1
            chosen = pending.popleft()
        # tool 消息必须紧跟 assistant（或另一条已配对的 tool 消息）
        prev = repaired[-1] if repaired else None
        ok_order = prev is not None and (prev["role"] == "tool" or
                                         (prev["role"] == "assistant" and prev["tool_calls"]))
        if not ok_order and drop_orphan:
            audit["dropped_orphan_tool"] += 1
            pending.appendleft(chosen)
            continue
        if not ok_order:
            audit["out_of_order_tool"] += 1
        m["tool_call_id"] = chosen
        repaired.append(m)

    # ---- 未回应的 tool_calls ----
    if pending:
        remove_ids = set(pending)
        if drop_unanswered:
            for m in repaired:
                if m["role"] != "assistant" or not m["tool_calls"]:
                    continue
                before = len(m["tool_calls"])
                m["tool_calls"] = [t for t in m["tool_calls"] if t["id"] not in remove_ids]
                audit["dropped_unanswered_call"] += before - len(m["tool_calls"])
        else:
            for cid in pending:
                repaired.append({"role": "tool", "content": "[tool result unavailable]",
                                 "tool_calls": [], "tool_call_id": cid})
                audit["synthesized_tool_result"] += 1

    # ---- 空消息清理（tool 消息不可删除，否则破坏 tool_call 配对） ----
    final: List[Dict[str, Any]] = []
    for m in repaired:
        if m["role"] == "tool" and not m["content"].strip():
            m["content"] = "[empty tool result]"
            audit["filled_empty_tool_result"] += 1
        elif m["role"] in ("user", "assistant") and not m["content"].strip() and not m["tool_calls"]:
            audit["dropped_empty_message"] += 1
            continue
        final.append(m)

    # ---- 最终一致性校验 ----
    declared = [t["id"] for m in final if m["role"] == "assistant" for t in m["tool_calls"]]
    used = [m["tool_call_id"] for m in final if m["role"] == "tool"]
    if len(declared) != len(set(declared)) or len(used) != len(set(used)) or set(declared) != set(used):
        return {"ok": False, "reason": "tool_call_pairing_failed", "messages": [],
                "audit": dict(audit)}
    if len(final) < 2:
        return {"ok": False, "reason": "too_few_messages", "messages": [], "audit": dict(audit)}
    return {"ok": True, "reason": "", "messages": final, "audit": dict(audit)}


def estimate_tokens(messages: List[Dict[str, Any]], tokenizer=None) -> int:
    """序列化整条消息序列估算 token；tokenizer=None 时用 chars/4（与漏斗口径一致）。"""
    text = json.dumps(messages, ensure_ascii=False, separators=(",", ":"))
    if tokenizer is None:
        return int(len(text) / 4 + 0.5)
    return len(tokenizer.encode(text, add_special_tokens=False))


def load_tokenizer(path: Optional[str]):
    if not path:
        return None
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(path, trust_remote_code=False)
