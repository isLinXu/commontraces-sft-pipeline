#!/usr/bin/env python3
"""提取「轨迹健康度与失效诊断」可视化所需数据，输出 health_data.json。

与前三个仪表盘共享 quality_rules.py 的口径（难度层、漏斗、主题、token 估算）。
单次遍历 + 多进程扫描，避免重复读取 9.8 GB 语料。
新增健康度维度：
  - 工具结果中的错误信号识别与 6 类归因
  - 错误发生阶段、错误后继续推进 / 最终成功（恢复）
  - 重复错误 / 同类错误循环（卡死检测）
  - 上下文累积 token 膨胀曲线（按轨迹进度 10 分位）
  - 用户干预节奏与终止形态
  - 分层 / 分结果 / 分框架的错误率与诊断案例
"""
import collections
import datetime
import json
import multiprocessing as mp
import os
import random
import re
import statistics
import time

from quality_rules import (
    EXCERPT_RE, BATCH_RE, BAD_MODELS, TOOL_CAT_RE, TR, estimate_tokens,
    fine_bin, flags_of, funnel_stages, level_of, topic_of, tool_cat,
)

BASE = os.path.dirname(os.path.abspath(__file__))
OC_NAMES = ["worked", "partly", "failed", "unsure"]
LV_NAMES = ["L1 轻量", "L2 常规", "L3 中等", "L4 复杂", "L5 极复杂"]
LV_LIST = ["L1", "L2", "L3", "L4", "L5"]

ERR_CATS = [
    ("退出码与执行失败", r"exit[_\s]code['\"]?\s*[:=]\s*[1-9]\d*|command failed|failed with exit|non-zero exit|process exited with code [1-9]|\bexit status [1-9]\d*"),
    ("异常与堆栈", r"Traceback \(most recent call last\)|\b(?:TypeError|ValueError|NameError|SyntaxError|AttributeError|KeyError|IndexError|RuntimeError|AssertionError|ZeroDivisionError|UnhandledPromiseRejection|Segmentation fault|panic:)\b|(?:^|\n)\s*(?:\[[^\]]+\]\s*)?(?:Error|Exception):"),
    ("文件与权限", r"No such file or directory|\bENOENT\b|Permission denied|\bEACCES\b|Is a directory|FileNotFoundError|does not exist|not found in path"),
    ("超时与网络", r"timed out|\bTimeout\b|\bECONN\w*\b|Connection refused|\bHTTP\s+[45]\d\d\b|rate limit|\b429\b|\b502\b|\b503\b|\b504\b|network error|socket hang up"),
    ("命令与工具", r"command not found|hook error|Invalid argument|unknown option|unrecognized (?:argument|option|flag)|Tool not found|is not a valid|JSONDecodeError|parse error|unexpected token|requires? (?:a |an )?argument"),
    ("测试与构建", r"\btests? failed\b|\bFAILED\b|assertion failed|build failed|compilation error|compile error|lint error|typecheck failed|test suite failed"),
]
ERR_RE = [(name, re.compile(pat, re.I | re.M)) for name, pat in ERR_CATS]
ERR_NAMES = [n for n, _ in ERR_RE]
HINT_RE = re.compile(
    r"error|exception|traceback|failed|timeout|timed out|denied|exit|not found|"
    r"invalid|panic|fatal|enoent|eacces|econn|refused|assertion|unexpected|command not",
    re.I,
)
SCAN_CAP = 4000


def classify_error(text):
    """返回 (类别序号, 命中片段) 或 None。仅在工具结果文本上调用。"""
    head = text[:SCAN_CAP]
    if not HINT_RE.search(head):
        return None
    for i, (_, rx) in enumerate(ERR_RE):
        m = rx.search(head)
        if m:
            a = max(0, m.start() - 40)
            b = min(len(head), m.end() + 90)
            snip = re.sub(r"\s+", " ", head[a:b]).strip()
            return i, snip
    return None


