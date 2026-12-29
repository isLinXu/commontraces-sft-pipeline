#!/usr/bin/env python3
"""生成细粒度深度可视化 deep_dashboard.html（自包含，内嵌 deep_data.json，无外部依赖）。"""
import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
data = open(os.path.join(BASE, "deep_data.json"), encoding="utf-8").read()
# 防止 JSON 中出现的 </script> 提前闭合标签
data = data.replace("</", "<\\/")

HTML = r'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>commontraces 深度可视化 · 细粒度分层与下钻</title><style>
:root{--bg:#0f1115;--card:#181b22;--card2:#202530;--fg:#e8eaf0;--muted:#9aa3b2;--line:#2c323e;
--c1:#4f8cff;--c2:#2ec4b6;--c3:#f59e0b;--c4:#a78bfa;--c5:#f472b6;--c6:#64748b;--c7:#22c55e;--c8:#ef4444;
--shadow:0 4px 20px rgba(0,0,0,.25)}
@media(prefers-color-scheme:light){:root{--bg:#f6f7f9;--card:#fff;--card2:#f0f2f6;--fg:#171b23;--muted:#606a7a;--line:#e2e6ed;--shadow:0 4px 20px rgba(0,0,0,.06)}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:13.5px/1.55 -apple-system,BlinkMacSystemFont,"PingFang SC","Segoe UI",sans-serif}
.wrap{max-width:1380px;margin:0 auto;padding:28px 22px 90px}h1{font-size:25px;font-weight:650;margin:0 0 4px;letter-spacing:-.3px}
h2{font-size:15.5px;font-weight:600;margin:28px 0 11px;padding-left:10px;border-left:3px solid var(--c1)}
h3{font-size:13px;font-weight:600;margin:0 0 9px}.sub,.muted{color:var(--muted)}.sub{font-size:12.5px;margin-bottom:18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:15px 17px}
.grid{display:grid;gap:13px}.g2{grid-template-columns:repeat(2,1fr)}.g3{grid-template-columns:repeat(3,1fr)}.g4{grid-template-columns:repeat(4,1fr)}
@media(max-width:980px){.g2,.g3,.g4{grid-template-columns:1fr}}
.kpi .n{font-size:23px;font-weight:650;font-variant-numeric:tabular-nums}.kpi .t{color:var(--muted);font-size:11.5px}.kpi .d{color:var(--c2);font-size:11px;margin-top:3px}
.filters{position:sticky;top:0;z-index:20;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px;margin-bottom:18px;box-shadow:var(--shadow)}
.frow{display:flex;flex-wrap:wrap;gap:9px;align-items:center}
.frow+.frow{margin-top:9px;padding-top:9px;border-top:1px solid var(--line)}
.fgroup{display:flex;align-items:center;gap:6px;font-size:12px;color:var(--muted)}
select,input[type=text]{background:var(--card2);color:var(--fg);border:1px solid var(--line);border-radius:7px;padding:5px 9px;font:12.5px inherit;outline:none}
input[type=text]{min-width:230px}select:focus,input:focus{border-color:var(--c1)}
.btn{background:var(--card2);color:var(--fg);border:1px solid var(--line);border-radius:7px;padding:5px 10px;font:12px inherit;cursor:pointer;transition:.15s}
.btn:hover{border-color:var(--c1)}.btn.on{background:var(--c1);color:#fff;border-color:var(--c1)}
.chk{display:inline-flex;align-items:center;gap:4px;font-size:12px;color:var(--muted);cursor:pointer;user-select:none}
.chk input{accent-color:var(--c1)}
.tag{display:inline-block;font-size:10.5px;padding:1px 6px;border-radius:5px;background:var(--card2);color:var(--muted);margin-right:3px}
.tag.bad{background:color-mix(in srgb,var(--c8) 18%,transparent);color:var(--c8)}
.tag.warn{background:color-mix(in srgb,var(--c3) 18%,transparent);color:var(--c3)}
.tag.ok{background:color-mix(in srgb,var(--c7) 18%,transparent);color:var(--c7)}
.legend{display:flex;flex-wrap:wrap;gap:12px;font-size:11.5px;color:var(--muted);margin-top:9px}
.lg{display:inline-flex;align-items:center;gap:5px}.lg i{width:9px;height:9px;border-radius:2px;display:inline-block}
.chart{width:100%;display:block}.ax{fill:var(--muted);font-size:10px}.lbl{fill:var(--fg);font-size:10.5px}
.bar{cursor:pointer;transition:opacity .12s}.bar:hover{opacity:.75}
.hint{font-size:11.5px;color:var(--muted);margin:8px 0 0}
table{width:100%;border-collapse:collapse;font-size:12px}th,td{padding:7px 8px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}
th{color:var(--muted);font-weight:500;font-size:11px;cursor:pointer;user-select:none;position:sticky;top:0;background:var(--card)}
th:hover{color:var(--fg)}tr.row{cursor:pointer}tr.row:hover{background:var(--card2)}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
.tblwrap{max-height:560px;overflow:auto;border:1px solid var(--line);border-radius:9px}
.detail{background:var(--card2);border-radius:8px;padding:12px 14px;margin:8px 0;font-size:12px}
.detail h4{margin:0 0 6px;font-size:13px}.detail a{color:var(--c1);text-decoration:none}
.catbar{display:flex;height:9px;border-radius:5px;overflow:hidden;margin-top:3px}
.pg{display:flex;align-items:center;gap:8px;justify-content:flex-end;margin-top:10px;font-size:12px;color:var(--muted)}
@media(max-width:980px){.fgrid{grid-template-columns:1fr!important}}
.rule{display:flex;align-items:flex-start;gap:8px;padding:7px 9px;border:1px solid var(--line);border-radius:8px;margin-bottom:6px;background:var(--card2)}
.rule.off{opacity:.5}.rnum{width:20px;height:20px;border-radius:5px;display:flex;align-items:center;justify-content:center;font-size:10.5px;flex:none;color:#fff}
.rbody{flex:1;min-width:0}.rtitle{font-size:12px;font-weight:500}.rdesc{font-size:10.5px;color:var(--muted);line-height:1.45}
.rmeta{font-size:10.5px;color:var(--muted);white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}
.rmeta b{color:var(--fg);font-weight:500}
#tt{position:fixed;z-index:99;pointer-events:none;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px 10px;font-size:11.5px;box-shadow:var(--shadow);max-width:330px;display:none;line-height:1.6}
.empty{text-align:center;padding:30px;color:var(--muted)}
</style></head><body><div class="wrap">
<h1>commontraces · 深度可视化</h1>
<div class="sub">15 档细粒度难度分箱 · 全局联动筛选 · 点击图表下钻 · 样本级明细浏览器 · 数据截至 <span id="ts"></span></div>

<div class="filters">
<div class="frow">
<div class="fgroup">难度 <span id="lvBtns"></span></div>
<div class="fgroup">框架 <select id="fH"></select></div>
<div class="fgroup">结果 <select id="fO"></select></div>
<div class="fgroup">主题 <select id="fT"></select></div>
<div class="fgroup">时间 <select id="fTime"><option value="all">全部</option><option value="1">近 24 小时</option><option value="3">近 3 天</option><option value="2">近 2 天</option></select></div>
<div class="fgroup">细桶 <select id="fBin"><option value="">全部</option></select></div>
</div>
<div class="frow">
<div class="fgroup">搜索 <input type="text" id="fQ" placeholder="标题 / 备注 / 模型 / ID 关键词"></div>
<div class="fgroup">排除 <label class="chk"><input type="checkbox" id="exBatch">批量模板</label>
<label class="chk"><input type="checkbox" id="exExcerpt">节选</label>
<label class="chk"><input type="checkbox" id="exSyn">合成模型</label>
<label class="chk"><input type="checkbox" id="exUnsure">unsure</label></div>
<button class="btn" id="reset">重置筛选</button>
<span class="muted" id="filterState" style="margin-left:auto;font-size:12px"></span>
</div>
</div>

<div class="grid g4" id="kpis"></div>

<h2>1. 细粒度难度分布（15 档 steps 分箱）</h2>
<div class="card"><div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
<h3 style="margin:0">条数 / 估算 token 双视角</h3>
<div><button class="btn on" data-vmode="both">双视角</button> <button class="btn" data-vmode="count">仅条数</button> <button class="btn" data-vmode="tok">仅 token</button></div></div>
<div id="cFine" style="margin-top:12px"></div>
<div class="hint">点击任一细桶可将其加入筛选，再次点击取消；悬停查看该桶完整统计（中位步数、worked 率、工具调用、token）。</div></div>

<h2>2. 细桶 × 结果构成</h2>
<div class="grid g2">
<div class="card"><h3>100% 堆叠（比例）</h3><div id="cStackPct"></div>
<div class="legend"><span class="lg"><i style="background:var(--c7)"></i>worked</span><span class="lg"><i style="background:var(--c3)"></i>partly</span><span class="lg"><i style="background:var(--c8)"></i>failed</span><span class="lg"><i style="background:var(--c6)"></i>unsure</span></div></div>
<div class="card"><h3>绝对条数堆叠</h3><div id="cStackAbs"></div>
<div class="hint">对比可看出：高难度桶并非更容易「失败」，而是更多地落入 unsure。</div></div>
</div>

<h2>3. 工具调用构成随难度演化</h2>
<div class="card"><h3>各难度层的工具类别占比（100% 堆叠）</h3><div id="cCats"></div>
<div class="legend" id="catLegend"></div>
<div class="hint">命令执行类占比随难度上升，说明长会话更依赖终端循环（执行→读输出→再执行）。</div></div>

<h2>4. 时间演化：发布量、难度与结果</h2>
<div class="card"><h3>按天新增轨迹（按结果堆叠）与 worked 率折线</h3><div id="cTime"></div>
<div class="legend"><span class="lg"><i style="background:var(--c7)"></i>worked</span><span class="lg"><i style="background:var(--c3)"></i>partly</span><span class="lg"><i style="background:var(--c8)"></i>failed</span><span class="lg"><i style="background:var(--c6)"></i>unsure</span><span class="lg"><i style="background:var(--c5)"></i>worked 率（右轴）</span></div>
<div class="hint">点击某天可加入时间窗筛选；注意 12-25 晚间的批量涌入会形成陡峭尖峰。</div></div>

<h2>5. token 预算分布（对数分桶）</h2>
<div class="card"><div class="grid g2">
<div><h3>估算 token 直方图（按 4 字符/token）</h3><div id="cTok"></div></div>
<div><h3>累计覆盖曲线：保留 ≤ N token 的样本比例</h3><div id="cCum"></div></div>
</div>
<div class="hint">虚线标出 8k / 32k / 64k / 128k 常见训练上下文预算，便于决定截断或分层采样阈值。</div></div>

<h2>6. 模型 × 难度 / 成功率</h2>
<div class="card"><h3>Top 20 模型：平均步数（对数）vs worked 率（气泡大小 = 样本数）</h3><div id="cModel"></div>
<div class="hint">气泡仅统计当前筛选集中 ≥ 15 条的模型；悬停查看模型全称与详细分布。</div></div>

<h2>7. 数据质量漏斗（可配置清洗规则）</h2>
<div class="card">
<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:12px">
<div><h3 style="margin:0">清洗规则与逐级损耗</h3>
<div class="hint" style="margin:2px 0 0">基于当前筛选集按序执行；每条规则可开关，支持阈值调节、下钻查看被剔除样本与导出通过集。</div></div>
<div><button class="btn on" data-fview="funnel">漏斗视图</button> <button class="btn" data-fview="waterfall">瀑布视图</button>
<button class="btn" id="fApply">应用为全局筛选</button> <button class="btn" id="fExport">导出通过集</button></div>
</div>
<div style="display:grid;grid-template-columns:minmax(260px,330px) minmax(0,1fr);gap:16px" class="fgrid">
<div id="fRules"></div><div id="fChart"></div>
</div>
<div id="fSummary" style="margin-top:14px"></div>
</div>

<h2>8. 样本浏览器（可排序 / 搜索 / 下钻）</h2>
<div class="card">
<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
<h3 style="margin:0">明细列表</h3><span class="muted" id="tblInfo" style="font-size:12px"></span></div>
<div class="tblwrap"><table><thead><tr>
<th data-k="t">标题 / 备注</th><th data-k="fb" class="num">细桶</th><th data-k="s" class="num">步数</th>
<th data-k="est" class="num">估算 token</th><th data-k="tc" class="num">工具调用</th>
<th data-k="h">框架</th><th data-k="m">模型</th><th data-k="o">结果</th><th data-k="pub" class="num">发布时间</th>
</tr></thead><tbody id="tbody"></tbody></table></div>
<div class="pg"><button class="btn" id="prev">上一页</button><span id="pgInfo"></span><button class="btn" id="next">下一页</button></div>
</div>

<div class="sub" style="margin-top:28px">数据：<code>deep_data.json</code> · 提取：<code>deep_data.py</code> · 仪表盘：<code>deep_viz.py</code> · 数据 CC0-1.0</div>
</div><div id="tt"></div>
<script id="DATA" type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('DATA').textContent);
const R=D.recs, BINS=D.fine_bins, LEVELS=['L1','L2','L3','L4','L5'];
const COL={worked:'var(--c7)',partly:'var(--c3)',failed:'var(--c8)',unsure:'var(--c6)'};
const LC=['var(--c1)','var(--c2)','var(--c3)','var(--c4)','var(--c5)'];
const CC=['var(--c1)','var(--c2)','var(--c3)','var(--c4)','var(--c5)','var(--c6)','var(--c7)','var(--c8)','#38bdf8','#fb923c'];
const OCS=['worked','partly','failed','unsure'];
const MAXP=Date.now()/1000;
document.getElementById('ts').textContent=new Date(D.generated*1000).toLocaleString('zh-CN');

const S={lv:new Set(),h:'',o:'',tp:'',time:'all',bin:'',q:'',exBatch:false,exExcerpt:false,exSyn:false,exUnsure:false,
         vmode:'both',sort:'s',dir:-1,page:0,day:'',passIds:null,fdrop:''};
const FRULES=[
 {k:'excerpt',name:'去节选片段',cat:'噪声',desc:'notes 以 Selected / Code excerpt 等开头',on:true,color:'var(--c8)',
  test:r=>r.f.includes('excerpt')},
 {k:'batch',name:'去批量模板',cat:'噪声',desc:'gek swarm / Complete the assignment / Ralph loop 等',on:true,color:'var(--c8)',
  test:r=>r.f.includes('batch')},
 {k:'synthetic',name:'去合成/未知模型',cat:'噪声',desc:'<synthetic> / mixed / 空模型',on:true,color:'var(--c8)',
  test:r=>r.f.includes('synthetic')},
 {k:'unsure',name:'去无明确结论',cat:'标注',desc:'outcome = unsure（未标注结论）',on:true,color:'var(--c3)',
  test:r=>r.o==='unsure'},
 {k:'failed',name:'去失败样本',cat:'标注',desc:'outcome = failed（失败轨迹有诊断价值，默认保留）',on:false,color:'var(--c3)',
  test:r=>r.o==='failed'},
 {k:'zero_tc',name:'去零工具调用',cat:'结构',desc:'toolCalls = 0（纯问答或中断残片）',on:true,color:'var(--c4)',
  test:r=>r.tc===0},
 {k:'too_long',name:'限长 ≤ 阈值',cat:'结构',desc:'估算 token 超过训练上下文预算',on:true,color:'var(--c4)',param:'maxTok',
  test:(r,p)=>est(r)>p.maxTok},
 {k:'short',name:'去 L1 超短残片',cat:'结构',desc:'steps ≤ 10，仅保留 L2–L5 完整任务',on:true,color:'var(--c4)',
  test:r=>r.s<=10}
];
const FS={maxTok:64000,view:'funnel'};
const est=r=>Math.round(r.ch/4);
const fmt=n=>n>=1e6?(n/1e6).toFixed(1)+'M':n>=1e3?(n/1e3).toFixed(1)+'k':''+n;
const fmtN=n=>n.toLocaleString('zh-CN');
const esc=s=>String(s||'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const dstr=t=>new Date(t*1000).toLocaleString('zh-CN',{month:'2-digit',day:'2-digit',hour:'2-digit'});
const dkey=t=>{const d=new Date(t*1000);return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');};
function tip(e,html){const tt=document.getElementById('tt');tt.innerHTML=html;tt.style.display='block';
  tt.style.left=Math.min(e.clientX+14,innerWidth-350)+'px';tt.style.top=Math.min(e.clientY+14,innerHeight-180)+'px';}
function untip(){document.getElementById('tt').style.display='none';}

// 初始化下拉
function fillSel(id,vals,all='全部'){const el=document.getElementById(id);
  el.innerHTML='<option value="">'+all+'</option>'+vals.map(v=>`<option value="${esc(v)}">${esc(v)}</option>`).join('');}
fillSel('fH',[...new Set(R.map(r=>r.h))].sort((a,b)=>a.localeCompare(b)));
fillSel('fO',['worked','partly','failed','unsure']);
fillSel('fT',[...new Set(R.map(r=>r.tp))].sort());
fillSel('fBin',BINS);
document.getElementById('lvBtns').innerHTML=LEVELS.map(l=>`<button class="btn lv" data-lv="${l}">${l}</button>`).join(' ');

function filtered(ignorePass){const q=S.q.trim().toLowerCase(),cut=MAXP-Number(S.time)*86400;
  return R.filter(r=>{
    if(!ignorePass&&S.passIds&&!S.passIds.has(r.id))return false;
    if(S.lv.size&&!S.lv.has(r.lv))return false;
    if(S.h&&r.h!==S.h)return false;
    if(S.o&&r.o!==S.o)return false;
    if(S.tp&&r.tp!==S.tp)return false;
    if(S.bin&&r.fb!==S.bin)return false;
    if(S.time!=='all'&&r.pub<cut)return false;
    if(S.day&&dkey(r.pub)!==S.day)return false;
    if(S.exBatch&&r.f.includes('batch'))return false;
    if(S.exExcerpt&&r.f.includes('excerpt'))return false;
    if(S.exSyn&&r.f.includes('synthetic'))return false;
    if(S.exUnsure&&r.o==='unsure')return false;
    if(q&&!(r.t.toLowerCase().includes(q)||r.n.toLowerCase().includes(q)||r.m.toLowerCase().includes(q)||r.id.includes(q)||r.h.toLowerCase().includes(q)))return false;
    return true;
  });
}
let F=[];

function stat(rs){const n=rs.length;if(!n)return{n:0};
  const ss=rs.map(r=>r.s).sort((a,b)=>a-b),tcs=rs.map(r=>r.tc).sort((a,b)=>a-b),toks=rs.map(est).sort((a,b)=>a-b);
  const oc={worked:0,partly:0,failed:0,unsure:0};rs.forEach(r=>oc[r.o]++);
  return{n,tok:toks.reduce((a,b)=>a+b,0),medS:ss[n>>1],medTC:tcs[n>>1],medTok:toks[n>>1],maxS:ss[n-1],oc,
    worked:oc.worked/n*100,decided:(oc.worked+oc.partly+oc.failed)/n*100};
}
function kpis(){const all=stat(F),clean=F.filter(r=>!r.f.some(x=>x!=='unsure'));
  document.getElementById('kpis').innerHTML=`
  <div class="card kpi"><div class="n">${fmtN(all.n)}</div><div class="t">当前筛选轨迹</div><div class="d">占全量 ${(all.n/R.length*100).toFixed(1)}% · ${fmt(all.tok)} 估算 token</div></div>
  <div class="card kpi"><div class="n">${all.medS||0} 步</div><div class="t">中位步数 / 工具调用</div><div class="d">${all.medTC||0} 次工具 · 中位 ${fmt(all.medTok||0)} token</div></div>
  <div class="card kpi"><div class="n">${all.worked.toFixed(1)}%</div><div class="t">worked 占比</div><div class="d">有结论 ${all.decided.toFixed(1)}% · unsure ${all.oc.unsure.toLocaleString()} 条</div></div>
  <div class="card kpi"><div class="n">${fmtN(clean.length)}</div><div class="t">无质量标记样本</div><div class="d">排除节选/批量/合成/unsure 后</div></div>`;
  document.getElementById('filterState').textContent=`${fmtN(all.n)} / ${fmtN(R.length)} 条`;}

// 图1 细桶
function cFine(){const g=BINS.map(b=>F.filter(r=>r.fb===b));const mxC=Math.max(1,...g.map(x=>x.length));
  const mxT=Math.max(1,...g.map(x=>x.reduce((a,r)=>a+est(r),0)));
  const mode=S.vmode, W=1260,H=250,pad={l:44,r:44,t:14,b:42},iw=W-pad.l-pad.r,ih=H-pad.t-pad.b,bw=iw/BINS.length;
  let s='';
  for(let v=0;v<=4;v++){const y=pad.t+ih-v/4*ih;s+=`<line x1="${pad.l}" y1="${y}" x2="${W-pad.r}" y2="${y}" stroke="var(--line)" stroke-width=".6"/>
    <text x="${pad.l-6}" y="${y+3}" text-anchor="end" class="ax">${fmt(Math.round(mxC*v/4))}</text>
    <text x="${W-pad.r+6}" y="${y+3}" class="ax">${fmt(Math.round(mxT*v/4))}</text>`;}
  g.forEach((rs,i)=>{const x=pad.l+i*bw, n=rs.length, tk=rs.reduce((a,r)=>a+est(r),0), st=stat(rs);
    const hc=n/mxC*ih, ht=tk/mxT*ih; const sel=S.bin===BINS[i];
    const bw1=(mode==='tok'?.72:bw*.36), bw2=(mode==='count'?.72:bw*.36);
    const x1=(mode==='both'?x+bw*.08:x+(bw-bw1)/2), x2=(mode==='both'?x+bw*.56:x+(bw-bw2)/2);
    const tipHtml=`<b>${BINS[i]} 步</b> · ${n} 条 (${(n/(F.length||1)*100).toFixed(1)}%)<br>估算 token ${fmt(tk)} (${(tk/(F.reduce((a,r)=>a+est(r),0)||1)*100).toFixed(1)}%)<br>中位工具调用 ${st.medTC||0} · worked ${st.worked.toFixed(1)}%<br>点击筛选此桶`;
    if(mode!=='tok')s+=`<rect class="bar" x="${x1}" y="${pad.t+ih-hc}" width="${bw1}" height="${Math.max(0,hc)}" rx="2" fill="var(--c1)" opacity="${sel?1:.82}" stroke="${sel?'var(--fg)':'none'}" stroke-width="1.2" data-bin="${BINS[i]}" data-tip='${esc(tipHtml)}'/>`;
    if(mode!=='count')s+=`<rect class="bar" x="${x2}" y="${pad.t+ih-ht}" width="${bw2}" height="${Math.max(0,ht)}" rx="2" fill="var(--c4)" opacity="${sel?1:.55}" stroke="${sel?'var(--fg)':'none'}" stroke-width="1.2" data-bin="${BINS[i]}" data-tip='${esc(tipHtml)}'/>`;
    s+=`<text x="${x+bw/2}" y="${H-pad.b+15}" text-anchor="middle" class="ax">${BINS[i]}</text>`;
    if(n>0)s+=`<text x="${x+bw/2}" y="${H-pad.b+29}" text-anchor="middle" class="ax">${fmt(n)}</text>`;
  });
  s+=`<text x="${pad.l-6}" y="10" text-anchor="end" class="ax">条数</text><text x="${W-pad.r+6}" y="10" class="ax">token</text>`;
  // 对齐的 worked 率折线
  const H2=86,ih2=H2-pad.t-26,pts=[];
  let s2=`<svg viewBox="0 0 ${W} ${H2}" class="chart" style="margin-top:6px">`;
  [0,50,100].forEach(v=>{const y=pad.t+ih2-v/100*ih2;s2+=`<line x1="${pad.l}" y1="${y}" x2="${W-pad.r}" y2="${y}" stroke="var(--line)" stroke-width=".5"/><text x="${pad.l-6}" y="${y+3}" text-anchor="end" class="ax">${v}%</text>`;});
  g.forEach((rs,i)=>{const st=stat(rs),v=rs.length?st.worked:0;pts.push([pad.l+i*bw+bw/2,pad.t+ih2-v/100*ih2,v,rs.length]);});
  if(pts.length>1)s2+=`<polyline fill="none" stroke="var(--c7)" stroke-width="2" points="${pts.map(p=>`${p[0]},${p[1]}`).join(' ')}"/>`;
  pts.forEach((p,i)=>{s2+=`<circle cx="${p[0]}" cy="${p[1]}" r="3" fill="var(--c7)" data-tip='${esc(`<b>${BINS[i]} 步</b><br>worked ${p[2].toFixed(1)}% · ${p[3]} 条`)}'/>`;});
  s2+=`<text x="${pad.l-6}" y="9" text-anchor="end" class="ax">worked</text></svg>`;
  document.getElementById('cFine').innerHTML=`<svg viewBox="0 0 ${W} ${H}" class="chart">${s}</svg>${s2}
    <div class="legend"><span class="lg"><i style="background:var(--c1)"></i>轨迹条数（左轴）</span><span class="lg"><i style="background:var(--c4)"></i>估算 token（右轴）</span><span class="lg"><i style="background:var(--c7)"></i>worked 率（下图）</span></div>`;
}
function cStack(pct){const W=620,H=290,pad={l:54,r:12,t:12,b:42},iw=W-pad.l-pad.r,ih=H-pad.t-pad.b,bw=iw/BINS.length;
  const mx=Math.max(1,...BINS.map(x=>F.filter(r=>r.fb===x).length));
  let s='';for(let v=0;v<=4;v++){const y=pad.t+ih-v/4*ih;s+=`<line x1="${pad.l}" y1="${y}" x2="${W-pad.r}" y2="${y}" stroke="var(--line)" stroke-width=".5"/>
    <text x="${pad.l-6}" y="${y+3}" text-anchor="end" class="ax">${pct?v*25+'%':fmt(Math.round(mx*v/4))}</text>`;}
  BINS.forEach((b,i)=>{const rs=F.filter(r=>r.fb===b),tot=rs.length||1;
    let y=pad.t+ih;const x=pad.l+i*bw+1;
    OCS.forEach(k=>{const n=rs.filter(r=>r.o===k).length,h=(pct?n/tot*ih:n/mx*ih);
      if(h>0){y-=h;s+=`<rect class="bar" x="${x}" y="${y}" width="${bw-2}" height="${h}" fill="${COL[k]}" data-bin="${b}" data-tip='${esc(`<b>${b} 步</b><br>${k}: ${n} 条 (${(n/tot*100).toFixed(1)}%)`)}'/>`;}});
    s+=`<text x="${x+bw/2}" y="${H-pad.b+15}" text-anchor="middle" class="ax">${b}</text>`;});
  s+=`<line x1="${pad.l}" y1="${pad.t+ih}" x2="${W-pad.r}" y2="${pad.t+ih}" stroke="var(--line)"/>`;
  return `<svg viewBox="0 0 ${W} ${H}" class="chart">${s}</svg>`;
}
function cCats(){const cats=D.cats,W=1260,H=230,pad={l:48,r:14,t:12,b:30},iw=W-pad.l-pad.r,ih=H-pad.t-pad.b,bw=iw/5;
  let s='';LEVELS.forEach((lv,i)=>{const rs=F.filter(r=>r.lv===lv),tot=rs.reduce((a,r)=>a+r.tc,0)||1;
    const counts=cats.map(c=>rs.reduce((a,r)=>a+(r.cats[c]||0),0));
    let x=pad.l+i*bw;
    cats.forEach((c,j)=>{const w=counts[j]/tot*bw;if(w>0){s+=`<rect class="bar" x="${x}" y="${pad.t}" width="${w}" height="${ih}" fill="${CC[j%CC.length]}" data-tip='${esc(`<b>${lv}</b> · ${c}<br>${counts[j].toLocaleString()} 次 (${(counts[j]/tot*100).toFixed(1)}%)<br>该层共 ${tot.toLocaleString()} 次工具调用`)}'/>`;x+=w;}});
    s+=`<text x="${pad.l+i*bw+bw/2}" y="${H-8}" text-anchor="middle" class="lbl">${lv} <tspan class="ax">(${fmt(tot)} 次)</tspan></text>`;});
  document.getElementById('cCats').innerHTML=`<svg viewBox="0 0 ${W} ${H}" class="chart">${s}</svg>`;
  document.getElementById('catLegend').innerHTML=cats.map((c,j)=>`<span class="lg"><i style="background:${CC[j%CC.length]}"></i>${c}</span>`).join('');
}
function cTime(){const days=[...new Set(F.map(r=>dkey(r.pub)))].sort();
  const W=1260,H=270,pad={l:52,r:48,t:16,b:40},iw=W-pad.l-pad.r,ih=H-pad.t-pad.b,bw=iw/Math.max(1,days.length);
  const cnt=days.map(d=>F.filter(r=>dkey(r.pub)===d));
  const mx=Math.max(1,...cnt.map(x=>x.length));let s='';
  for(let v=0;v<=4;v++){const y=pad.t+ih-v/4*ih;s+=`<line x1="${pad.l}" y1="${y}" x2="${W-pad.r}" y2="${y}" stroke="var(--line)" stroke-width=".6"/>
    <text x="${pad.l-6}" y="${y+3}" text-anchor="end" class="ax">${fmt(Math.round(mx*v/4))}</text>
    <text x="${W-pad.r+6}" y="${y+3}" class="ax">${v*25}%</text>`;}
  const pts=[];
  days.forEach((d,i)=>{const rs=cnt[i],tot=rs.length||1,x=pad.l+i*bw+1;let y=pad.t+ih;
    OCS.forEach(k=>{const n=rs.filter(r=>r.o===k).length,h=n/mx*ih;if(h>0){y-=h;
      s+=`<rect class="bar" x="${x}" y="${y}" width="${Math.max(2,bw-3)}" height="${h}" fill="${COL[k]}" data-day="${d}" data-tip='${esc(`<b>${d}</b> · 新增 ${rs.length} 条<br>${k}: ${n} (${(n/tot*100).toFixed(1)}%)<br>点击筛选该日`)}'/>`;}});
    const w=rs.filter(r=>r.o==='worked').length/tot*100;pts.push([x+bw/2,pad.t+ih-w/100*ih,w,rs.length]);
    s+=`<text x="${x+bw/2}" y="${H-pad.b+15}" text-anchor="middle" class="ax">${d.slice(5)}</text>`;
    if(rs.length)s+=`<text x="${x+bw/2}" y="${H-pad.b+28}" text-anchor="middle" class="ax">${fmt(rs.length)}</text>`;});
  if(pts.length>1)s+=`<polyline fill="none" stroke="var(--c5)" stroke-width="2" points="${pts.map(p=>`${p[0]},${p[1]}`).join(' ')}"/>`;
  pts.forEach(p=>{s+=`<circle cx="${p[0]}" cy="${p[1]}" r="3" fill="var(--c5)" data-tip='${esc(`${p[3]} 条 · worked ${p[2].toFixed(1)}%`)}'/>`;});
  document.getElementById('cTime').innerHTML=`<svg viewBox="0 0 ${W} ${H}" class="chart">${s}</svg>`;
}
function cTok(){const cuts=[0,1000,4000,8000,16000,32000,64000,128000,1e12],labs=['<1k','1-4k','4-8k','8-16k','16-32k','32-64k','64-128k','128k+'];
  const g=labs.map(()=>0);F.forEach(r=>{const t=est(r);for(let i=0;i<labs.length;i++)if(t>=cuts[i]&&t<cuts[i+1]){g[i]++;break;}});
  const mx=Math.max(1,...g),W=600,H=250,pad={l:44,r:12,t:12,b:44},iw=W-pad.l-pad.r,ih=H-pad.t-pad.b,bw=iw/labs.length;
  let s='';for(let v=0;v<=4;v++){const y=pad.t+ih-v/4*ih;s+=`<line x1="${pad.l}" y1="${y}" x2="${W-pad.r}" y2="${y}" stroke="var(--line)" stroke-width=".5"/>
    <text x="${pad.l-6}" y="${y+3}" text-anchor="end" class="ax">${fmt(Math.round(mx*v/4))}</text>`;}
  g.forEach((n,i)=>{const h=n/mx*ih,x=pad.l+i*bw+2;s+=`<rect class="bar" x="${x}" y="${pad.t+ih-h}" width="${bw-4}" height="${h}" rx="2" fill="var(--c2)" data-tip='${esc(`${labs[i]} token: ${n} 条 (${(n/(F.length||1)*100).toFixed(1)}%)`)}'/>`;
    s+=`<text x="${x+bw/2}" y="${H-pad.b+15}" text-anchor="middle" class="ax">${labs[i]}</text>`;if(n)s+=`<text x="${x+bw/2}" y="${H-pad.b+29}" text-anchor="middle" class="ax">${fmt(n)}</text>`;});
  document.getElementById('cTok').innerHTML=`<svg viewBox="0 0 ${W} ${H}" class="chart">${s}</svg>`;
  // 累计曲线
  const th=[1000,2000,4000,8000,16000,32000,64000,128000,256000,512000],cum=th.map(t=>F.filter(r=>est(r)<=t).length/(F.length||1)*100);
  const C=600,CH=250,p2={l:44,r:14,t:12,b:44},cw=C-p2.l-p2.r,ch=CH-p2.t-p2.b;
  let s2='';for(let v=0;v<=4;v++){const y=p2.t+ch-v/4*ch;s2+=`<line x1="${p2.l}" y1="${y}" x2="${C-p2.r}" y2="${y}" stroke="var(--line)" stroke-width=".5"/><text x="${p2.l-6}" y="${y+3}" text-anchor="end" class="ax">${v*25}%</text>`;}
  const px=t=>p2.l+(Math.log10(t)-3)/(Math.log10(512000)-3)*cw, py=v=>p2.t+ch-v/100*ch;
  s2+=`<polyline fill="none" stroke="var(--c3)" stroke-width="2" points="${th.map((t,i)=>`${px(t)},${py(cum[i])}`).join(' ')}"/>`;
  th.forEach((t,i)=>{s2+=`<circle cx="${px(t)}" cy="${py(cum[i])}" r="3" fill="var(--c3)" data-tip='${esc(`≤ ${fmt(t)} token: ${cum[i].toFixed(1)}% 的样本`)}'/>`;
    s2+=`<text x="${px(t)}" y="${CH-p2.b+15}" text-anchor="middle" class="ax">${fmt(t)}</text>`;});
  [8,32,64,128].forEach(k=>{const v=k*1000;if(v<=512000)s2+=`<line x1="${px(v)}" y1="${p2.t}" x2="${px(v)}" y2="${p2.t+ch}" stroke="var(--c5)" stroke-width="1" stroke-dasharray="3,3" opacity=".7"/><text x="${px(v)}" y="${p2.t+10}" text-anchor="middle" class="ax" fill="var(--c5)">${k}k</text>`;});
  document.getElementById('cCum').innerHTML=`<svg viewBox="0 0 ${C} ${CH}" class="chart">${s2}</svg>`;
}
function cModel(){const m={};F.forEach(r=>{if(!m[r.m])m[r.m]={n:0,s:0,w:0,tok:0};const x=m[r.m];x.n++;x.s+=r.s;x.w+=r.o==='worked'?1:0;x.tok+=est(r);});
  const top=Object.entries(m).filter(([,v])=>v.n>=15).sort((a,b)=>b[1].n-a[1].n).slice(0,20);
  const W=1260,H=340,pad={l:56,r:22,t:18,b:52},iw=W-pad.l-pad.r,ih=H-pad.t-pad.b;
  const sx=v=>pad.l+(Math.log10(Math.max(2,v))-Math.log10(2))/(Math.log10(3000)-Math.log10(2))*iw;
  const sy=v=>pad.t+ih-v/100*ih;
  let s='';for(let v=0;v<=100;v+=25){const y=sy(v);s+=`<line x1="${pad.l}" y1="${y}" x2="${W-pad.r}" y2="${y}" stroke="var(--line)" stroke-width=".6"/><text x="${pad.l-7}" y="${y+3}" text-anchor="end" class="ax">${v}%</text>`;}
  [2,10,50,200,1000,3000].forEach(v=>{const x=sx(v);s+=`<line x1="${x}" y1="${pad.t}" x2="${x}" y2="${pad.t+ih}" stroke="var(--line)" stroke-width=".6"/><text x="${x}" y="${H-pad.b+16}" text-anchor="middle" class="ax">${v}</text>`;});
  const mxN=Math.max(1,...top.map(([,v])=>v.n));
  top.forEach(([name,v],i)=>{const x=sx(v.s/v.n),y=sy(v.w/v.n*100),rad=4+Math.sqrt(v.n/mxN)*15;
    s+=`<circle class="bar" cx="${x}" cy="${y}" r="${rad}" fill="${LC[i%5]}" opacity=".62" stroke="var(--fg)" stroke-width=".6" data-tip='${esc(`<b>${name}</b><br>${v.n} 条 · 平均 ${(v.s/v.n).toFixed(0)} 步 · worked ${(v.w/v.n*100).toFixed(1)}%<br>估算 token ${fmt(v.tok)}`)}'/>`;
    if(rad>9)s+=`<text x="${x}" y="${y+3}" text-anchor="middle" style="font-size:9px;fill:var(--fg);pointer-events:none">${v.n}</text>`;});
  s+=`<text x="${pad.l+iw/2}" y="${H-8}" text-anchor="middle" class="ax">平均步数（对数）</text><text x="14" y="${pad.t+ih/2}" text-anchor="middle" class="ax" transform="rotate(-90 14 ${pad.t+ih/2})">worked 率</text>`;
  document.getElementById('cModel').innerHTML=`<svg viewBox="0 0 ${W} ${H}" class="chart">${s}</svg>`;
}
let FSTEPS=[];
function funnelCompute(base){
  const steps=[{label:'原始筛选集',rule:null,rs:base,dropped:[],dropN:0,dropTok:0,tok:base.reduce((a,r)=>a+est(r),0)}];
  let cur=base;
  FRULES.forEach(rule=>{
    if(!rule.on)return;
    const drop=cur.filter(r=>rule.test(r,FS));
    const next=cur.filter(r=>!rule.test(r,FS));
    steps.push({label:rule.name,rule,dropped:drop,rs:next,dropN:drop.length,
      dropTok:drop.reduce((a,r)=>a+est(r),0),tok:next.reduce((a,r)=>a+est(r),0)});
    cur=next;
  });
  return steps;
}
function cFunnelRules(base){
  const html=FRULES.map((rule,i)=>{
    const solo=base.filter(r=>rule.test(r,FS)).length;
    const st=FSTEPS.find(x=>x.rule===rule);
    const marg=st?st.dropN:0;
    const desc=rule.param?`${rule.desc}（当前 <span id="fMaxTokVal">${(FS.maxTok/1000).toFixed(0)}k</span>）`:rule.desc;
    return `<div class="rule ${rule.on?'':'off'}">
      <input type="checkbox" data-frule="${rule.k}" ${rule.on?'checked':''} style="margin-top:3px;accent-color:var(--c1)">
      <div class="rnum" style="background:${rule.color}">${i+1}</div>
      <div class="rbody"><div class="rtitle">${rule.name} <span class="tag">${rule.cat}</span></div>
        <div class="rdesc">${desc}</div>
        ${rule.param?`<input type="range" id="fMaxTok" min="16000" max="192000" step="16000" value="${FS.maxTok}" style="width:100%;margin-top:5px;accent-color:var(--c1)">`:''}
      </div>
      <div class="rmeta"><b>−${fmtN(marg)}</b><br>独立命中 ${fmtN(solo)}</div></div>`;}).join('');
  document.getElementById('fRules').innerHTML=`<div class="hint" style="margin:0 0 8px">规则开关 · 边际剔除 / 独立命中（含重叠）</div>${html}`;
}
function cFunnelChart(){
  const steps=FSTEPS, base=steps[0].rs.length||1, W=900, rowH=52, T=24, H=T+steps.length*rowH+12;
  if(FS.view==='funnel'){
    const cx=455,maxW=400,minW=44,barH=40;
    const wOf=n=>minW+(maxW-minW)*(n/base);
    let s=`<text x="8" y="13" class="ax">规则 / 阶段</text><text x="${cx}" y="13" text-anchor="middle" class="ax">剩余规模（宽度按真实比例，最小宽度保底）</text><text x="700" y="13" class="ax">本步剔除</text>`;
    steps.forEach((st,i)=>{
      const y=T+i*rowH, wPrev=i===0?wOf(st.rs.length):wOf(steps[i-1].rs.length), wCur=wOf(st.rs.length);
      const pct=st.rs.length/base*100;
      const fill=i===0?'color-mix(in srgb, var(--c1) 30%, transparent)':'color-mix(in srgb, var(--c1) 18%, transparent)';
      const stroke=i===0?'var(--c1)':'color-mix(in srgb, var(--c1) 55%, var(--border))';
      const d=`M ${cx-wPrev/2} ${y} L ${cx+wPrev/2} ${y} L ${cx+wCur/2} ${y+barH} L ${cx-wCur/2} ${y+barH} Z`;
      s+=`<path d="${d}" fill="${fill}" stroke="${stroke}" stroke-width="1" data-fdrop="${st.rule?st.rule.k:''}" class="bar" data-tip='${esc(`<b>${st.label}</b><br>剩余 ${fmtN(st.rs.length)} 条 (${pct.toFixed(1)}%) · ${fmt(st.tok)} token<br>本步剔除 ${fmtN(st.dropN)} 条 · ${fmt(st.dropTok)} token${st.rule?'<br>点击查看被剔除样本':''}`)}'/>`;
      s+=`<text x="8" y="${y+24}" class="lbl">${i===0?'<b>输入</b>':`<span style="color:${st.rule.color}">●</span> ${i}. ${st.label}`}</text>`;
      s+=`<text x="${cx}" y="${y+24}" text-anchor="middle" class="lbl" style="pointer-events:none">${fmtN(st.rs.length)} 条 · ${pct.toFixed(1)}% · ${fmt(st.tok)} tok</text>`;
      if(st.rule){
        const dPct=st.dropN/(steps[i-1].rs.length||1)*100;
        s+=`<text x="700" y="${y+17}" class="ax" style="fill:${st.rule.color}">−${fmtN(st.dropN)} 条 <tspan class="muted">(${dPct.toFixed(1)}% · ${fmt(st.dropTok)} tok)</tspan></text>`;
        s+=`<rect x="700" y="${y+24}" width="130" height="8" rx="3" fill="var(--card2)"/>`;
        s+=`<rect x="700" y="${y+24}" width="${(130*dPct/100).toFixed(1)}" height="8" rx="3" fill="${st.rule.color}"/>`;
        s+=`<text x="836" y="${y+31}" class="ax" style="fill:var(--c1);cursor:pointer" data-fdrop="${st.rule.k}">查看 ↗</text>`;
      }else{
        s+=`<text x="700" y="${y+24}" class="ax">基线 · 未剔除</text>`;
      }
    });
    document.getElementById('fChart').innerHTML=`<svg viewBox="0 0 ${W} ${H}" class="chart">${s}</svg>`;
  }else{
    const W2=900,H2=300,p={l:54,r:48,t:18,b:58},iw=W2-p.l-p.r,ih=H2-p.t-p.b;
    const items=steps.filter(x=>x.rule),mx=Math.max(1,...items.map(x=>x.dropN)),bw=iw/Math.max(1,items.length);
    let s='';for(let v=0;v<=4;v++){const y=p.t+ih-v/4*ih;
      s+=`<line x1="${p.l}" y1="${y}" x2="${W2-p.r}" y2="${y}" stroke="var(--line)" stroke-width=".6"/><text x="${p.l-6}" y="${y+3}" text-anchor="end" class="ax">${fmt(Math.round(mx*v/4))}</text><text x="${W2-p.r+6}" y="${y+3}" class="ax">${v*25}%</text>`;}
    const pts=[];
    items.forEach((st,i)=>{const x=p.l+i*bw+bw*.2,w=bw*.6,h=st.dropN/mx*ih,y=p.t+ih-h;
      s+=`<rect class="bar" x="${x}" y="${y}" width="${w}" height="${h}" rx="2" fill="${st.rule.color}" data-fdrop="${st.rule.k}" data-tip='${esc(`<b>${st.label}</b><br>剔除 ${fmtN(st.dropN)} 条 · ${fmt(st.dropTok)} token<br>剔除后剩余 ${fmtN(st.rs.length)} 条`)}'/>`;
      s+=`<text x="${x+w/2}" y="${y-4}" text-anchor="middle" class="ax">${fmtN(st.dropN)}</text>`;
      s+=`<text x="${x+w/2}" y="${p.t+ih+16}" text-anchor="middle" class="ax">${i+1}. ${st.label}</text>`;
      pts.push([x+w/2,p.t+ih-st.rs.length/base*ih,st.rs.length/base*100]);});
    if(pts.length>1)s+=`<polyline fill="none" stroke="var(--c1)" stroke-width="2" points="${pts.map(q=>`${q[0]},${q[1]}`).join(' ')}"/>`;
    pts.forEach(q=>{s+=`<circle cx="${q[0]}" cy="${q[1]}" r="3" fill="var(--c1)" data-tip='保留 ${q[2].toFixed(1)}%'/>`;});
    document.getElementById('fChart').innerHTML=`<svg viewBox="0 0 ${W2} ${H2}" class="chart">${s}</svg>
      <div class="legend"><span class="lg"><i style="background:var(--c1)"></i>累计保留率（右轴）</span><span class="muted">柱色对应规则类别：噪声 / 标注 / 结构</span></div>`;
  }
}
function cFunnelSummary(){
  const first=FSTEPS[0], last=FSTEPS[FSTEPS.length-1],base=first.rs.length||1;
  const lv=LEVELS.map(l=>[l,last.rs.filter(r=>r.lv===l).length]);
  const hs={};last.rs.forEach(r=>hs[r.h]=(hs[r.h]||0)+1);
  const top=Object.entries(hs).sort((a,b)=>b[1]-a[1]).slice(0,5);
  const w=last.rs.filter(r=>r.o==='worked').length/(last.rs.length||1)*100;
  document.getElementById('fSummary').innerHTML=`
    <div class="grid g4" style="margin-bottom:12px">
      <div class="card kpi"><div class="n">${fmtN(last.rs.length)}</div><div class="t">通过全部启用规则</div><div class="d">从 ${fmtN(first.rs.length)} 条中保留 ${(last.rs.length/base*100).toFixed(1)}%</div></div>
      <div class="card kpi"><div class="n">${fmt(last.tok)}</div><div class="t">剩余估算 token</div><div class="d">占原始 ${(last.tok/(first.tok||1)*100).toFixed(1)}%</div></div>
      <div class="card kpi"><div class="n">${w.toFixed(1)}%</div><div class="t">worked 占比</div><div class="d">干净集内结论更集中</div></div>
      <div class="card kpi"><div class="n">${FRULES.filter(r=>r.on).length} 条</div><div class="t">启用清洗规则</div><div class="d">最大长度 ${(FS.maxTok/1000).toFixed(0)}k token</div></div>
    </div>
    <div class="grid g2">
      <div><div class="hint" style="margin:0 0 6px">干净集层级构成</div>${lv.map(([l,n],i)=>`<div style="display:flex;align-items:center;gap:8px;margin:4px 0"><div style="width:34px;font-size:11.5px">${l}</div><div style="flex:1;height:11px;background:var(--card2);border-radius:4px;overflow:hidden"><div style="width:${(n/(last.rs.length||1)*100).toFixed(1)}%;height:100%;background:${LC[i]}"></div></div><div style="width:66px;text-align:right;font-size:11.5px;font-variant-numeric:tabular-nums">${fmtN(n)} <span class="muted">${(n/(last.rs.length||1)*100).toFixed(0)}%</span></div></div>`).join('')}</div>
      <div><div class="hint" style="margin:0 0 6px">干净集 Top 框架</div>${top.map(([h,n])=>`<div style="display:flex;align-items:center;gap:8px;margin:4px 0"><div style="width:110px;font-size:11.5px;overflow:hidden;text-overflow:ellipsis">${esc(h)}</div><div style="flex:1;height:11px;background:var(--card2);border-radius:4px;overflow:hidden"><div style="width:${(n/(last.rs.length||1)*100).toFixed(1)}%;height:100%;background:var(--c2)"></div></div><div style="width:46px;text-align:right;font-size:11.5px;font-variant-numeric:tabular-nums">${n}</div></div>`).join('')}</div>
    </div>`;
}
function cFunnel(){FSTEPS=funnelCompute(FU);cFunnelRules(FU);cFunnelChart();cFunnelSummary();}
let FU=[];
function renderTbl(){const q=S.sort;let arr=S.fdrop?FU.filter(r=>{const ru=FRULES.find(x=>x.k===S.fdrop);return ru?ru.test(r,FS):false;}):F.slice();
  arr.sort((a,b)=>{let va=a[q]??'',vb=b[q]??'';
    if(q==='est'){va=est(a);vb=est(b);}
    if(typeof va==='number'&&typeof vb==='number')return (va-vb)*S.dir;
    return String(va).localeCompare(String(vb),'zh-CN')*S.dir;});
  const ps=25, pages=Math.max(1,Math.ceil(arr.length/ps));S.page=Math.min(S.page,pages-1);
  const cut=arr.slice(S.page*ps,S.page*ps+ps);
  const fdName=S.fdrop?(FRULES.find(x=>x.k===S.fdrop)||{}).name:'';
  document.getElementById('tblInfo').innerHTML=S.fdrop?
    `正在查看被「${esc(fdName)}」剔除的 <b>${fmtN(arr.length)}</b> 条 · <a href="#" id="clrFdrop" style="color:var(--c1)">返回全部样本</a>`:
    `共 ${fmtN(arr.length)} 条 · 每页 ${ps} 条`;
  document.getElementById('pgInfo').textContent=`${S.page+1} / ${pages}`;
  document.getElementById('tbody').innerHTML=cut.length?cut.map(r=>{
    const tg=r.f.map(f=>`<span class="tag ${f==='unsure'?'':(f==='batch'||f==='excerpt'?'bad':'warn')}">${f}</span>`).join('');
    return `<tr class="row" data-id="${r.id}"><td style="max-width:340px;overflow:hidden;text-overflow:ellipsis" title="${esc(r.t)}">${esc(r.t||'(无标题)')} ${tg}</td>
      <td class="num">${r.fb}</td><td class="num">${r.s}</td><td class="num">${fmt(est(r))}</td><td class="num">${r.tc}</td>
      <td>${esc(r.h)}</td><td style="max-width:150px;overflow:hidden;text-overflow:ellipsis" title="${esc(r.m)}">${esc(r.m)}</td>
      <td><span style="color:${COL[r.o]}">${r.o}</span></td><td class="num">${dstr(r.pub)}</td></tr>
      <tr class="det" data-for="${r.id}" style="display:none"><td colspan="9"><div class="detail" id="d_${r.id}"></div></td></tr>`;}).join(''):'<tr><td colspan="9" class="empty">当前筛选条件下无样本</td></tr>';
}
function detail(id){const r=R.find(x=>x.id===id);if(!r)return;
  const cats=D.cats.map((c,i)=>[c,r.cats[c]||0]).filter(x=>x[1]>0).sort((a,b)=>b[1]-a[1]);
  const tot=r.tc||1;
  document.getElementById('d_'+id).innerHTML=`<h4>${esc(r.t||'(无标题)')} <a href="https://commontraces.org/item/${r.id}" target="_blank">↗ commontraces.org/item/${r.id}</a></h4>
    <div><b>ID</b> ${r.id} · <b>${r.lv} / ${r.fb} 步</b> · 估算 ${fmt(est(r))} token · ${r.ch.toLocaleString()} 字符 · ${r.msg} 消息 · ${r.ut} 用户轮次 · ${r.tc} 工具调用 · ${r.p} 图 · ${r.b/1024|0} KB</div>
    <div><b>框架</b> ${esc(r.h)} · <b>模型</b> ${esc(r.m)} · <b>结果</b> ${r.o} · <b>主题</b> ${esc(r.tp)} · <b>发布</b> ${new Date(r.pub*1000).toLocaleString('zh-CN')}</div>
    ${r.n?`<div style="margin-top:6px"><b>notes</b>: ${esc(r.n)}</div>`:''}
    <div style="margin-top:6px"><b>工具类别</b>: ${cats.map(([c,n])=>`${c} ${n} (${(n/tot*100).toFixed(0)}%)`).join(' · ')||'无工具调用'}</div>
    <div class="catbar">${cats.map(([c,n],i)=>`<div style="width:${n/tot*100}%;background:${CC[D.cats.indexOf(c)%CC.length]}"></div>`).join('')}</div>`;
}
function bind(){document.querySelectorAll('.lv').forEach(b=>b.onclick=()=>{const l=b.dataset.lv;
    if(S.lv.has(l))S.lv.delete(l);else S.lv.add(l);b.classList.toggle('on',S.lv.has(l));refresh();});
  ['fH:harness','fO:o','fT:tp','fBin:bin'].forEach(p=>{const [id,k]=p.split(':');
    document.getElementById(id).onchange=e=>{S[k]=e.target.value;refresh();};});
  document.getElementById('fTime').onchange=e=>{S.time=e.target.value;S.day='';refresh();};
  document.getElementById('fQ').oninput=e=>{S.q=e.target.value;refresh();};
  ['exBatch:exBatch','exExcerpt:exExcerpt','exSyn:exSyn','exUnsure:exUnsure'].forEach(p=>{const [id,k]=p.split(':');
    document.getElementById(id).onchange=e=>{S[k]=e.target.checked;refresh();};});
  document.getElementById('reset').onclick=()=>{S.lv.clear();Object.assign(S,{h:'',o:'',tp:'',time:'all',bin:'',q:'',exBatch:false,exExcerpt:false,exSyn:false,exUnsure:false,day:'',page:0,passIds:null,fdrop:''});
    document.querySelectorAll('.lv').forEach(b=>b.classList.remove('on'));
    ['fH','fO','fT','fBin'].forEach(id=>document.getElementById(id).value='');
    document.getElementById('fTime').value='all';document.getElementById('fQ').value='';
    ['exBatch','exExcerpt','exSyn','exUnsure'].forEach(id=>document.getElementById(id).checked=false);
    document.getElementById('fApply').classList.remove('on');document.getElementById('fApply').textContent='应用为全局筛选';refresh();};
  document.querySelectorAll('[data-vmode]').forEach(b=>b.onclick=()=>{document.querySelectorAll('[data-vmode]').forEach(x=>x.classList.remove('on'));
    b.classList.add('on');S.vmode=b.dataset.vmode;cFine();});
  document.querySelectorAll('th[data-k]').forEach(th=>th.onclick=()=>{const k=th.dataset.k;
    if(S.sort===k)S.dir*=-1;else{S.sort=k;S.dir=(k==='t'||k==='h'||k==='m'||k==='o')?1:-1;}renderTbl();});
  document.getElementById('prev').onclick=()=>{if(S.page>0){S.page--;renderTbl();}};
  document.getElementById('next').onclick=()=>{S.page++;renderTbl();};
  // 漏斗交互
  document.getElementById('fRules').addEventListener('change',e=>{
    const k=e.target.dataset.frule;if(k){const ru=FRULES.find(x=>x.k===k);if(ru)ru.on=e.target.checked;cFunnel();}
  });
  document.getElementById('fRules').addEventListener('input',e=>{
    if(e.target.id!=='fMaxTok')return;
    FS.maxTok=Number(e.target.value);FSTEPS=funnelCompute(FU);cFunnelChart();cFunnelSummary();
    const st=FSTEPS.find(x=>x.rule&&x.rule.k==='too_long');
    const val=document.getElementById('fMaxTokVal');if(val)val.textContent=(FS.maxTok/1000).toFixed(0)+'k';
    if(st){const meta=e.target.closest('.rule').querySelector('.rmeta');
      if(meta)meta.innerHTML=`<b>−${fmtN(st.dropN)}</b><br>独立命中 ${fmtN(FU.filter(r=>st.rule.test(r,FS)).length)}`;}
  });
  document.querySelectorAll('[data-fview]').forEach(b=>b.onclick=()=>{document.querySelectorAll('[data-fview]').forEach(x=>x.classList.remove('on'));
    b.classList.add('on');FS.view=b.dataset.fview;cFunnelChart();});
  document.getElementById('fApply').onclick=()=>{
    if(S.passIds){S.passIds=null;document.getElementById('fApply').classList.remove('on');document.getElementById('fApply').textContent='应用为全局筛选';}
    else{S.passIds=new Set((FSTEPS[FSTEPS.length-1]||{rs:[]}).rs.map(r=>r.id));
      document.getElementById('fApply').classList.add('on');document.getElementById('fApply').textContent='取消全局筛选';}
    refresh();};
  document.getElementById('fExport').onclick=()=>{
    const rs=(FSTEPS[FSTEPS.length-1]||{rs:[]}).rs;
    const txt=rs.map(r=>JSON.stringify({id:r.id,title:r.t,harness:r.h,model:r.m,outcome:r.o,steps:r.s,url:'https://commontraces.org/item/'+r.id,license:'CC0-1.0'})).join('\n')+'\n';
    const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([txt],{type:'application/x-ndjson'}));
    a.download='commontraces_clean_'+rs.length+'.jsonl';a.click();URL.revokeObjectURL(a.href);};
  document.addEventListener('click',e=>{
    if(e.target.id==='clrFdrop'){e.preventDefault();S.fdrop='';renderTbl();return;}
    const fd=e.target.closest('[data-fdrop]');if(fd&&fd.dataset.fdrop){S.fdrop=S.fdrop===fd.dataset.fdrop?'':fd.dataset.fdrop;renderTbl();
      if(S.fdrop)document.getElementById('tbody').closest('.card').scrollIntoView({behavior:'smooth',block:'start'});return;}
    const b=e.target.closest('[data-bin]');
    if(b){S.bin=S.bin===b.dataset.bin?'':b.dataset.bin;document.getElementById('fBin').value=S.bin;refresh();return;}
    const d=e.target.closest('[data-day]');if(d){S.day=S.day===d.dataset.day?'':d.dataset.day;refresh();return;}
    const tr=e.target.closest('tr.row');if(tr){const dd=tr.nextElementSibling,open=dd.style.display!=='none';
      dd.style.display=open?'none':'table-row';if(!open)detail(tr.dataset.id);return;}
    if(!e.target.closest('#tt'))untip();});
  document.addEventListener('mousemove',e=>{const t=e.target.closest('[data-tip]');if(t)tip(e,t.getAttribute('data-tip'));else untip();});
}
function refresh(){FU=filtered(true);F=filtered(false);S.page=0;kpis();cFine();document.getElementById('cStackPct').innerHTML=cStack(true);
  document.getElementById('cStackAbs').innerHTML=cStack(false);cCats();cTime();cTok();cModel();cFunnel();renderTbl();}
bind();refresh();
</script></body></html>'''

out = os.path.join(BASE, "deep_dashboard.html")
with open(out, "w", encoding="utf-8") as f:
    f.write(HTML.replace("__DATA__", data))
print("wrote", out, round(os.path.getsize(out) / 1e6, 2), "MB")
