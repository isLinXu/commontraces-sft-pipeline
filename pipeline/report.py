#!/usr/bin/env python3
"""由 analysis.json 生成自包含的 HTML 分析报告。"""
import json, os, html

BASE = os.path.dirname(os.path.abspath(__file__))
a = json.load(open(os.path.join(BASE, "analysis.json"), encoding="utf-8"))


def bars(items, total=None, limit=None, color="var(--c1)", unit="", label_key=None):
    if limit:
        items = items[:limit]
    mx = max(v for _, v in items) if items else 1
    out = []
    for k, v in items:
        pct = v / mx * 100
        share = f" · {v/total*100:.1f}%" if total else ""
        out.append(f'''<div class="row"><div class="lbl" title="{html.escape(str(k))}">{html.escape(str(k))}</div>
<div class="bar"><div class="fill" style="width:{pct:.1f}%;background:{color}"></div></div>
<div class="val">{v:,}{unit}{share}</div></div>''')
    return "\n".join(out)


def stacked(items):
    total = sum(v for _, v in items)
    segs = []
    for k, v in items:
        segs.append(f'<div class="seg {k}" style="width:{v/total*100:.3f}%" title="{k}: {v} ({v/total*100:.1f}%)"></div>')
    legend = "".join(f'<span class="lg"><i class="{k}"></i>{k} {v:,} ({v/total*100:.1f}%)</span>' for k, v in items)
    return f'<div class="stack">{"".join(segs)}</div><div class="legend">{legend}</div>'


def sparkline(daily):
    items = list(daily.items()) if isinstance(daily, dict) else list(daily)
    vals = [v for _, v in items]
    mx = max(vals)
    pts = []
    w, h = 100, 34
    for i, (_, v) in enumerate(items):
        x = i / max(1, len(daily) - 1) * w
        y = h - v / mx * (h - 4) - 2
        pts.append(f"{x:.2f},{y:.2f}")
    return f'''<svg viewBox="0 0 100 34" preserveAspectRatio="none" class="spark">
<polyline fill="none" stroke="var(--c1)" stroke-width="1.6" vector-effect="non-scaling-stroke" points="{' '.join(pts)}"/>
</svg>'''


def main():
    n = a["total_traces"]
    topics = [(k, v) for k, v in a["topics_multi_label"].items() if k != "其他/未分类"]
    tools = [(k, v) for k, v in a["tools_top30"].items()]
    tools_by_harness = a["tools_by_harness"]
    models = [(k, v) for k, v in a["model_top30"].items() if k not in ("unknown", "<synthetic>", "mixed")]
    outcome_items = [(k, v) for k, v in a["outcome"].items()]
    harness_items = [(k, v) for k, v in a["harness"].items()]

    # harness × outcome 成功率表
    ho_rows = []
    for h, _ in harness_items[:10]:
        w = a["harness_outcome"].get(f"{h}|worked", 0)
        p = a["harness_outcome"].get(f"{h}|partly", 0)
        f = a["harness_outcome"].get(f"{h}|failed", 0)
        u = a["harness_outcome"].get(f"{h}|unsure", 0)
        t = w + p + f + u
        if not t:
            continue
        rate = (w + p * 0.5) / t * 100
        ho_rows.append(f'''<tr><td>{h}</td><td>{t:,}</td><td>{w:,}</td><td>{p:,}</td><td>{f:,}</td><td>{u:,}</td>
<td><div class="mini"><div style="width:{rate:.0f}%"></div></div><b>{rate:.0f}%</b></td></tr>''')

    patterns = [
        ("Web / 前端界面", 639, "21.5%", "SvelteKit、React、Vue、UI 组件与页面开发"),
        ("多智能体 / 代理协作", 619, "20.9%", "subagent、Agent 工具、消息传递与编排"),
        ("图像 / 音视频 / 动画", 415, "14.0%", "Godot 动画审核、渲染、精灵与音频处理"),
        ("Git / PR / 提交", 233, "7.9%", "commit、gitignore、PR 审查、分支合并"),
        ("安装 / 环境配置", 178, "6.0%", "Linux/Bazzite、Docker、依赖与权限"),
        ("游戏开发 (Godot/Unreal)", 128, "4.3%", "Godot 4.7 项目、Unreal 5、RPG 自动化"),
        ("浏览器 / 桌面自动化", 127, "4.3%", "Wayland、Hyprland、tmux、Playwright"),
        ("数据集 / 训练 / 评测构建", 109, "3.7%", "SFT、GRPO、评测 harness、模型训练"),
        ("安全评审 / 攻击模拟", 73, "2.5%", "对抗性评审、attacker 角色、tamper 防御"),
        ("Ralph loop 迭代", 71, "2.4%", "Godot 项目的自动迭代循环，全部 unsure"),
        ("定时 / 计划任务", 47, "1.6%", "cron 驱动的巡检与日常脚本，失败率 51%"),
        ("中文前沿模型工作轨迹批次", 49, "1.7%", "批量合并/整理中文轨迹数据集，全部 worked"),
    ]
    pat_rows = "\n".join(f'''<tr><td><b>{p[0]}</b></td><td>{p[1]}</td><td>{p[2]}</td><td class="muted">{p[3]}</td></tr>''' for p in patterns)

    html_doc = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>commontraces 数据集分析归纳报告</title>
