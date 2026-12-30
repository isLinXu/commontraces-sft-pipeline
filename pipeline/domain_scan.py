#!/usr/bin/env python3
"""学科科研 / 前沿工程 / 生产环境 三类专题轨迹的高置信全量扫描。

判定文本 = index.title + index.notes + 首条 role=user 消息（前 6000 字符），
仅使用高置信短语正则，避免 Apple Silicon / chocolate chip / 游戏模拟等误匹配。
漏斗/层级/token 口径复用 quality_rules.py；并单独标记 gek pijl-silicon 芯片批量任务。
"""
import collections
import json
import multiprocessing as mp
import os
import re
import time

from quality_rules import (estimate_tokens, fine_bin, flags_of, funnel_stages,
                           level_of, topic_of)

GROUPS = {
    "科研与学科": {
        "数学与统计": r"\b(theorem|proof|lemma|differential equation|\bpdes?\b|\bodes?\b|manifold|topology|linear algebra|eigenvalue|monte carlo|combinatorics|probability theory|numerical analysis|convex optimization|optimization problem)\b|数学证明|定理|微分方程|流形|概率论|组合数学|凸优化|数值分析",
        "物理与天文": r"\b(quantum mechanics|quantum physics|thermodynamics|electromagnetism|relativity|particle physics|astrophysics|cosmology|telescope|spectroscopy|lagrangian|hamiltonian|finite element|fluid dynamics|\bcfd\b|molecular dynamics|density functional)\b|量子力学|热力学|电磁学|相对论|天体物理|宇宙学|有限元|流体力学|分子动力学|密度泛函",
        "化学与材料": r"\b(organic chemistry|chemical reaction|catalyst|polymer|crystal structure|electrolyte|chromatography|material synthesis|battery chemistry|density functional|molecular dynamics)\b|化学反应|催化剂|聚合物|晶体结构|电解液|色谱|材料合成|电化学",
        "生物与医学": r"\b(genome|genomic|dna sequencing|protein folding|protein design|clinical trial|patient cohort|epidemiology|crispr|microbiome|neuroscience|pathology|biomarker)\b|基因组|测序|蛋白质折叠|临床试验|流行病学|生物标志物|病理",
        "地球与气候": r"\b(climate model|weather forecast|seismic|geology|oceanography|atmospheric|hydrology|remote sensing|earth observation|carbon cycle)\b|气候模型|气象预报|地震|地质|海洋学|大气|水文|遥感|碳循环",
        "计算与 ML 研究": r"\b(arxiv|paper|thesis|ablation study|literature review|research proposal|peer review|neural architecture|training dynamics|reinforcement learning|diffusion model|self-supervised|scaling law|foundation model research)\b|论文|文献综述|消融实验|研究提案|同行评审|强化学习|训练动力学|扩散模型",
        "科研工具与流程": r"\b(overleaf|latex|bibtex|scipy|matplotlib|jupyter notebook|matlab|simulink|lab notebook|experimental protocol|research data)\b|latex|overleaf|实验方案|实验记录|科研数据|论文排版",
    },
    "前沿工程": {
        "半导体与芯片 EDA": r"\b(verilog|vhdl|\brtl\b|tapeout|wafer|lithography|netlist|\basic\b|\bfpga\b|place.and.route|timing closure|silicon-(drc|place|integrator)|\beda\b|\bdrc\b|\bpnr\b|\bspice\b)\b|芯片设计|半导体工艺|流片|版图|时序收敛|逻辑综合|硅片|光刻|网表",
        "机器人与自动控制": r"\b(ros2?\b|kinematics|\bslam\b|lidar|\bmpc\b|motion planning|gazebo|robotic arm|autonomous driving|control loop|pid controller|actuator)\b|运动学|路径规划|自动驾驶|机械臂|控制器|伺服",
        "嵌入式与硬件固件": r"\b(firmware|microcontroller|\bmcu\b|stm32|esp32|arduino|\bpcb\b|schematic|kicad|can bus|uart|rtos|i2c|\bspi\b)\b|固件|嵌入式|单片机|电路板|原理图|微控制器",
        "CAD 与机械制造": r"\b(solidworks|freecad|openscad|\bstl\b|\bstep file\b|3d print|cnc machining|parametric cad|mechanical assembly|engineering drawing)\b|机械装配|三维建模|3d 打印|数控加工|工程图|参数化建模",
        "航空航天与能源": r"\b(aerospace|satellite|rocket|orbital|propulsion|aircraft|avionics|power grid|photovoltaic|solar panel|wind turbine|battery management|energy storage|nuclear engineering)\b|航天|卫星|火箭|轨道|推进系统|航空|电网|光伏|风电|储能|核工程",
        "量子与前沿计算": r"\b(quantum computing|qubit|qiskit|\bcirq\b|surface code|quantum circuit|cryogenic)\b|量子计算|量子比特|量子纠错|光量子",
        "生物工程与合成生物": r"\b(synthetic biology|bioreactor|bioinformatics|protein design|metabolic engineering|tissue engineering|lab automation)\b|合成生物|生物反应器|生物信息|蛋白质设计|代谢工程",
    },
    "生产环境工程": {
        "部署与基础设施": r"\b(kubernetes|\bk8s\b|\bhelm\b|terraform|ansible|ci/cd|github actions|gitlab ci|jenkins|canary deployment|blue-green|rollback|production deploy|staging environment|\biac\b)\b|生产环境|灰度发布|回滚|集群部署|容器编排|基础设施即代码",
        "可观测与运维": r"\b(prometheus|grafana|datadog|opentelemetry|on-?call|\bsre\b|postmortem|production incident|\boutage\b|alerting|runbook|logging pipeline)\b|监控告警|值班|事故复盘|线上故障|可观测性|运维手册",
        "数据库与数据运维": r"\b(database migration|schema migration|read replica|failover|sharding|backup and restore|point-in-time recovery|vacuum analyze)\b|数据库迁移|主从切换|分库分表|备份恢复|容灾",
        "性能与容量工程": r"\b(load test|stress test|profiling|latency optimization|throughput|capacity planning|performance bottleneck|flamegraph)\b|性能剖析|压测|性能瓶颈|容量规划|火焰图",
    },
}
RX = {g: {d: re.compile(p, re.I) for d, p in ds.items()} for g, ds in GROUPS.items()}
GEK_RX = re.compile(r"gek swarm pijl-silicon", re.I)