def scan_one(r):
    """单次遍历同时产出 quality_rules 兼容特征与健康度明细。"""
    path = os.path.join(BASE, "traces", os.path.basename(r["file"])[:-3])
    tool_calls = user_turns = messages = chars = nmsg = 0
    parse_ok = True
    cats = collections.Counter()
    msgs = []
    events = []
    cum_chars = []
    acc = 0
    first_user = ""
    last_asst = ""
    tool_after_first_err = 0
    seen_err = False
    try:
        for line in open(path, encoding="utf-8"):
            if not line.strip():
                continue
            try:
                o = json.loads(line)
            except Exception:
                nmsg += 1
                parse_ok = False
                continue
            if o.get("type") != "message":
                continue
            m = o.get("message") or {}
            messages += 1
            nmsg += 1
            role = m.get("role") or "other"
            if role == "user":
                user_turns += 1
            c = m.get("content")
            txt = c if isinstance(c, str) else ""
            chars += len(txt)
            acc += len(txt)
            cum_chars.append(acc)
            tcs = m.get("toolCalls") or []
            for tc in tcs:
                fn = (tc.get("function") or {}).get("name") or tc.get("name") or "?"
                cats[tool_cat(fn)] += 1
            tool_calls += len(tcs)
            if role == "user" and not first_user and txt.strip():
                first_user = txt.strip()[:220]
            if role == "assistant" and txt.strip():
                last_asst = txt.strip()[:220]
            hit = None
            if role == "tool":
                hit = classify_error(txt)
                if m.get("isError") and hit is None:
                    hit = (4, txt.strip()[:120])
            if hit:
                seen_err = True
                events.append([0, hit[0], hit[1]])
            elif seen_err and tcs:
                tool_after_first_err += len(tcs)
            msgs.append((role, len(txt), bool(hit)))
    except Exception:
        parse_ok = False

    steps = r.get("steps") or 0
    title = r.get("title") or ""
    notes = r.get("notes") or ""
    feats = {
        "id": r.get("id"), "t": title[:160], "n": notes[:120],
        "h": r.get("harness") or "unknown", "m": r.get("model") or "unknown",
        "o": r.get("outcome") or "unknown", "s": steps, "b": r.get("bytes") or 0,
        "p": r.get("pictures") or 0, "pub": r.get("published") or 0,
        "lv": level_of(steps), "fb": fine_bin(steps),
        "tp": topic_of(title + " " + notes), "tc": tool_calls, "ut": user_turns,
        "msg": messages, "ch": chars, "cats": dict(cats), "f": flags_of(r),
        "_parse_ok": parse_ok and nmsg > 0, "_est": estimate_tokens(chars),
        "_row": r, "_basename": os.path.basename(r["file"])[:-3],
    }
    nmsg_seq = max(1, len(msgs))
    ev_idx = 0
    for j, (_, _, is_err) in enumerate(msgs):
        if is_err and ev_idx < len(events):
            events[ev_idx][0] = round(j / max(1, nmsg_seq - 1) * 100)
            ev_idx += 1

    curve = []
    for k in range(10):
        j = min(len(cum_chars) - 1, int((len(cum_chars) - 1) * k / 9)) if cum_chars else 0
        curve.append(estimate_tokens(cum_chars[j]) if cum_chars else 0)

    cat_counter = collections.Counter(e[1] for e in events)
    detail = {
        "events": events[:40], "curve": curve,
        "recovered": seen_err and tool_after_first_err > 0,
        "loop": any(v >= 3 for v in cat_counter.values()),
        "tail_err": any(x[2] for x in msgs[int(nmsg_seq * 0.8):]) if msgs else False,
        "last_len": msgs[-1][1] if msgs else 0,
        "first": first_user, "last": last_asst,
    }
    return feats, detail


def scan_chunk(rs):
    return [scan_one(r) for r in rs]


