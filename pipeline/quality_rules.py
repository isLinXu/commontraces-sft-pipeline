#!/usr/bin/env python3
"""commontraces 质量规则与特征口径的单一事实来源。

供 deep_data.py（深度仪表盘数据）、export_clean.py（干净子集导出）、
difficulty.py / normalize.py / slice_l3.py（主题与层级口径）共用。

漏斗默认规则与 deep_viz.py 的 FRULES 一一对应，顺序也一致：
  excerpt  去节选片段        (默认开)
  batch    去批量模板        (默认开)
  synthetic 去合成/未知模型  (默认开)
  unsure   去无明确结论      (默认开)
  failed   去失败样本        (默认关，失败轨迹有诊断价值)
  zero_tc  去零工具调用      (默认开)
  too_long 限长 <= max_tok   (默认开，64000 token)
  short    去 L1 超短残片    (默认开，steps <= 10)
"""
import collections
import json
import os
import re

# ---------------- 难度分箱与层级 ----------------

FINE_BINS = [
    ("2", 2, 2),
    ("3-5", 3, 5),
    ("6-10", 6, 10),
    ("11-15", 11, 15),
    ("16-20", 16, 20),
    ("21-30", 21, 30),
    ("31-50", 31, 50),
    ("51-80", 51, 80),
    ("81-120", 81, 120),
    ("121-200", 121, 200),
    ("201-300", 201, 300),
    ("301-500", 301, 500),
    ("501-800", 501, 800),
    ("801-1500", 801, 1500),
    ("1500+", 1501, 10 ** 9),
]


def fine_bin(steps):
    for label, lo, hi in FINE_BINS:
        if lo <= steps <= hi:
            return label
    return "1500+"


def level_of(steps):
    if steps <= 10:
        return "L1"
    if steps <= 30:
        return "L2"
    if steps <= 100:
        return "L3"
    if steps <= 300:
        return "L4"
    return "L5"


# ---------------- 主题与工具分类 ----------------

TOPICS = [
    ("前端与界面", r"\b(react|vue|next\.?js|frontend|css|html|ui|ux|component|tailwind|vite|svelte|angular)\b|前端|界面|组件|样式|页面|动画"),
    ("后端与 API", r"\b(api|backend|server|endpoint|flask|fastapi|express|django|graphql|grpc|rest)\b|后端|接口|服务端|路由"),
    ("数据库与数据", r"\b(sql|database|postgres|mysql|sqlite|mongo|redis|migration|schema|query|pandas|csv)\b|数据库|迁移|数据"),
    ("Git 与协作", r"\b(git|commit|branch|merge|rebase|pull request|\bpr\b|diff|stash|github|gitlab)\b|提交|分支|合并|冲突|gitignore"),
    ("测试与质量", r"\b(test|pytest|jest|vitest|unittest|typecheck|lint|eslint|coverage|spec)\b|测试|单测|类型检查|lint|覆盖率"),
    ("构建与部署", r"\b(build|deploy|docker|kubernetes|k8s|ci|cd|npm|bun|cargo|make|release|install)\b|部署|构建|发布|安装|依赖|docker"),
    ("调试与排错", r"\b(debug|fix|bug|error|crash|issue|traceback|exception|broken|fails?|failed|investigate|why)\b|修复|报错|异常|排查|为什么|为何|调试|bug"),
    ("重构与优化", r"\b(refactor|optimize|performance|cleanup|simplify|rewrite|improve|speed|memory)\b|重构|优化|性能|清理|简化"),
    ("脚本与自动化", r"\b(script|cron|automation|workflow|cli|command|shell|bash|python)\b|脚本|自动化|定时任务|命令行"),
    ("配置与环境", r"\b(config|env|dotenv|setup|ssh|tmux|terminal|permission|port|proxy)\b|配置|环境|权限|终端|代理"),
    ("文档与写作", r"\b(doc|docs|readme|markdown|write|essay|report|summary|translate)\b|文档|说明|报告|总结|翻译|写作"),
    ("模型与 AI 工程", r"\b(llm|prompt|token|embedding|openai|anthropic|claude|fine-?tun|eval|rag|subagent|multi-agent|agent\s+(?:loop|framework|platform|swarm|skill|trace|memory)|ai\s+agent|智能体|提示词|微调|评测|大模型)\b|模型|大语言模型|LLM|LangChain|transformer"),
    ("数据处理与爬虫", r"\b(scrape|crawl|download|fetch|parse|extract|convert|export|import)\b|下载|抓取|解析|转换|导出|爬虫"),
]
TR = [(n, re.compile(p, re.I)) for n, p in TOPICS]

