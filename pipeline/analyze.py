#!/usr/bin/env python3
"""对 commontraces 语料做全量统计分析，结果输出为 analysis.json。"""
import collections
import datetime
import json
import os
import re
import statistics

BASE = os.path.dirname(os.path.abspath(__file__))
rows = [json.loads(l) for l in open(os.path.join(BASE, "index.jsonl"), encoding="utf-8")]

TOPICS = [
    ("前端与界面", r"\b(react|vue|next\.?js|frontend|css|html|ui|ux|component|tailwind|vite|svelte|angular|页面|前端|界面|样式|组件|布局|按钮|动画)\b|前端|界面|组件|样式|页面|动画"),
    ("后端与 API", r"\b(api|backend|server|endpoint|flask|fastapi|express|django|graphql|grpc|rest|middleware|路由|服务)\b|后端|接口|服务端|路由"),
    ("数据库与数据", r"\b(sql|database|postgres|mysql|sqlite|mongo|redis|migration|schema|query|dataframe|pandas|csv|jsonl|数据库|表结构|迁移|查询)\b|数据库|迁移|数据"),
    ("Git 与协作", r"\b(git|commit|branch|merge|rebase|pull request|\bpr\b|diff|stash|github|gitlab|提交|分支|合并|冲突|代码审查)\b|提交|分支|合并|冲突|gitignore"),
    ("测试与质量", r"\b(test|pytest|jest|vitest|unittest|typecheck|lint|eslint|coverage|spec|assert|测试|单测|类型检查|检查|报错)\b|测试|单测|类型检查|lint|覆盖率"),
    ("构建与部署", r"\b(build|deploy|docker|kubernetes|k8s|ci|cd|github actions|npm|bun|cargo|make|release|install|编译|部署|构建|发布|安装|依赖)\b|部署|构建|发布|安装|依赖|docker"),
    ("调试与排错", r"\b(debug|fix|bug|error|crash|issue|traceback|exception|broken|fails?|failed|investigate|why|修|报错|异常|崩溃|排查|定位|为什么|为何)\b|修复|报错|异常|排查|为什么|为何|调试|bug"),
    ("重构与优化", r"\b(refactor|optimize|performance|cleanup|simplify|rewrite|improve|speed|memory|重构|优化|性能|清理|简化|改写)\b|重构|优化|性能|清理|简化"),
    ("脚本与自动化", r"\b(script|cron|automation|workflow|cli|command|shell|bash|python|自动|脚本|定时任务|命令行)\b|脚本|自动化|定时任务|命令行"),
    ("配置与环境", r"\b(config|env|dotenv|setup|ssh|tmux|terminal|permission|port|proxy|配置|环境|权限|终端|代理)\b|配置|环境|权限|终端|代理"),
    ("文档与写作", r"\b(doc|docs|readme|markdown|write| essay|report|summary|translate|文档|说明|报告|总结|翻译|写作)\b|文档|说明|报告|总结|翻译|写作"),
    ("模型与 AI 工程", r"\b(llm|prompt|agent|token|model|embedding|openai|anthropic|claude|api key|fine-?tun|eval|rag|提示词|模型|智能体)\b|模型|提示词|智能体|微调|评测"),
    ("数据处理与爬虫", r"\b(scrape|crawl|download|fetch|parse|extract|convert|export|import|download|下载|抓取|解析|转换|导出|导入)\b|下载|抓取|解析|转换|导出|爬虫"),
]
TOPIC_RE = [(name, re.compile(pat, re.I)) for name, pat in TOPICS]


def classify(text):
    hits = [name for name, pat in TOPIC_RE if pat.search(text)]
    return hits


