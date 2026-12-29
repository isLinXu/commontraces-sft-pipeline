"""build.py 与 verify.py 端到端测试。"""
import json
import os
import tempfile
import unittest

import pyarrow.parquet as pq

from src.build import build
from src.config import Config
from src.verify import verify_parquet


def sample_record(rid, level="L2", n=1):
    msgs = [{"role": "user", "content": f"task {rid}"}]
    for i in range(n):
        msgs.append({"role": "assistant", "content": "", "toolCalls": [
            {"name": "Bash", "arguments": {"command": f"echo {i}"}}]})
        msgs.append({"role": "tool", "content": str(i), "toolCallId": f"orig-{i}"})
    msgs.append({"role": "assistant", "content": "done"})
    return {"id": rid, "messages": msgs,
            "metadata": {"level": level, "harness": "claude-code", "model": "m",
                         "outcome": "worked", "steps": 12, "url": None}}


class TestBuild(unittest.TestCase):
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "sft.jsonl")
            with open(inp, "w", encoding="utf-8") as f:
                for i in range(20):
                    f.write(json.dumps(sample_record(f"r{i}", "L2" if i % 2 else "L3")) + "\n")
                # 超长样本应被过滤
                long_rec = sample_record("too_long", "L3")
                long_rec["messages"][0]["content"] = "x" * (40000 * 4)
                f.write(json.dumps(long_rec) + "\n")
            cfg = Config.load(overrides={
                "input": {"sft_jsonl": inp},
                "output": {"dir": os.path.join(td, "out")},
                "filter": {"max_seq_len": 32768},
                "split": {"val_ratio": 0.2, "seed": 7},
            })
            manifest, audit = build(cfg)
            self.assertEqual(manifest["counts"]["input"], 21)
            self.assertEqual(manifest["counts"]["kept"], 20)
            self.assertEqual(manifest["counts"]["filtered"].get("over_max_seq_len"), 1)
            self.assertEqual(manifest["counts"]["train"] + manifest["counts"]["validation"], 20)
            n_tr, e_tr = verify_parquet(cfg.out_path("train_file"))
            n_vr, e_vr = verify_parquet(cfg.out_path("validation_file"))
            self.assertEqual(e_tr + e_vr, [])
            self.assertEqual(n_tr + n_vr, 20)
            a = pq.read_table(cfg.out_path("train_file"), columns=["id"])["id"].to_pylist()
            b = pq.read_table(cfg.out_path("validation_file"), columns=["id"])["id"].to_pylist()
            self.assertFalse(set(a) & set(b))
            # 分层抽样保证两个难度层都在 val
            val_lv = pq.read_table(cfg.out_path("validation_file"), columns=["level"])["level"].to_pylist()
            self.assertEqual(set(val_lv), {"L2", "L3"})


if __name__ == "__main__":
    unittest.main()
