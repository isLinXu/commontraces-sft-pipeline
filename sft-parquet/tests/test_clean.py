"""clean.py 单元测试（unittest，无额外依赖）。"""
import json
import unittest

from src.clean import clean_record, normalize_arguments

CFG = {"raw_arguments_policy": "wrap", "max_tool_content_chars": 100,
       "drop_system": False, "merge_consecutive_system": True,
       "drop_unanswered_tool_calls": True, "drop_orphan_tool_messages": True}


def make_rec(messages, rid="test1"):
    return {"id": rid, "messages": messages, "metadata": {}}


class TestClean(unittest.TestCase):
    def test_arguments_policies(self):
        import collections
        a = collections.Counter()
        self.assertEqual(json.loads(normalize_arguments({"cmd": "ls"}, "wrap", a)), {"cmd": "ls"})
        self.assertEqual(json.loads(normalize_arguments('{"a": 1}', "wrap", a)), {"a": 1})
        self.assertEqual(json.loads(normalize_arguments("text(await tools.run())", "wrap", a)),
                         {"input": "text(await tools.run())"})
        self.assertEqual(normalize_arguments("raw text", "keep", a), "raw text")
        self.assertIsNone(normalize_arguments("raw text", "drop", a))

    def test_openai_tool_call_and_pairing(self):
        rec = make_rec([
            {"role": "user", "content": "hello"},
            {"role": "assistant", "content": "", "toolCalls": [
                {"name": "Bash", "arguments": {"command": "ls"}},
                {"name": "Read", "arguments": "text(await tools.read())"},
            ]},
            {"role": "tool", "content": "a.txt", "toolCallId": "orig-1"},
            {"role": "tool", "content": "", "toolCallId": "orig-2"},
            {"role": "assistant", "content": "done"},
        ])
        r = clean_record(rec, CFG)
        self.assertTrue(r["ok"], r["reason"])
        msgs = r["messages"]
        calls = msgs[1]["tool_calls"]
        self.assertEqual(len(calls), 2)
        for c in calls:
            self.assertEqual(c["type"], "function")
            self.assertTrue(c["id"].startswith("call_"))
            self.assertIsInstance(c["function"]["arguments"], str)
            json.loads(c["function"]["arguments"])
        self.assertEqual(json.loads(calls[1]["function"]["arguments"])["input"],
                         "text(await tools.read())")
        self.assertEqual([m["tool_call_id"] for m in msgs if m["role"] == "tool"],
                         [c["id"] for c in calls])
        # 空 tool 结果被保留并补占位符
        self.assertEqual(msgs[3]["content"], "[empty tool result]")

    def test_orphan_and_unanswered(self):
        rec = make_rec([
            {"role": "user", "content": "hi"},
            {"role": "tool", "content": "orphan"},
            {"role": "assistant", "content": "", "toolCalls": [{"name": "Bash", "arguments": {}}]},
            {"role": "assistant", "content": "final"},
        ])
        r = clean_record(rec, CFG)
        self.assertTrue(r["ok"], r["reason"])
        self.assertGreater(r["audit"]["dropped_orphan_tool"], 0)
        self.assertGreater(r["audit"]["dropped_unanswered_call"], 0)
        self.assertFalse(any(m["role"] == "tool" for m in r["messages"]))
        self.assertFalse(any(m.get("tool_calls") for m in r["messages"]))

    def test_system_merge_and_truncation(self):
        rec = make_rec([
            {"role": "system", "content": "A"},
            {"role": "user", "content": "hi"},
            {"role": "system", "content": "B"},
            {"role": "assistant", "content": "ok"},
        ])
        r = clean_record(rec, CFG)
        self.assertTrue(r["ok"])
        self.assertEqual(r["messages"][0]["content"], "A\n\nB")
        self.assertEqual(r["audit"]["merged_system"], 1)


if __name__ == "__main__":
    unittest.main()
