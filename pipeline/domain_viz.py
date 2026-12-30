#!/usr/bin/env python3
"""学科科研 / 前沿工程 / 生产环境专题可视化。"""
import json

D = json.load(open("domain_scan.json", encoding="utf-8"))
DATA = json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

HTML = r"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>commontraces 学科科研与前沿工程专题</title>
<style>
:root{--bg:#0d1117;--p:#161b22;--p2:#1c2330;--l:#30363d;--t:#e6edf3;--m:#8b949e;--a:#58a6ff;--g:#3fb950;--o:#d29922;--r:#f85149;--c:#39c5cf;--pur:#bc8cff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--t);font:14px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC",sans-serif}
.wrap{max-width:1220px;margin:0 auto;padding:28px 20px 60px}h1{margin:0 0 6px;font-size:26px}h2{font-size:18px;margin:34px 0 12px;padding-left:10px;border-left:3px solid var(--a)}
.sub{color:var(--m);font-size:12px}a{color:var(--a);text-decoration:none}a:hover{text-decoration:underline}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(185px,1fr));gap:12px}
.kpi{background:var(--p);border:1px solid var(--l);border-radius:10px;padding:14px 16px}.kpi .k{color:var(--m);font-size:12px}.kpi .v{font-size:25px;font-weight:650;margin-top:3px}.kpi .d{color:var(--m);font-size:11px}
.panel{background:var(--p);border:1px solid var(--l);border-radius:10px;padding:16px 18px;margin-top:12px}
.gcards{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:12px;margin-top:12px}
.gcard{background:var(--p);border:1px solid var(--l);border-radius:10px;padding:16px 18px;cursor:pointer}.gcard:hover,.gcard.on{border-color:var(--a)}
.gcard .gt{font-size:16px;font-weight:650}.gcard .gn{font-size:24px;font-weight:650;margin:6px 0;color:var(--c)}
.bar{height:8px;background:var(--p2);border-radius:4px;overflow:hidden;margin:6px 0}.bar i{display:block;height:100%;background:linear-gradient(90deg,#1f6feb,#39c5cf)}
.mini{color:var(--m);font-size:12px}.btn{background:var(--p2);color:var(--t);border:1px solid var(--l);border-radius:6px;padding:5px 12px;cursor:pointer;font-size:12px}.btn.on{background:rgba(88,166,255,.2);border-color:var(--a);color:var(--a)}
.row{display:flex;align-items:center;gap:10px;margin:7px 0;font-size:12px}.rlab{width:210px;flex:none;text-align:right;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.rtrack{flex:1;height:18px;background:var(--p2);border-radius:4px;overflow:hidden}.rbar{height:100%;border-radius:4px}.rval{width:160px;flex:none;font-variant-numeric:tabular-nums}
select,input{background:var(--p2);color:var(--t);border:1px solid var(--l);border-radius:6px;padding:6px 10px;font-size:12px}
.ex{background:var(--p2);border:1px solid var(--l);border-radius:8px;padding:10px 12px;margin:8px 0;font-size:12px}
.ex .t{font-weight:650;font-size:13px}.ex .q{color:var(--m);margin:4px 0}.tag{font-size:10px;padding:1px 6px;border-radius:4px;margin-right:4px}.tag.ok{background:rgba(63,185,80,.18);color:var(--g)}.tag.bad{background:rgba(248,81,73,.18);color:var(--r)}.tag.o{background:rgba(210,153,34,.18);color:var(--o)}
table{width:100%;border-collapse:collapse;font-size:12px}th,td{padding:6px 8px;border-bottom:1px solid var(--l);text-align:left}th{color:var(--m)}td.num,th.num{text-align:right}
</style></head><body><div class="wrap">
<h1>学科科研 · 前沿工程 · 生产环境专题</h1>
<div class="sub" id="meta"></div>
<div class="kpis" id="kpis"></div>

<h2>1. 三大专题概览</h2>
<div class="gcards" id="gcards"></div>

<h2>2. 细分领域分布</h2>
<div class="panel">
  <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:8px">
    <button class="btn on" data-m="total">按总量</button><button class="btn" data-m="passed">按漏斗通过</button><button class="btn" data-m="pass_rate">按通过率</button>
    <span class="mini" id="hint"></span>
  </div>
  <div id="bars"></div>
</div>

<h2>3. 候选样本浏览器</h2>
<div class="panel">
  <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:10px">
    <select id="dom"></select>
    <button class="btn on" data-e="passed">漏斗通过</button><button class="btn" data-e="excluded">被漏斗剔除（待复核）</button>
    <input id="q" placeholder="按标题 / 首条用户消息过滤…" size="30">
  </div>
  <div id="exs"></div>
</div>

<h2>4. 与现有主题口径对比（漏斗通过集）</h2>
<div class="panel" id="cross"></div>
<div class="sub" style="margin-top:26px" id="method"></div>
</div>
<script id="DATA" type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('DATA').textContent);
const G3=['科研与学科','前沿工程','生产环境工程','gek 芯片批量（单独标记）'];
const COL={'科研与学科':'#bc8cff','前沿工程':'#39c5cf','生产环境工程':'#3fb950','gek 芯片批量（单独标记）':'#f85149'};
const fmt=n=>(n||0).toLocaleString('en-US');
const pct=(a,b)=>b?((a/b)*100).toFixed(1)+'%':'0.0%';
const esc=s=>String(s||'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let S={g:'ALL',m:'total',e:'passed',q:''};
document.getElementById('meta').textContent=`生成于 ${D.generated} · 全量本地轨迹 ${fmt(D.corpus)} 条 · 漏斗通过 ${fmt(D.funnel_passed)} 条`;
document.getElementById('method').textContent='方法：'+D.method;
function kpis(){
  const a=D.groups['合计（任一专题命中，可重叠）'], b=D.groups['无任何专题命中'];
  document.getElementById('kpis').innerHTML=[
    ['全量本地轨迹',fmt(D.corpus),'索引 '+fmt(D.index_rows)+' 条'],
    ['任一专题命中',fmt(a.total),'占全量 '+a.share_of_corpus+'%'],
    ['专题通过漏斗',fmt(a.passed),'占全部通过 '+a.share_of_passed+'%'],
    ['未命中专题',fmt(b.total),'其中通过 '+fmt(b.passed)+' 条']
  ].map(([k,v,d])=>`<div class="kpi"><div class="k">${k}</div><div class="v">${v}</div><div class="d">${d}</div></div>`).join('');
}
function gcards(){
  document.getElementById('gcards').innerHTML=G3.map(g=>{
    const v=D.groups[g];
    return `<div class="gcard ${S.g===g?'on':''}" data-g="${g}"><div class="gt">${g}</div>
    <div class="gn">${fmt(v.total)} <span class="mini">条 · 占全量 ${v.share_of_corpus}%</span></div>
    <div class="bar"><i style="width:${Math.min(100,v.share_of_corpus*2)}%;background:${COL[g]}"></i></div>
    <div class="mini">漏斗通过 <b style="color:var(--g)">${fmt(v.passed)}</b> (${v.pass_rate}%) · 占全部通过 ${v.share_of_passed}% · 中位 ${v.median_steps} 步</div>
    <div class="mini">主要框架：${(v.by_harness||[]).slice(0,3).map(x=>esc(x[0])+' '+x[1]).join(' / ')}</div></div>`;
  }).join('');
  document.querySelectorAll('.gcard').forEach(el=>el.onclick=()=>{S.g=S.g===el.dataset.g?'ALL':el.dataset.g;gcards();bars();fillDom();});
}
function bars(){
  let arr=Object.entries(D.domains).map(([k,v])=>[k,v]);
  if(S.g!=='ALL') arr=arr.filter(([k])=>k.startsWith(S.g+' / '));
  const key=S.m;
  const max=Math.max(1,...arr.map(([,v])=>v[key]||0));
  arr.sort((a,b)=>(b[1][key]||0)-(a[1][key]||0));
  document.getElementById('hint').textContent=`共 ${arr.length} 个细分领域 · 颜色按大类 · 点击某行下钻样本`;
  document.getElementById('bars').innerHTML=arr.map(([k,v])=>{
    const g=k.split(' / ')[0], w=Math.max(1.5,(v[key]||0)/max*100);
    const nat=(v.natural!==undefined&&v.natural!==v.total)?` · 非批量 ${fmt(v.natural)}`:'';
    const val=key==='pass_rate'?v.pass_rate+'%':fmt(v[key])+(key==='total'?' 条 · 通过 '+fmt(v.passed)+nat:' 条 · 占通过 '+v.share_of_passed+'%');
    return `<div class="row" data-dom="${esc(k)}" style="cursor:pointer"><div class="rlab" title="${esc(k)}">${esc(k.split(' / ')[1])}</div>
      <div class="rtrack"><div class="rbar" style="width:${w}%;background:${COL[g]}"></div></div><div class="rval">${val}</div></div>`;
  }).join('');
  document.querySelectorAll('.row[data-dom]').forEach(el=>el.onclick=()=>{document.getElementById('dom').value=el.dataset.dom;S.e='passed';document.querySelectorAll('[data-e]').forEach(b=>b.classList.toggle('on',b.dataset.e==='passed'));exs();document.getElementById('exs').scrollIntoView({behavior:'smooth'});});
}
function fillDom(){
  const sel=document.getElementById('dom');
  let arr=Object.keys(D.domains);
  if(S.g!=='ALL') arr=arr.filter(k=>k.startsWith(S.g+' / '));
  const prev=sel.value;
  sel.innerHTML=arr.map(k=>`<option value="${esc(k)}">${esc(k)}</option>`).join('');
  if(arr.includes(prev)) sel.value=prev;
  exs();
}
function exs(){
  const k=document.getElementById('dom').value, v=D.domains[k];
  if(!v){document.getElementById('exs').innerHTML='';return;}
  const q=S.q.trim().toLowerCase();
  const list=(v.examples&&v.examples[S.e])||[];
  const hits=list.filter(x=>!q||(x.title+' '+x.first_user).toLowerCase().includes(q));
  document.getElementById('exs').innerHTML=hits.length?hits.map(x=>{
    const fl=(x.flags||[]).map(t=>`<span class="tag o">${esc(t)}</span>`).join('');
    return `<div class="ex"><div class="t"><a href="${esc(x.url)}" target="_blank">${esc(x.title||x.id)}</a></div>
      <div class="q">${esc(x.first_user)}</div>
      <span class="tag ${S.e==='passed'?'ok':'bad'}">${S.e==='passed'?'漏斗通过':'漏斗剔除'}</span>${fl}
      <span class="mini">${esc(x.harness)} · ${esc(x.outcome)} · ${x.steps} 步 · ${fmt(x.est)} tok · ${esc(x.level)} · <a href="${esc(x.url)}" target="_blank">原始轨迹</a></span></div>`;
  }).join(''):'<div class="mini">无匹配样例</div>';
}
function cross(){
  const arr=D.existing_topics_in_passed||[];
  document.getElementById('cross').innerHTML='<div class="mini" style="margin-bottom:8px">现有 13 类主题（quality_rules.py）在漏斗通过集中的分布，偏通用软件工程，未单列学科与前沿工程。</div>'+
    '<table><thead><tr><th>现有主题</th><th class="num">通过条数</th><th class="num">占通过集</th></tr></thead><tbody>'+
    arr.map(([k,n])=>`<tr><td>${esc(k)}</td><td class="num">${fmt(n)}</td><td class="num">${pct(n,D.funnel_passed)}</td></tr>`).join('')+'</tbody></table>';
}
document.querySelectorAll('[data-m]').forEach(b=>b.onclick=()=>{S.m=b.dataset.m;document.querySelectorAll('[data-m]').forEach(x=>x.classList.toggle('on',x===b));bars();});
document.querySelectorAll('[data-e]').forEach(b=>b.onclick=()=>{S.e=b.dataset.e;document.querySelectorAll('[data-e]').forEach(x=>x.classList.toggle('on',x===b));exs();});
document.getElementById('q').oninput=e=>{S.q=e.target.value;exs();};
document.getElementById('dom').onchange=exs;
kpis();gcards();bars();fillDom();cross();
</script></body></html>"""

open("domain_dashboard.html", "w", encoding="utf-8").write(HTML.replace("__DATA__", DATA))
print("wrote domain_dashboard.html")