def first_user_and_stats(path):
    first_user, chars, nmsg, tc, parse_ok = "", 0, 0, 0, True
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    parse_ok = False
                    nmsg += 1
                    continue
                if o.get("type") != "message":
                    continue
                m = o.get("message") or {}
                nmsg += 1
                c = m.get("content")
                if isinstance(c, str):
                    chars += len(c)
                    if not first_user and m.get("role") == "user":
                        first_user = c[:6000]
                tc += len(m.get("toolCalls") or [])
    except Exception:
        parse_ok = False
    return first_user, chars, nmsg, tc, parse_ok


def scan_chunk(rows):
    out = []
    for row in rows:
        path = os.path.join("traces", os.path.basename(row["file"])[:-3])
        if not os.path.isfile(path):
            continue
        fu, chars, nmsg, tc, parse_ok = first_user_and_stats(path)
        title, notes = row.get("title") or "", row.get("notes") or ""
        f = {
            "id": row.get("id"), "t": title[:160], "n": notes[:120],
            "h": row.get("harness") or "unknown", "m": row.get("model") or "unknown",
            "o": row.get("outcome") or "unknown", "s": row.get("steps") or 0,
            "b": row.get("bytes") or 0, "p": row.get("pictures") or 0,
            "pub": row.get("published") or 0, "lv": level_of(row.get("steps") or 0),
            "fb": fine_bin(row.get("steps") or 0), "tp": topic_of(title + " " + notes),
            "tc": tc, "ut": 0, "msg": nmsg, "ch": chars, "cats": {},
            "f": flags_of(row), "_parse_ok": parse_ok and nmsg > 0,
            "_est": estimate_tokens(chars),
        }
        text = (title + " " + notes + " " + fu)[:8000]
        hits = [(g, d) for g, ds in RX.items() for d, rx in ds.items() if rx.search(text)]
        gek = bool(GEK_RX.search(title + " " + notes))
        out.append({"f": f, "hits": hits, "gek": gek, "first": fu[:260], "url": row.get("url") or ""})
    return out


CORPUS_N = 1