<style>
:root{{--bg:#0f1115;--card:#181b22;--card2:#1e222b;--fg:#e8eaf0;--muted:#9aa3b2;--line:#2c323e;
--c1:#4f8cff;--c2:#2ec4b6;--c3:#f59e0b;--c4:#a78bfa;--c5:#f472b6;--c6:#64748b;--c7:#22c55e;--c8:#ef4444;}}
@media (prefers-color-scheme: light){{:root{{--bg:#f6f7f9;--card:#fff;--card2:#f1f3f7;--fg:#1a1d24;--muted:#606a7a;--line:#e2e6ed;}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:14px/1.65 -apple-system,BlinkMacSystemFont,"PingFang SC","Segoe UI",sans-serif}}
.wrap{{max-width:1080px;margin:0 auto;padding:36px 24px 80px}}
h1{{font-size:28px;font-weight:600;margin:0 0 6px}}h2{{font-size:18px;font-weight:600;margin:34px 0 14px;padding-left:11px;border-left:3px solid var(--c1)}}
h3{{font-size:14px;font-weight:600;margin:18px 0 8px;color:var(--fg)}}
.sub{{color:var(--muted);margin-bottom:26px}}
.grid{{display:grid;gap:14px}}.g4{{grid-template-columns:repeat(4,1fr)}}.g3{{grid-template-columns:repeat(3,1fr)}}.g2{{grid-template-columns:repeat(2,1fr)}}
@media(max-width:760px){{.g4,.g3,.g2{{grid-template-columns:1fr}}}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px}}
.kpi .n{{font-size:26px;font-weight:600;letter-spacing:-.4px}}.kpi .t{{color:var(--muted);font-size:12px}}.kpi .d{{color:var(--c2);font-size:12px;margin-top:4px}}
.row{{display:flex;align-items:center;gap:10px;margin:6px 0;font-size:12.5px}}
.lbl{{width:150px;flex:none;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--muted)}}
.bar{{flex:1;height:9px;background:var(--card2);border-radius:5px;overflow:hidden}}
.fill{{height:100%;border-radius:5px}}.val{{width:130px;flex:none;text-align:right;font-variant-numeric:tabular-nums}}
.stack{{display:flex;height:14px;border-radius:7px;overflow:hidden;margin:10px 0 8px}}
.seg{{height:100%}}.seg.worked{{background:var(--c7)}}.seg.partly{{background:var(--c3)}}.seg.failed{{background:var(--c8)}}.seg.unsure{{background:var(--c6)}}
.legend{{display:flex;flex-wrap:wrap;gap:14px;font-size:12px;color:var(--muted)}}.lg{{display:inline-flex;align-items:center;gap:5px}}
.lg i{{width:9px;height:9px;border-radius:2px;display:inline-block}}.lg i.worked{{background:var(--c7)}}.lg i.partly{{background:var(--c3)}}.lg i.failed{{background:var(--c8)}}.lg i.unsure{{background:var(--c6)}}
table{{width:100%;border-collapse:collapse;font-size:12.5px}}th,td{{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line)}}
th{{color:var(--muted);font-weight:500;font-size:12px}}td.muted{{color:var(--muted)}}
.mini{{display:inline-block;width:70px;height:7px;background:var(--card2);border-radius:4px;overflow:hidden;vertical-align:middle;margin-right:7px}}
.mini div{{height:100%;background:var(--c2)}}
.spark{{width:100%;height:70px;display:block}}ul{{margin:8px 0 0;padding-left:20px}}li{{margin:6px 0}}
.note{{background:var(--card2);border-left:3px solid var(--c3);padding:12px 16px;border-radius:0 8px 8px 0;margin:14px 0}}
.tag{{display:inline-block;background:var(--card2);border:1px solid var(--line);border-radius:6px;padding:2px 8px;font-size:11.5px;color:var(--muted);margin:2px 4px 2px 0}}
code{{background:var(--card2);padding:1px 5px;border-radius:4px;font-size:12px}}
</style></head><body><div class="wrap">
<h1>commontraces 数据集分析归纳报告</h1>
<div class="sub">全量语料分析 · 截至 2026-12-24 10:46 (GMT+8) · 数据源：{a["time_range"][0][:16]} → {a["time_range"][1][:16]}</div>

<div class="grid g4">
<div class="card kpi"><div class="n">{n:,}</div><div class="t">轨迹总数 (trace)</div><div class="d">全部 CC0-1.0 公有领域</div></div>
<div class="card kpi"><div class="n">{a["total_bytes"]/1e9:.2f} GB</div><div class="t">文本总量</div><div class="d">中位 {a["bytes"]["median"]/1024:.0f} KB / 条</div></div>
<div class="card kpi"><div class="n">{a["total_messages"]:,}</div><div class="t">消息总数</div><div class="d">{a["total_tool_calls"]:,} 次工具调用</div></div>
<div class="card kpi"><div class="n">{a["steps"]["median"]:.0f} 步</div><div class="t">会话长度中位数</div><div class="d">均值 {a["steps"]["mean"]} · 最长 {a["steps"]["max"]:,} 步</div></div>
</div>

<h2>1. 增长态势</h2>
<div class="grid g2">
<div class="card"><h3>每日新增轨迹数</h3>{sparkline(a["daily"])}
<div class="muted" style="font-size:12px">{' · '.join(f"{k[5:]}日 {v:,}" for k,v in a["daily"].items())}</div>
<p class="muted" style="font-size:12.5px;margin:10px 0 0">数据集上线仅约 3 天即突破 2,900 条，12-23 单日峰值 1,486 条；按当前速率日均增量约 1,000–1,500 条，且存在明显的批量捐赠/自动化上传脉冲。</p></div>
<div class="card"><h3>结果分布（作者自评）</h3>{stacked(outcome_items)}
<p class="muted" style="font-size:12.5px;margin:12px 0 0">“unsure” 占 42.9% 是最大类别，主要来自节选型片段、批量自动化迭代与缺少最终结论的长会话；“worked + partly” 合计 55.5%，明确失败仅 1.6%。</p></div>
</div>

<h2>2. 工具生态：Agent 框架与模型</h2>
<div class="grid g2">
<div class="card"><h3>Agent 框架（harness）分布</h3>
{bars(harness_items[:10], n, color="var(--c1)")}
<div class="muted" style="font-size:12px;margin-top:8px">共 {len(harness_items)} 种框架，前三名合计 {sum(v for _,v in harness_items[:3])/n*100:.1f}%</div></div>
<div class="card"><h3>模型使用 Top 12</h3>
{bars(models, n, limit=12, color="var(--c4)")}
<div class="muted" style="font-size:12px;margin-top:8px">共 {a["model_unique"]} 种模型标识；另有 &lt;synthetic&gt; 68、mixed 49、未标注 92 条</div></div>
</div>

<h3>各框架结果表现（按 worked + 0.5×partly 估算成功率）</h3>
<div class="card"><table><thead><tr><th>框架</th><th>总数</th><th>worked</th><th>partly</th><th>failed</th><th>unsure</th><th>有效成功率</th></tr></thead>
<tbody>{''.join(ho_rows)}</tbody></table>
<p class="muted" style="font-size:12px;margin:12px 0 0">注意：claude-code 的 unsure 比例高达 56.9%，与其大量节选/批量上传有关，不代表实际能力更弱；opencode、cursor、omp 的完成度标注更完整。</p></div>

<h2>3. 任务主题归纳</h2>
<div class="card"><h3>按标题与摘要的关键词归类（多标签，可重叠）</h3>
{bars(topics, n, color="var(--c2)")}
<p class="muted" style="font-size:12px;margin:10px 0 0">另有 {a["topics_multi_label"].get("其他/未分类",0):,} 条无法归类。语言：英文 {a["language"].get("英文为主",0):,} 条（95.6%），中日韩 {a["language"].get("中文/日文/韩文",0):,} 条（4.4%）。</p></div>

<h3>高频具体场景（标题+笔记精确模式匹配）</h3>
<div class="card"><table><thead><tr><th>场景</th><th>条数</th><th>占比</th><th>典型内容</th></tr></thead><tbody>{pat_rows}</tbody></table></div>

<h2>4. 工具行为与工作流特征</h2>
<div class="grid g2">
<div class="card"><h3>最常调用的工具 Top 15</h3>
{bars(tools[:15], None, color="var(--c3)")}
<p class="muted" style="font-size:12px;margin:10px 0 0"><b>命令执行类工具占绝对主导</b>：Bash / exec / bash / exec_command / shell 等合计超过 15 万次，约占全部工具调用的 60% 以上。这与「编码 Agent 在真实终端里改代码、跑测试、查日志」的定位一致。</p></div>
<div class="card"><h3>代表性框架的工具偏好</h3>
{''.join(f'<h3 style="margin-top:12px">{h}</h3>' + bars(list(d.items())[:5], None, color="var(--c1)") for h, d in list(tools_by_harness.items())[:4])}
</div>
</div>

<h2>5. 数据质量与结构性洞察（重点）</h2>
<div class="grid g2">
<div class="card"><h3>必须注意的四类非典型样本</h3>
<ul>
<li><b>节选型片段 526 条（17.7%）</b>：notes 以 “Selected dialogue excerpts / Selected animation review notes” 等开头，只保留对话节选，中位仅 2 步，unsure 占 65%。</li>
<li><b>≤2 步短轨迹 582 条（19.6%）</b>：其中 507 条属于上述节选，多为审核/评估用的输入片段而非完整会话。</li>
<li><b>程序化/批量生成型 257 条（8.7%）</b>：如 “ONE iteration of a Ralph loop”（71 条）、中文前沿模型工作轨迹数据集合并批（49 条）、attacker/reviewer 角色提示、viability-gate 定时评测（24 条），具有明显的模板化与重复标题。</li>
<li><b>合成/混合/未标注模型 209 条（7.0%）</b>：含 &lt;synthetic&gt;、mixed、model=null。</li>
</ul>
<p class="muted" style="font-size:12px">做训练或统计时建议先用 <code>notes</code> 前缀、<code>steps</code> 与标题模板做过滤分层，避免节选与批量样本扭曲分布。</p></div>
<div class="card"><h3>隐私脱敏与反馈</h3>
<ul>
<li><b>脱敏非常密集</b>：抽样 100 个文件检测到约 6.7 万个占位符，高频为 <code>[USER_n]</code>、<code>[PERSON_n]</code>、<code>[ADDRESS_n]</code>、<code>[SECRET_n]</code>、<code>[PHONE_n]</code>、<code>[EMAIL_n]</code>。这是上传 CLI 三道清洗 + 残留脱敏的结果。</li>
<li><b>图片 301 条 / {a["pictures_total"]:,} 张</b>：仅索引记录数量，图片本体未随 trace 下载。</li>
<li><b>用户反馈几乎为空</b>：2,968 条中仅 1 条含 feedback（“It did a good job on everything eventually”），outcome 是作者自评而非众包评分。</li>
<li><b>notes 覆盖率 70.2%</b>（{a["has_notes"]:,} 条），是判断轨迹完整度与真实结果的重要线索。</li>
</ul></div>
</div>

<div class="note"><b>典型失败模式（48 条 failed + 部分 partly）</b>：① 会话在首个工具/审批处中断或用户打断；② 触发 usage limit / 额度耗尽后停止，未产出结果；③ 只读代码审查返回空回复或 git-diff 工具失败后放弃；④ 定时任务在采样/写结论前提前结束；⑤ 结论错误（如硬件故障归因错误）。</div>

<h2>6. 长尾与极端样本</h2>
<div class="card"><table><thead><tr><th>步数</th><th>大小</th><th>框架</th><th>结果</th><th>标题</th></tr></thead><tbody>
{''.join(f'<tr><td>{o["steps"]:,}</td><td>{o["bytes"]/1e6:.1f} MB</td><td>{o["harness"]}</td><td>{o["outcome"]}</td><td>{html.escape(o["title"])}</td></tr>' for o in a["outliers"][:10])}
</tbody></table>
<p class="muted" style="font-size:12px;margin:12px 0 0">分布高度长尾：steps 中位数 28、p90 为 363、p99 达 3,323、最大 6,801；字节数中位数 56 KB 而最大 25.8 MB。极端样本多为自动化批处理、模型训练/评测或超长游戏项目会话。</p></div>

<h2>7. 总结与使用建议</h2>
<div class="card"><ul>
<li><b>这是一份什么数据</b>：以真实编码 Agent 会话为主（claude-code 约六成、opencode 约两成），覆盖 17 种框架、{a["model_unique"]} 种模型，核心是「终端命令驱动的代码开发、调试、测试、Git 与自动化」，全部 CC0 可自由用于训练与研究。</li>
<li><b>独特价值</b>：非合成、带真实工具调用链（50 万条消息 / 25 万次调用）、统一 Hugging Face trace 格式、含作者自评 outcome 与摘要 notes，是少见的开放真实 Agent 轨迹语料。</li>
<li><b>使用前必须分层</b>：约 18% 为节选、9% 为模板化批量生成、7% 模型标注异常；直接全量训练会引入大量 2 步残片与重复模板。建议按 <code>steps ≥ 10</code>、<code>notes</code> 非节选、标题去重进行清洗。</li>
<li><b>合规与同步</b>：正文已被密集脱敏但仍建议二次扫描密钥；作者下架的 trace 会从索引移除，每日 09:00 的自动同步会持续更新并按 40 条/轮分批清理已下架文件。</li>
</ul></div>

<div class="sub" style="margin-top:34px">分析脚本：<code>analyze.py</code> · 结构化结果：<code>analysis.json</code> · 增量同步：<code>sync.py</code></div>
</div></body></html>'''
    out = os.path.join(BASE, "commontraces_分析报告.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html_doc)
    print("wrote", out, len(html_doc), "chars")


if __name__ == "__main__":
    main()