def main():
    stats = {
        "harness": collections.Counter(),
        "model": collections.Counter(),
        "outcome": collections.Counter(),
        "harness_outcome": collections.Counter(),
        "topics": collections.Counter(),
        "topic_primary": collections.Counter(),
        "language": collections.Counter(),
        "roles": collections.Counter(),
        "tools": collections.Counter(),
        "tools_by_harness": collections.defaultdict(collections.Counter),
        "hourly": collections.Counter(),
        "daily": collections.Counter(),
        "steps_buckets": collections.Counter(),
        "bytes_buckets": collections.Counter(),
        "messages_per_trace": [],
        "user_first_len": [],
        "tool_call_total": 0,
        "has_notes": 0,
        "has_pictures": 0,
        "pictures_total": 0,
        "redaction_markers": collections.Counter(),
        "title_patterns": collections.Counter(),
    }
    times = []
    steps_all = []
    bytes_all = []
    outliers = []

    for r in rows:
        h = r.get("harness") or "unknown"
        o = r.get("outcome") or "unknown"
        m = r.get("model") or "unknown"
        stats["harness"][h] += 1
        stats["model"][m] += 1
        stats["outcome"][o] += 1
        stats["harness_outcome"][(h, o)] += 1
        pub = datetime.datetime.fromtimestamp(r["published"])
        stats["daily"][pub.strftime("%Y-%m-%d")] += 1
        stats["hourly"][pub.strftime("%H")] += 1
        times.append(r["published"])
        steps = r.get("steps") or 0
        size = r.get("bytes") or 0
        steps_all.append(steps)
        bytes_all.append(size)
        if r.get("notes"):
            stats["has_notes"] += 1
        if r.get("pictures"):
            stats["has_pictures"] += 1
            stats["pictures_total"] += r["pictures"]
        stats["steps_buckets"][
            "2-10" if steps <= 10 else "11-30" if steps <= 30 else "31-100" if steps <= 100
            else "101-300" if steps <= 300 else "301-1000" if steps <= 1000 else "1000+"
        ] += 1
        stats["bytes_buckets"][
            "<10KB" if size < 1e4 else "10-50KB" if size < 5e4 else "50-200KB" if size < 2e5
            else "200KB-1MB" if size < 1e6 else "1-5MB" if size < 5e6 else "5MB+"
        ] += 1
        if steps > 1000 or size > 8e6:
            outliers.append({"id": r["id"], "title": r["title"][:120], "steps": steps,
                             "bytes": size, "harness": h, "outcome": o, "model": m})

        title = r.get("title") or ""
        notes = r.get("notes") or ""
        text = title + " " + notes
        cjk = len(re.findall(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]", text))
        stats["language"]["中文/日文/韩文" if cjk > 3 else "英文为主" if text else "无标题"] += 1
        hits = classify(text)
        if hits:
            stats["topics"][hits[0]] += 1
            for t in hits:
                stats["topic_primary"][t] += 1
        else:
            stats["topic_primary"]["其他/未分类"] += 1
        for marker in ["[USER_1]", "[EMAIL_1]", "[REDACTED]", "[IP_1]", "[KEY_1]", "[SECRET"]:
            if marker in text:
                stats["redaction_markers"][marker] += 1
        if title.startswith("["):
            stats["title_patterns"]["方括号前缀(图片/标签)"] += 1
        elif re.match(r"^(fix|add|implement|build|create|update|refactor|debug|test|write|check|make|run|set up|please|help|how|why|can you|ignore|commit|remove|deploy|install|explain)\b", title, re.I):
            stats["title_patterns"]["动词开头的任务指令"] += 1
        elif len(title) < 30 and not title.endswith("?"):
            stats["title_patterns"]["短标题/会话摘要"] += 1
        else:
            stats["title_patterns"]["描述性长标题"] += 1

        path = os.path.join(BASE, "traces", os.path.basename(r["file"])[:-3])
        if not os.path.isfile(path):
            continue
        nmsg = 0
        first_user = ""
        for line in open(path, encoding="utf-8"):
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if obj.get("type") == "message":
                msg = obj.get("message") or {}
                role = msg.get("role") or "unknown"
                stats["roles"][role] += 1
                nmsg += 1
                if role == "user" and not first_user:
                    c = msg.get("content")
                    first_user = c if isinstance(c, str) else json.dumps(c, ensure_ascii=False)
                calls = msg.get("toolCalls") or []
                stats["tool_call_total"] += len(calls)
                for call in calls:
                    fn = (call.get("function") or {}).get("name") or call.get("name") or "unknown"
                    stats["tools"][fn] += 1
                    stats["tools_by_harness"][h][fn] += 1
        stats["messages_per_trace"].append(nmsg)
        stats["user_first_len"].append(len(first_user))
        for marker in ["[USER_1]", "[EMAIL_1]", "[REDACTED]", "[IP_1]", "[KEY_1]", "[SECRET"]:
            if marker in first_user:
                stats["redaction_markers"][marker + "(首条)"] += 1

    def pct(sorted_vals, p):
        return sorted_vals[min(len(sorted_vals) - 1, int(len(sorted_vals) * p))]

    s_sorted, b_sorted = sorted(steps_all), sorted(bytes_all)
    out = {
        "total_traces": len(rows),
        "total_bytes": sum(bytes_all),
        "total_messages": sum(stats["roles"].values()),
        "total_tool_calls": stats["tool_call_total"],
        "time_range": [datetime.datetime.fromtimestamp(min(times)).isoformat(),
                       datetime.datetime.fromtimestamp(max(times)).isoformat()],
        "steps": {"min": min(steps_all), "median": statistics.median(steps_all),
                  "mean": round(statistics.mean(steps_all), 1), "p90": pct(s_sorted, .9),
                  "p99": pct(s_sorted, .99), "max": max(steps_all)},
        "bytes": {"median": statistics.median(bytes_all), "mean": round(statistics.mean(bytes_all)),
                  "p90": pct(b_sorted, .9), "max": max(bytes_all)},
        "messages_per_trace": {"median": statistics.median(stats["messages_per_trace"]),
                               "mean": round(statistics.mean(stats["messages_per_trace"]), 1)},
        "first_user_len": {"median": statistics.median(stats["user_first_len"]),
                           "mean": round(statistics.mean(stats["user_first_len"]), 1)},
        "has_notes": stats["has_notes"],
        "has_pictures": stats["has_pictures"],
        "pictures_total": stats["pictures_total"],
        "harness": dict(stats["harness"].most_common()),
        "model_top30": dict(stats["model"].most_common(30)),
        "model_unique": len(stats["model"]),
        "outcome": dict(stats["outcome"].most_common()),
        "harness_outcome": {f"{k[0]}|{k[1]}": v for k, v in stats["harness_outcome"].most_common()},
        "topics_multi_label": dict(stats["topic_primary"].most_common()),
        "topics_primary": dict(stats["topics"].most_common()),
        "language": dict(stats["language"]),
        "roles": dict(stats["roles"]),
        "tools_top30": dict(stats["tools"].most_common(30)),
        "tools_by_harness": {k: dict(v.most_common(8)) for k, v in stats["tools_by_harness"].items()},
        "daily": dict(sorted(stats["daily"].items())),
        "hourly": dict(sorted(stats["hourly"].items())),
        "steps_buckets": dict(stats["steps_buckets"]),
        "bytes_buckets": dict(stats["bytes_buckets"]),
        "redaction_markers": dict(stats["redaction_markers"]),
        "title_patterns": dict(stats["title_patterns"]),
        "outliers": sorted(outliers, key=lambda x: -x["steps"])[:25],
    }
    with open(os.path.join(BASE, "analysis.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    for key in ["total_traces", "total_bytes", "total_messages", "total_tool_calls",
                "steps", "roles", "tools_top30", "topics_multi_label", "language",
                "title_patterns", "redaction_markers", "has_notes", "has_pictures"]:
        print(key, "=", out[key])
    print("outliers count:", len(outliers))


if __name__ == "__main__":
    main()
