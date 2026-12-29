"""配置加载与校验。相对路径统一基于项目根目录解析。"""
import argparse
import copy
import json
import os
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def resolve_path(p: Optional[str], base: str = PROJECT_ROOT) -> Optional[str]:
    if not p:
        return p
    return p if os.path.isabs(p) else os.path.normpath(os.path.join(base, p))


@dataclass
class Config:
    raw: Dict[str, Any]
    root: str = PROJECT_ROOT

    @classmethod
    def load(cls, path: Optional[str] = None, overrides: Optional[Dict[str, Any]] = None,
             require_input: bool = True) -> "Config":
        cfg_path = resolve_path(path or "config.json") or os.path.join(PROJECT_ROOT, "config.json")
        with open(cfg_path, encoding="utf-8") as f:
            raw = json.load(f)
        if overrides:
            raw = deep_merge(raw, overrides)
        cfg = cls(raw=raw, root=os.path.dirname(os.path.abspath(cfg_path)))
        cfg.validate(require_input=require_input)
        return cfg

    def validate(self, require_input: bool = True):
        s = self.raw.get("split", {})
        r = float(s.get("val_ratio", 0.05))
        if not (0 <= r < 1):
            raise ValueError("split.val_ratio must be in [0, 1)")
        f = self.raw.get("filter", {})
        if int(f.get("max_seq_len", 0)) <= 0:
            raise ValueError("filter.max_seq_len must be positive")
        pol = self.raw.get("clean", {}).get("raw_arguments_policy", "wrap")
        if pol not in ("wrap", "keep", "drop"):
            raise ValueError("clean.raw_arguments_policy must be wrap | keep | drop")
        if require_input and (not self.input_path or not os.path.isfile(self.input_path)):
            raise FileNotFoundError(f"input file not found: {self.input_path}")

    @property
    def input_path(self) -> str:
        return resolve_path(self.raw["input"]["sft_jsonl"], self.root)

    @property
    def output_dir(self) -> str:
        return resolve_path(self.raw["output"]["dir"], self.root)

    @property
    def clean(self) -> Dict[str, Any]:
        return self.raw.get("clean", {})

    @property
    def filter(self) -> Dict[str, Any]:
        return self.raw.get("filter", {})

    @property
    def split(self) -> Dict[str, Any]:
        return self.raw.get("split", {})

    def out_path(self, key: str) -> str:
        return os.path.join(self.output_dir, self.raw["output"][key])


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Build Hugging Face Parquet SFT datasets from commontraces")
    p.add_argument("--config", default=None, help="Path to config.json (default: project config.json)")
    p.add_argument("--input", default=None, help="Override input sft.jsonl path")
    p.add_argument("--output-dir", default=None, help="Override output directory")
    p.add_argument("--max-seq-len", type=int, default=None, help="Override max token length")
    p.add_argument("--val-ratio", type=float, default=None, help="Override validation ratio")
    p.add_argument("--seed", type=int, default=None, help="Override split seed")
    p.add_argument("--levels", default=None, help="Comma-separated levels, e.g. L2,L3")
    p.add_argument("--tokenizer", default=None, help="Local HF tokenizer path for exact token counting")
    p.add_argument("--json", action="store_true", help="Print machine-readable summary to stdout")
    return p.parse_args(argv)


def overrides_from_args(args: argparse.Namespace) -> Dict[str, Any]:
    o: Dict[str, Any] = {}
    if args.input:
        o.setdefault("input", {})["sft_jsonl"] = args.input
    if args.output_dir:
        o.setdefault("output", {})["dir"] = args.output_dir
    if args.max_seq_len is not None:
        o.setdefault("filter", {})["max_seq_len"] = args.max_seq_len
    if args.tokenizer is not None:
        o.setdefault("filter", {})["tokenizer"] = args.tokenizer
    if args.levels is not None:
        o.setdefault("filter", {})["levels"] = [x.strip() for x in args.levels.split(",") if x.strip()]
    if args.val_ratio is not None:
        o.setdefault("split", {})["val_ratio"] = args.val_ratio
    if args.seed is not None:
        o.setdefault("split", {})["seed"] = args.seed
    return o