def main():
    t0 = time.time()
    rows = [json.loads(l) for l in open(os.path.join(BASE, "index.jsonl"), encoding="utf-8")]
    print("index", len(rows), flush=True)
    feats, details = [], {}
    workers = min(6, max(2, os.cpu_count() or 4))
    chunks = [rows[i:i + 40] for i in range(0, len(rows), 40)]
    with mp.Pool(workers) as pool:
        done = 0
        for chunk in pool.imap_unordered(scan_chunk, chunks):
            for f, d in chunk:
                if not f["_parse_ok"]:
                    continue
                feats.append(f)
                details[f["id"]] = d
            done += len(chunk)
            if done % 2400 < 40:
                print(f"  {done}/{len(rows)}  {time.time()-t0:.1f}s", flush=True)
    stages, passed = funnel_stages(feats)
    pass_ids = {f["id"] for f in passed}

    # ---------- 维度索引 ----------
    hc = collections.Counter(f["h"] for f in feats)
    top_h = [h for h, _ in hc.most_common(12)]
    h_group = lambda h: h if h in top_h else "其他框架"
    h_names = top_h + ["其他框架"]
    h_idx = {h: i for i, h in enumerate(h_names)}
    mc = collections.Counter(f["m"] for f in feats)
    m_top = [m for m, _ in mc.most_common(20)]
    m_idx = {m: i for i, m in enumerate(m_top + ["其他模型"])}
    days = sorted({datetime.datetime.fromtimestamp(f["pub"]).strftime("%Y-%m-%d") for f in feats})
    day_idx = {d: i for i, d in enumerate(days)}
    day_of = lambda ts: datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
    flag_bit = {"excerpt": 1, "batch": 2, "synthetic": 4, "unsure": 8}
    oc_idx = {o: i for i, o in enumerate(OC_NAMES)}
    lv_idx = {l: i for i, l in enumerate(LV_LIST)}

    # ---------- 逐条 flow ----------
    # [h, lv, oc, pass, day, mask, m, steps, est, err_n, err_mask, recovered, loop, ut, first_len, tail_err, err_phase]
    flow = []
    for f in feats:
        d = details[f["id"]]
        mask = 0
        for k, b in flag_bit.items():
            if k in f["f"]:
                mask |= b
        emask = 0
        for e in d["events"]:
            emask |= 1 << e[1]
        phase = min(9, int(d["events"][0][0] / 10)) if d["events"] else -1
        f["_flow_i"] = len(flow)
        flow.append([
            h_idx[h_group(f["h"])], lv_idx[f["lv"]], oc_idx.get(f["o"], 3),
            1 if f["id"] in pass_ids else 0, day_idx[day_of(f["pub"])], mask,
            m_idx.get(f["m"], 20), f["s"], f["_est"], len(d["events"]), emask,
            1 if d["recovered"] else 0, 1 if d["loop"] else 0, f["ut"],
            len(d["first"]), 1 if d["tail_err"] else 0, phase,
        ])

    # ---------- 错误类型分布 ----------
    def err_dist(sub):
        c = collections.Counter()
        for f in sub:
            for e in details[f["id"]]["events"]:
                c[e[1]] += 1
        return [c[i] for i in range(len(ERR_CATS))]

    err_types = {"ALL": err_dist(feats)}
    for lv in LV_LIST:
        err_types[lv] = err_dist([f for f in feats if f["lv"] == lv])
    for o in OC_NAMES:
        err_types[o] = err_dist([f for f in feats if f["o"] == o])

    # ---------- 错误发生阶段 ----------
    def err_phase(sub):
        c = [0] * 10
        for f in sub:
            for e in details[f["id"]]["events"]:
                c[min(9, max(0, e[0] // 10))] += 1
        return c

    err_phase_d = {"ALL": err_phase(feats)}
    for o in OC_NAMES:
        err_phase_d[o] = err_phase([f for f in feats if f["o"] == o])

    # ---------- 上下文膨胀曲线 ----------
    growth = {}
    for key, sub in [("ALL", feats)] + [(o, [f for f in feats if f["o"] == o]) for o in OC_NAMES]:
        curves = [details[f["id"]]["curve"] for f in sub]
        growth[key] = {
            "med": [round(statistics.median(c[k] for c in curves)) for k in range(10)] if curves else [0] * 10,
            "avg": [round(statistics.mean(c[k] for c in curves)) for k in range(10)] if curves else [0] * 10,
            "n": len(sub),
        }

    # ---------- 效率分箱 ----------
    STEP_BINS = [(2, 10, "2-10"), (11, 30, "11-30"), (31, 60, "31-60"),
                 (61, 100, "61-100"), (101, 200, "101-200"), (201, 400, "201-400"),
                 (401, 800, "401-800"), (801, 10 ** 9, "801+")]
    eff = {"bins": [b[2] for b in STEP_BINS], "n": [], "tok_per_step": [],
           "err_per_trace": [], "oc": {o: [] for o in OC_NAMES}, "pass": []}
    for lo, hi, _ in STEP_BINS:
        sub = [f for f in feats if lo <= f["s"] <= hi]
        eff["n"].append(len(sub))
        eff["tok_per_step"].append(round(statistics.median(
            [f["_est"] / max(1, f["s"]) for f in sub])) if sub else 0)
        eff["err_per_trace"].append(round(statistics.mean(
            [len(details[f["id"]]["events"]) for f in sub]), 2) if sub else 0)
        eff["pass"].append(round(100 * sum(1 for f in sub if f["id"] in pass_ids) / len(sub), 1) if sub else 0)
        for o in OC_NAMES:
            eff["oc"][o].append(round(100 * sum(1 for f in sub if f["o"] == o) / len(sub), 1) if sub else 0)

    # ---------- 用户干预节奏 ----------
    UT_BINS = [(1, 1, "1 轮"), (2, 2, "2 轮"), (3, 4, "3-4 轮"), (5, 9, "5-9 轮"), (10, 10 ** 9, "10+ 轮")]
    inter = {"bins": [b[2] for b in UT_BINS], "n": [], "worked": [], "partly": [],
             "failed": [], "unsure": [], "med_steps": [], "med_first_len": []}
    for lo, hi, _ in UT_BINS:
        sub = [f for f in feats if lo <= f["ut"] <= hi]
        inter["n"].append(len(sub))
        for o in OC_NAMES:
            inter[o].append(round(100 * sum(1 for f in sub if f["o"] == o) / len(sub), 1) if sub else 0)
        inter["med_steps"].append(statistics.median([f["s"] for f in sub]) if sub else 0)
        inter["med_first_len"].append(statistics.median([len(details[f["id"]]["first"]) for f in sub]) if sub else 0)

    # ---------- 终止形态 ----------
    term = {}
    for key, sub in [("ALL", feats)] + [(o, [f for f in feats if f["o"] == o]) for o in OC_NAMES]:
        if not sub:
            term[key] = {}
            continue
        term[key] = {
            "n": len(sub),
            "tail_err": round(100 * sum(1 for f in sub if details[f["id"]]["tail_err"]) / len(sub), 1),
            "err": round(100 * sum(1 for f in sub if details[f["id"]]["events"]) / len(sub), 1),
            "recover": round(100 * sum(1 for f in sub if details[f["id"]]["recovered"]) / len(sub), 1),
            "loop": round(100 * sum(1 for f in sub if details[f["id"]]["loop"]) / len(sub), 1),
            "med_last_len": statistics.median([details[f["id"]]["last_len"] for f in sub]),
            "med_first_len": statistics.median([len(details[f["id"]]["first"]) for f in sub]),
        }

    # ---------- 框架健康度 ----------
    harness = []
    for h in h_names:
        sub = [f for f in feats if h_group(f["h"]) == h]
        if not sub:
            continue
        errs = [f for f in sub if details[f["id"]]["events"]]
        harness.append({
            "h": h, "n": len(sub),
            "err": round(100 * len(errs) / len(sub), 1),
            "err_d": round(statistics.mean([len(details[f["id"]]["events"]) for f in sub]), 2),
            "recover": round(100 * sum(1 for f in errs if details[f["id"]]["recovered"]) / max(1, len(errs)), 1),
            "loop": round(100 * sum(1 for f in sub if details[f["id"]]["loop"]) / len(sub), 1),
            "pass": round(100 * sum(1 for f in sub if f["id"] in pass_ids) / len(sub), 1),
        })
    harness.sort(key=lambda x: -x["n"])

    # ---------- 诊断案例 ----------
    random.seed(20261229)
    pool_fail = [f for f in feats if f["o"] == "failed" and details[f["id"]]["events"]]
    pool_rec = [f for f in feats if f["o"] == "worked" and len(details[f["id"]]["events"]) >= 3]
    pool_loop = [f for f in feats if details[f["id"]]["loop"]]
    cases = []
    for tag, pool, cap in [("failed", pool_fail, 16), ("recovered", pool_rec, 14), ("loop", pool_loop, 10)]:
        random.shuffle(pool)
        for f in pool[:cap]:
            d = details[f["id"]]
            cases.append({
                "tag": tag, "_i": f["_flow_i"], "id": f["id"], "basename": f["_basename"],
                "t": f["t"], "n": f["n"], "h": f["h"], "m": f["m"],
                "o": f["o"], "lv": f["lv"], "s": f["s"], "est": f["_est"],
                "pass": f["id"] in pass_ids, "pubDay": day_of(f["pub"]),
                "events": d["events"], "recovered": d["recovered"],
                "loop": d["loop"], "tail_err": d["tail_err"],
                "first": d["first"], "last": d["last"], "url": f["_row"].get("url"),
            })

    out = {
        "generated": int(time.time()), "total": len(feats),
        "err_names": ERR_NAMES, "levels": LV_NAMES, "outcomes": OC_NAMES,
        "h_names": h_names, "m_names": m_top + ["其他模型"], "days": days,
        "funnel": stages, "flow": flow, "err_mask_all": (1 << len(ERR_CATS)) - 1,
        "err_types": err_types, "err_phase": err_phase_d,
        "growth": growth, "eff": eff, "inter": inter, "term": term,
        "harness": harness, "cases": cases,
    }
    p = os.path.join(BASE, "health_data.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    err_traces = sum(1 for f in feats if details[f["id"]]["events"])
    loop_traces = sum(1 for f in feats if details[f["id"]]["loop"])
    print("wrote", p, round(os.path.getsize(p) / 1e6, 2), "MB in", round(time.time() - t0, 1), "s")
    print("err_traces", err_traces, "err_events", sum(len(details[f["id"]]["events"]) for f in feats),
          "loop", loop_traces, "cases", len(cases), flush=True)


if __name__ == "__main__":
    main()