TOOL_CATS = [
    ("命令执行", r"^(bash|sh|shell|exec|execute|exec_command|run_command|PowerShell|write_stdin|REPL|Poll|Monitor|Terminal)$"),
    ("文件读取", r"^(read|Read|read_file|view|view_image|cat|ls|get_file)$"),
    ("文件编辑", r"^(edit|Edit|write|Write|apply_patch|patch|create|write_file|edit_file|NotebookEdit)$"),
    ("搜索检索", r"^(grep|Grep|rg|glob|Glob|semantic_search|ToolSearch|websearch|web_search|search_web|fetch_content)$"),
    ("网络访问", r"^(webfetch|WebFetch|WebSearch|web_fetch|openBrowserPage|typeInPage|screenshotPage|runPlaywrightCode|browser)$"),
    ("代理协作", r"^(Agent|Task|spawn_agent|send_message|SendMessage|ListAgents|list_agents|subagent|contact_supervisor|followup_task|task_complete|manage_task|Monitor|TodoWrite)$"),
    ("计划与交互", r"^(question|AskUserQuestion|ask_user|ask_question|request_user_input_async|StructuredOutput|update_plan|wrap_up|Skill|skill|update_focus)$"),
]
TOOL_CAT_RE = [(name, re.compile(pat, re.I)) for name, pat in TOOL_CATS]
TOOL_CAT_NAMES = [n for n, _ in TOOL_CAT_RE] + ["MCP 扩展", "其他"]


def tool_cat(name):
    for n, rx in TOOL_CAT_RE:
        if rx.match(name or ""):
            return n
    if (name or "").startswith("mcp__"):
        return "MCP 扩展"
    return "其他"


def topic_of(text):
    for n, rx in TR:
        if rx.search(text):
            return n
    return "其他/未分类"


# ---------------- 质量标记（与 deep_viz.py FRULES 同口径） ----------------

EXCERPT_RE = re.compile(r"^Selected |^Code excerpt|^Engineering drawing review|^One-paragraph brief")
BATCH_RE = re.compile(
    r"Ralph loop|中文前沿模型工作轨迹数据集|You are an attacker|You are a reviewer|"
    r"viability-gate.*false-positive|change order|variation operator|Scheduled run|"
    r"gek swarm|Complete the assignment",
    re.I,
)
BAD_MODELS = {"<synthetic>", "mixed", "unknown", "None", ""}


def estimate_tokens(chars):
    """与前端 JS Math.round(ch/4) 一致（chars >= 0）。"""
    return int(chars / 4 + 0.5)


def flags_of(row):
    notes = row.get("notes") or ""
    text = (row.get("title") or "") + " " + notes
    flags = []
    if EXCERPT_RE.search(notes):
        flags.append("excerpt")
    if BATCH_RE.search(text):
        flags.append("batch")
    if (row.get("model") or "") in BAD_MODELS:
        flags.append("synthetic")
    if (row.get("outcome") or "") == "unsure":
        flags.append("unsure")
    return flags


