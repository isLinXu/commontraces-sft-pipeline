"""命令行入口：python3 -m src.cli [--config config.json] [选项]"""
import json
import sys

from .build import build
from .clean import load_tokenizer
from .config import Config, overrides_from_args, parse_args


def main(argv=None):
    args = parse_args(argv)
    cfg = Config.load(args.config, overrides_from_args(args))
    # 提前校验 tokenizer 可用，避免长时间构建后失败
    load_tokenizer(cfg.filter.get("tokenizer"))
    manifest, audit = build(cfg)
    if args.json:
        print(json.dumps({"manifest": manifest, "audit": audit}, ensure_ascii=False))
    else:
        c = manifest["counts"]
        t = manifest["tokens"]
        print(f"输入 {c['input']} 条 → 保留 {c['kept']} 条（train {c['train']} / val {c['validation']}）")
        print(f"token({t['mode']}) p50={t['p50']} p90={t['p90']} p99={t['p99']} max={t['max']} 上限={t['max_seq_len']}")
        print("过滤原因:", json.dumps(c["filtered"], ensure_ascii=False))
        print("清洗修复:", json.dumps(audit["clean_repairs"], ensure_ascii=False))
        print("输出:", cfg.out_path("train_file"), cfg.out_path("validation_file"))
        print(f"耗时 {manifest['elapsed_sec']}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