def summarize(items, pass_ids):
    total = len(items)
    passed = sum(1 for x in items if x["f"]["id"] in pass_ids)
    lv = collections.Counter(x["f"]["lv"] for x in items)
    oc = collections.Counter(x["f"]["o"] for x in items)
    hn = collections.Counter(x["f"]["h"] for x in items)
    return {
        "total": total, "share_of_corpus": round(total / max(1, CORPUS_N) * 100, 2),
        "passed": passed, "pass_rate": round(passed / max(1, total) * 100, 2),
        "excluded": total - passed,
        "share_of_passed": round(passed / max(1, len(pass_ids)) * 100, 2),
        "by_level": dict(lv), "by_outcome": dict(oc), "by_harness": hn.most_common(8),
        "median_steps": sorted(x["f"]["s"] for x in items)[total // 2] if total else 0,
        "total_tokens": sum(x["f"]["_est"] for x in items),
    }


def sample_rows(items, pass_ids, n_pass=5, n_drop=4):
    ok = [x for x in items if x["f"]["id"] in pass_ids]
    no = [x for x in items if x["f"]["id"] not in pass_ids]
    def pack(x):
        f = x["f"]
        return {"id": f["id"], "title": f["t"][:150], "first_user": x["first"][:220],
                "url": x["url"], "outcome": f["o"], "harness": f["h"],
                "steps": f["s"], "est": f["_est"], "level": f["lv"], "flags": f["f"]}
    return {"passed": [pack(x) for x in ok[:n_pass]], "excluded": [pack(x) for x in no[:n_drop]]}


def main():
    global CORPUS_N
    t0 = time.time()
    rows = [json.loads(l) for l in open("index.jsonl", encoding="utf-8") if l.strip()]
    local = [r for r in rows if os.path.isfile(os.path.join("traces", os.path.basename(r["file"])[:-3]))]
    CORPUS_N = len(local)
    chunks = [local[i:i + 60] for i in range(0, len(local), 60)]
    items = []
    with mp.Pool(6) as pool:
        for part in pool.imap_unordered(scan_chunk, chunks):
            items.extend(part)
    feats = [x["f"] for x in items]
    stages, passed = funnel_stages(feats)
    pass_ids = {f["id"] for f in passed}
    print(f"scanned {len(items)} traces in {time.time()-t0:.1f}s; funnel passed {len(pass_ids)}", flush=True)

    G3 = list(GROUPS.keys())
    groups = {}
    domains = {}
    for g, ds in GROUPS.items():
        g_items = [x for x in items if any(gg == g for gg, _ in x["hits"])]
        groups[g] = summarize(g_items, pass_ids)
        groups[g]["domains"] = list(ds.keys())
        for d in ds:
            d_items = [x for x in items if any(gg == g and dd == d for gg, dd in x["hits"])]
            # 排除 gek 批量后的"自然产生"轨迹数
            natural = [x for x in d_items if not x["gek"]]
            domains[f"{g} / {d}"] = dict(summarize(d_items, pass_ids),
                                         natural=len(natural),
                                         natural_passed=sum(1 for x in natural if x["f"]["id"] in pass_ids),
                                         examples=sample_rows(d_items, pass_ids))

    gek_items = [x for x in items if x["gek"]]
    groups["gek 芯片批量（单独标记）"] = summarize(gek_items, pass_ids)
    any_domain = [x for x in items if x["hits"]]
    groups["合计（任一专题命中，可重叠）"] = summarize(any_domain, pass_ids)
    groups["无任何专题命中"] = summarize([x for x in items if not x["hits"]], pass_ids)

    out = {
        "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
        "corpus": CORPUS_N, "index_rows": len(rows),
        "funnel": stages, "funnel_passed": len(pass_ids),
        "groups": groups, "domains": domains,
        "existing_topics_in_passed": collections.Counter(f["tp"] for f in passed).most_common(),
        "method": "高置信短语正则，判定文本 = title + notes + 首条 user 消息（前 6000 字符）；漏斗/难度/token 口径复用 quality_rules.py；gek pijl-silicon 批量任务单独标记",
    }
    with open("domain_scan.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("=== GROUPS ===")
    for g, v in groups.items():
        print(f"{g:28s} total={v['total']:6d} ({v['share_of_corpus']:5.2f}%) passed={v['passed']:5d} "
              f"pass_rate={v['pass_rate']:5.2f}% of_passed={v['share_of_passed']:5.2f}%")
    print("=== DOMAINS (non-gek natural first) ===")
    for k, v in sorted(domains.items(), key=lambda kv: -kv[1]["natural_passed"]):
        print(f"{k:36s} total={v['total']:5d} natural={v['natural']:5d} passed={v['passed']:4d} "
              f"natural_passed={v['natural_passed']:4d} rate={v['pass_rate']:5.2f}%")


if __name__ == "__main__":
    main()