def trace_features(row, path):
    """读取单条 trace，返回与 deep_data.json / 漏斗完全一致的精简特征。"""
    tool_calls = user_turns = messages = chars = nmsg = 0
    parse_ok = True
    cats = collections.Counter()
    try:
        for line in open(path, encoding="utf-8"):
            if not line.strip():
                continue
            try:
                o = json.loads(line)
            except Exception:
                nmsg += 1  # 计为不可解析行，稍后由 parse_ok 排除
                parse_ok = False
                continue
            if o.get("type") != "message":
                continue
            m = o.get("message") or {}
            messages += 1
            nmsg += 1
            if m.get("role") == "user":
                user_turns += 1
            c = m.get("content")
            if isinstance(c, str):
                chars += len(c)
            for tc in (m.get("toolCalls") or []):
                fn = (tc.get("function") or {}).get("name") or tc.get("name") or "?"
                cats[tool_cat(fn)] += 1
            tool_calls += len(m.get("toolCalls") or [])
    except Exception:
        parse_ok = False

    steps = row.get("steps") or 0
    title = row.get("title") or ""
    notes = row.get("notes") or ""
    feats = {
        "id": row.get("id"),
        "t": title[:160],
        "n": notes[:120],
        "h": row.get("harness") or "unknown",
        "m": row.get("model") or "unknown",
        "o": row.get("outcome") or "unknown",
        "s": steps,
        "b": row.get("bytes") or 0,
        "p": row.get("pictures") or 0,
        "pub": row.get("published") or 0,
        "lv": level_of(steps),
        "fb": fine_bin(steps),
        "tp": topic_of(title + " " + notes),
        "tc": tool_calls,
        "ut": user_turns,
        "msg": messages,
        "ch": chars,
        "cats": dict(cats),
        "f": flags_of(row),
    }
    feats["_parse_ok"] = parse_ok and nmsg > 0
    feats["_est"] = estimate_tokens(chars)
    return feats


# ---------------- 漏斗规则（顺序即执行顺序） ----------------

FUNNEL_RULES = [
    {"k": "excerpt", "name": "去节选片段", "cat": "噪声", "on": True,
     "test": lambda f, cfg: "excerpt" in f["f"]},
    {"k": "batch", "name": "去批量模板", "cat": "噪声", "on": True,
     "test": lambda f, cfg: "batch" in f["f"]},
    {"k": "synthetic", "name": "去合成/未知模型", "cat": "噪声", "on": True,
     "test": lambda f, cfg: "synthetic" in f["f"]},
    {"k": "unsure", "name": "去无明确结论", "cat": "标注", "on": True,
     "test": lambda f, cfg: f["o"] == "unsure"},
    {"k": "failed", "name": "去失败样本", "cat": "标注", "on": False,
     "test": lambda f, cfg: f["o"] == "failed"},
    {"k": "zero_tc", "name": "去零工具调用", "cat": "结构", "on": True,
     "test": lambda f, cfg: f["tc"] == 0},
    {"k": "too_long", "name": "限长", "cat": "结构", "on": True,
     "test": lambda f, cfg: f["_est"] > cfg["max_tok"]},
    {"k": "short", "name": "去 L1 超短残片", "cat": "结构", "on": True,
     "test": lambda f, cfg: f["s"] <= 10},
]


def funnel_stages(feats, enabled=None, max_tok=64000):
    """按顺序执行规则，返回每级 {key,label,kept,drop,tok}；首级为原始集。"""
    cfg = {"max_tok": max_tok}
    on = set(enabled if enabled is not None else [r["k"] for r in FUNNEL_RULES if r["on"]])
    rules = [r for r in FUNNEL_RULES if r["k"] in on]
    cur = feats
    stages = [{"key": "raw", "label": "原始集", "kept": len(cur),
               "drop": 0, "tok": sum(f["_est"] for f in cur)}]
    for rule in rules:
        nxt = [f for f in cur if not rule["test"](f, cfg)]
        stages.append({
            "key": rule["k"],
            "label": rule["name"],
            "kept": len(nxt),
            "drop": len(cur) - len(nxt),
            "tok": sum(f["_est"] for f in nxt),
        })
        cur = nxt
    return stages, cur


def stage_of(feats, key, max_tok=64000):
    """返回被某条规则单独命中的样本（用于漏斗下钻）。"""
    cfg = {"max_tok": max_tok}
    for rule in FUNNEL_RULES:
        if rule["k"] == key:
            return [f for f in feats if rule["test"](f, cfg)]
    return []
