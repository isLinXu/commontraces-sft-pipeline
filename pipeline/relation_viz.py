#!/usr/bin/env python3
"""生成「关系与微观轨迹」可视化 relation_dashboard.html（自包含，无外部依赖）。"""
import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
data = open(os.path.join(BASE, "relation_data.json"), encoding="utf-8").read()
data = data.replace("</", "<\\/")

HTML = r'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>commontraces · 关系与微观轨迹</title><style>
:root{--bg:#0f1115;--card:#181b22;--card2:#202530;--fg:#e8eaf0;--muted:#9aa3b2;--line:#2c323e;
--c1:#4f8cff;--c2:#2ec4b6;--c3:#f59e0b;--c4:#a78bfa;--c5:#f472b6;--c6:#64748b;--c7:#22c55e;--c8:#ef4444;
--shadow:0 4px 20px rgba(0,0,0,.25)}
@media(prefers-color-scheme:light){:root{--bg:#f6f7f9;--card:#fff;--card2:#f0f2f6;--fg:#171b23;--muted:#606a7a;--line:#e2e6ed;--shadow:0 4px 20px rgba(0,0,0,.06)}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:13.5px/1.55 -apple-system,BlinkMacSystemFont,"PingFang SC","Segoe UI",sans-serif}
.wrap{max-width:1380px;margin:0 auto;padding:28px 22px 90px}h1{font-size:25px;font-weight:650;margin:0 0 4px;letter-spacing:-.3px}
h2{font-size:15.5px;font-weight:600;margin:28px 0 11px;padding-left:10px;border-left:3px solid var(--c1)}
h3{font-size:13px;font-weight:600;margin:0 0 9px}.sub,.muted{color:var(--muted)}.sub{font-size:12.5px;margin-bottom:18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:15px 17px}
.grid{display:grid;gap:13px}.g2{grid-template-columns:repeat(2,1fr)}.g4{grid-template-columns:repeat(4,1fr)}.g21{grid-template-columns:1.55fr 1fr}
@media(max-width:980px){.g2,.g4,.g21{grid-template-columns:1fr}}
.kpi .n{font-size:23px;font-weight:650;font-variant-numeric:tabular-nums}.kpi .t{color:var(--muted);font-size:11.5px}.kpi .d{color:var(--c2);font-size:11px;margin-top:3px}
.filters{position:sticky;top:0;z-index:20;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px;margin-bottom:18px;box-shadow:var(--shadow)}
.frow{display:flex;flex-wrap:wrap;gap:9px;align-items:center}.frow+.frow{margin-top:9px;padding-top:9px;border-top:1px solid var(--line)}
.fgroup{display:flex;align-items:center;gap:6px;font-size:12px;color:var(--muted)}
select,input[type=text]{background:var(--card2);color:var(--fg);border:1px solid var(--line);border-radius:7px;padding:5px 9px;font:12.5px inherit;outline:none}
select:focus{border-color:var(--c1)}
.btn{background:var(--card2);color:var(--fg);border:1px solid var(--line);border-radius:7px;padding:4px 9px;font:12px inherit;cursor:pointer;transition:.15s}
.btn:hover{border-color:var(--c1)}.btn.on{background:var(--c1);color:#fff;border-color:var(--c1)}
.chk{display:inline-flex;align-items:center;gap:4px;font-size:12px;color:var(--muted);cursor:pointer;user-select:none}.chk input{accent-color:var(--c1)}
.chart{width:100%;display:block}.ax{fill:var(--muted);font-size:10px}.lbl{fill:var(--fg);font-size:11px}
.hint{font-size:11.5px;color:var(--muted);margin:8px 0 0}
legend,.legend{display:flex;flex-wrap:wrap;gap:11px;font-size:11.5px;color:var(--muted);margin-top:8px}
.lg{display:inline-flex;align-items:center;gap:5px}.lg i{width:9px;height:9px;border-radius:2px;display:inline-block}
table{width:100%;border-collapse:collapse;font-size:12px}th,td{padding:7px 8px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}
th{color:var(--muted);font-weight:500;font-size:11px;cursor:pointer;user-select:none}th:hover{color:var(--fg)}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
.tblwrap{max-height:560px;overflow:auto;border:1px solid var(--line);border-radius:9px}tr.row{cursor:pointer}tr.row:hover{background:var(--card2)}
.bar{display:inline-block;height:8px;border-radius:4px;vertical-align:middle}
.pill{display:inline-flex;align-items:center;gap:4px;font-size:10.5px;padding:1px 6px;border-radius:5px;background:var(--card2);color:var(--fg);margin:1px 2px 1px 0}
#tt{position:fixed;z-index:99;pointer-events:none;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px 10px;font-size:11.5px;box-shadow:var(--shadow);max-width:330px;display:none;line-height:1.6}
.motifrow{display:flex;align-items:center;gap:8px;margin:5px 0;font-size:11.5px}
.motifbar{height:9px;border-radius:5px;background:var(--c1);opacity:.8}
.cols{display:flex;flex-wrap:wrap;gap:3px;min-width:180px}
.timeline{background:var(--card2);border-radius:9px;padding:10px 12px;margin-top:10px}
.snip{background:var(--card2);border:1px solid var(--line);border-radius:8px;padding:9px 11px;font-size:11.5px;color:var(--muted);white-space:pre-wrap;word-break:break-word;max-height:110px;overflow:auto;margin-top:8px}
.tag{display:inline-block;font-size:10.5px;padding:1px 6px;border-radius:5px;background:var(--card2);color:var(--muted);margin-right:3px}
.tag.bad{background:color-mix(in srgb,var(--c8) 18%,transparent);color:var(--c8)}
.tag.ok{background:color-mix(in srgb,var(--c7) 18%,transparent);color:var(--c7)}
</style></head><body><div class="wrap">
<h1>commontraces · 关系与微观轨迹</h1>
<div class="sub">桑基流转 · 工具调用转移矩阵 · 工作流模式 · 模型多维画像 · 队列演化 · 单条轨迹显微镜 · 数据截至 <span id="ts"></span></div>

<div class="filters">
<div class="frow">
<div class="fgroup">难度 <span id="lvBtns"></span></div>
<div class="fgroup">框架 <select id="fH"></select></div>
<div class="fgroup">结果 <select id="fO"></select></div>
<div class="fgroup">模型 <select id="fM"></select></div>
<div class="fgroup">时间 <select id="fTime"><option value="all">全部</option><option value="1">近 24 小时</option><option value="3">近 3 天</option><option value="7">近 7 天</option></select></div>
</div>
<div class="frow">
<div class="fgroup">排除 <label class="chk"><input type="checkbox" id="exBatch">批量模板</label>
<label class="chk"><input type="checkbox" id="exExcerpt">节选</label>
<label class="chk"><input type="checkbox" id="exSyn">合成模型</label>
<label class="chk"><input type="checkbox" id="exUnsure">unsure</label></div>
<span id="dayChip"></span>
<button class="btn" id="reset">重置筛选</button>
<span class="muted" id="fState" style="margin-left:auto;font-size:12px"></span>
</div>
</div>

<div class="grid g4" id="kpis"></div>

<h2>1. 桑基流转：框架 → 难度层 → 结果 → 质量漏斗</h2>
<div class="card"><div id="cSankey"></div>
<div class="hint">带宽按真实轨迹条数成比例；悬停查看具体流量。质量漏斗「通过」= 默认 7 条清洗规则全部通过（不含 failed 剔除）。</div></div>

<h2>2. 工具类别转移矩阵</h2>
<div class="card" style="margin-bottom:13px">
<div style="display:flex;align-items:center;gap:8px;margin-bottom:8px"><h3>相邻工具调用的类型转移（行 → 列）</h3>
<button class="btn on" id="mAbs">绝对次数</button><button class="btn" id="mPct">行归一化 %</button>
<span class="muted" style="margin-left:auto;font-size:11.5px">对角线高 = 连续同类调用；非对角强链 = 阶段切换</span></div>
<div id="cTrans"></div></div>

<div class="grid g2">
<div class="card"><h3>高频 2-gram 工作流阶段</h3><div id="cMotif2"></div>
<div class="hint">先将连续同类工具调用压缩为一个「阶段」，再统计相邻阶段对。</div></div>
<div class="card"><h3>高频 3-gram 工作流模式</h3><div id="cMotif3"></div>
<div class="hint">三段式典型工作流，如「命令执行 → 文件读取 → 文件编辑」。</div></div>
</div>

<h2>3. 模型多维画像（全量 Top 20）</h2>
<div class="card"><div class="tblwrap"><table id="tModels"></table></div>
<div class="hint">点击模型行可把该模型设为全局筛选；通过率 = 默认漏斗通过比例，工具多样性 = 使用过的工具类别数（共 9 类）。</div></div>

<h2>4. 按天队列演化</h2>
<div class="card"><div id="cCohort"></div>
<div class="hint">柱形 = 当日新增按难度层堆叠；折线 = 漏斗通过率与批量模板占比（右轴）。点击某天可筛选该日样本。</div></div>

<h2>5. 轨迹显微镜：单条会话的工具序列</h2>
<div class="card">
<div style="display:flex;flex-wrap:wrap;gap:9px;align-items:center">
<div class="fgroup">抽样轨迹 <select id="fIns" style="min-width:420px"></select></div>
<span class="muted" id="insMeta" style="margin-left:auto;font-size:11.5px"></span>
</div>
<div id="insBody"></div>
</div>

</div><div id="tt"></div>
<script id="DATA" type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('DATA').textContent);
const CATS=D.cats, LV=['L1 轻量','L2 常规','L3 中等','L4 复杂','L5 极复杂'], OC=D.outcomes;
const LC=['#4f8cff','#2ec4b6','#f59e0b','#a78bfa','#f472b6'];
const CC=['#4f8cff','#2ec4b6','#f59e0b','#a78bfa','#f472b6','#f472b6','#22c55e','#f59e0b','#64748b'];
const OCC={worked:'#22c55e',partly:'#f59e0b',failed:'#ef4444',unsure:'#64748b'};
const S={lv:new Set(),h:'',o:'',m:'',time:'all',day:'',ex:{batch:false,excerpt:false,synthetic:false,unsure:false},vmode:'abs',insId:''};
const fmtN=n=>Number(n||0).toLocaleString('zh-CN');
const fmt=n=>n>=1e6?(n/1e6).toFixed(1)+'M':n>=1e3?(n/1e3).toFixed(1)+'k':''+n;
const esc=s=>String(s||'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const tip=(e,html)=>{const t=document.getElementById('tt');t.innerHTML=html;t.style.display='block';
  t.style.left=Math.min(e.clientX+14,innerWidth-350)+'px';t.style.top=Math.min(e.clientY+14,innerHeight-160)+'px';};
const untip=()=>{document.getElementById('tt').style.display='none';};
document.getElementById('ts').textContent=new Date(D.generated*1000).toLocaleString('zh-CN');

function bitOf(){let m=0;if(S.ex.excerpt)m|=1;if(S.ex.batch)m|=2;if(S.ex.synthetic)m|=4;if(S.ex.unsure)m|=8;return m;}
function filtered(ignoreTime){
  const cut=(parseFloat(D.generated)-Number(S.time)*86400),mask=bitOf();
  const out=[];
  D.flow.forEach((f,i)=>{
    if(S.lv.size&&!S.lv.has(f[1]))return;
    if(S.h!==''&&f[0]!==Number(S.h))return;
    if(S.o!==''&&f[2]!==Number(S.o))return;
    if(S.m!==''&&f[6]!==Number(S.m))return;
    if(f[5]&mask)return;
    if(!ignoreTime){
      if(S.day!==''&&f[4]!==Number(S.day))return;
      if(S.time!=='all'&&cut&&D.days[f[4]]&&(D.days[f[4]]+'').length===10){
        const ts=Date.parse(D.days[f[4]]+'T00:00:00+08:00')/1000;
        if(ts<cut)return;
      }
    }
    out.push(i);
  });
  return out;
}
function kpis(idx){
  const n=idx.length,pass=idx.filter(i=>D.flow[i][3]===1).length;
  const tc=idx.reduce((a,i)=>a+D.seq[i].reduce((b,r)=>b+r[1],0),0);
  const tok=idx.reduce((a,i)=>a+D.flow[i][8],0);
  document.getElementById('kpis').innerHTML=[
    [fmtN(n),'当前筛选轨迹','占全量 '+(n/D.total*100).toFixed(1)+'%'],
    [fmtN(pass),'漏斗通过',(n?pass/n*100:0).toFixed(1)+'% 通过率'],
    [fmt(tc),'工具调用总数','平均每条约 '+(n?Math.round(tc/n):0)+' 次'],
    [fmt(tok)+' tok','估算文本量','中位 '+(n?fmt(idx.map(i=>D.flow[i][8]).sort((a,b)=>a-b)[n>>1]):0)]
  ].map(([a,b,c])=>`<div class="card kpi"><div class="n">${a}</div><div class="t">${b}</div><div class="d">${c}</div></div>`).join('');
}
function sankey(idx){
  const W=1260,H=560,xs=[30,360,690,1020],nw=16,gap=10;
  const cols=[
    D.h_names.map((h,i)=>({id:'h'+i,label:h,v:0})),
    LV.map((l,i)=>({id:'l'+i,label:l,v:0})),
    OC.map((o,i)=>({id:'o'+i,label:o,v:0})),
    [{id:'q1',label:'漏斗通过',v:0},{id:'q0',label:'漏斗剔除',v:0}]
  ];
  const links={};
  idx.forEach(i=>{
    const f=D.flow[i];
    const path=['h'+f[0],'l'+f[1],'o'+f[2],f[3]?'q1':'q0'];
    for(let k=0;k<3;k++){
      const key=path[k]+'>'+path[k+1];links[key]=(links[key]||0)+1;
    }
    cols[0][f[0]].v++;cols[1][f[1]].v++;cols[2][f[2]].v++;cols[3][f[3]?0:1].v++;
  });
  let s='<svg viewBox="0 0 '+W+' '+H+'" class="chart">';
  const pos={};
  cols.forEach((col,ci)=>{
    const tot=col.reduce((a,n)=>a+n.v,0)||1;
    const scale=(H-70-gap*Math.max(0,col.length-1))/tot;
    let y=35;
    col.forEach(n=>{
      const h=Math.max(1,n.v*scale);
      pos[n.id]={id:n.id,x:xs[ci],y:y,h:h,v:n.v,ci:ci,label:n.label};
      const colr=ci===0?'#4f8cff':ci===1?LC[+n.id.slice(1)]||'#4f8cff':ci===2?(OCC[n.label]||'#64748b'):(n.id==='q1'?'#22c55e':'#ef4444');
      s+=`<rect x="${xs[ci]}" y="${y.toFixed(1)}" width="${nw}" height="${h.toFixed(1)}" rx="3" fill="${colr}" opacity=".92" data-tip="${esc(n.label)}：${fmtN(n.v)} 条 (${(n.v/(idx.length||1)*100).toFixed(1)}%)"/>`;
      const anchor=ci===3?'start':'end', tx=ci===3?xs[ci]+nw+7:xs[ci]-7;
      s+=`<text x="${tx}" y="${(y+h/2+3.5).toFixed(1)}" text-anchor="${anchor}" class="lbl">${esc(n.label)} <tspan class="ax">${fmtN(n.v)}</tspan></text>`;
      y+=h+gap;
    });
  });
  const off={};
  Object.keys(links).forEach(k=>{
    const [a,b]=k.split('>'),pa=pos[a],pb=pos[b];if(!pa||!pb)return;
    const v=links[k];
    const oa=off[a]||0, ob=off[b]||0;
    const sa=pa.y+oa, sb=pb.y+ob;
    const ha=v/Math.max(1,pa.v)*pa.h, hb=v/Math.max(1,pb.v)*pb.h;
    const x1=pa.x+nw,x2=pb.x,mx=(x1+x2)/2;
    const colr=pa.ci===0?'#4f8cff':pa.ci===1?(LC[+pa.id.slice(1)]||'#4f8cff'):(OCC[pa.label]||'#64748b');
    s+=`<path d="M${x1},${sa.toFixed(1)} C${mx},${sa.toFixed(1)} ${mx},${sb.toFixed(1)} ${x2},${sb.toFixed(1)} L${x2},${(sb+hb).toFixed(1)} C${mx},${(sb+hb).toFixed(1)} ${mx},${(sa+ha).toFixed(1)} ${x1},${(sa+ha).toFixed(1)} Z"
      fill="${colr}" opacity=".22" data-tip="${esc(pa.label)} → ${esc(pb.label)}：${fmtN(v)} 条 (${(v/(idx.length||1)*100).toFixed(1)}%)"/>`;
    off[a]=oa+ha;off[b]=ob+hb;
  });
  s+='</svg>';
  document.getElementById('cSankey').innerHTML=s;
}
function trans(idx){
  const K=CATS.length,mat=Array.from({length:K},()=>Array(K).fill(0));
  idx.forEach(i=>{const q=D.seq[i];for(let j=0;j<q.length-1;j++)mat[q[j][0]][q[j+1][0]]+=1;});
  const rowmax=mat.map(r=>Math.max(1,...r)),tot=Math.max(1,...mat.flat());
  const L=150,C=66,H=K*C+34,W=L+K*C+18;
  let s='<svg viewBox="0 0 '+W+' '+H+'" class="chart" style="max-width:860px">';
  for(let j=0;j<K;j++)s+=`<text x="${L+j*C+C/2}" y="18" text-anchor="middle" class="ax">${esc(CATS[j])}</text>`;
  for(let i=0;i<K;i++){
    s+=`<text x="${L-8}" y="${34+i*C+C/2+3}" text-anchor="end" class="lbl">${esc(CATS[i])}</text>`;
    for(let j=0;j<K;j++){
      const v=mat[i][j],pct=v/rowmax[i],isPct=S.vmode==='pct';
      const a=isPct?(v?0.12+pct*0.82:0.04):(v?0.08+Math.sqrt(v/tot)*0.88:0.04);
      const fill=v?(isPct?CC[i]:CC[i]):'var(--card2)';
      s+=`<rect x="${L+j*C+2}" y="${34+i*C+2}" width="${C-4}" height="${C-4}" rx="5" fill="${fill}" opacity="${a.toFixed(2)}" data-tip="${esc(CATS[i])} → ${esc(CATS[j])}：${fmtN(v)} 次 (占本行 ${(v/Math.max(1,mat[i].reduce((a,b)=>a+b,0))*100).toFixed(1)}%)"/>`;
      if(v>0)s+=`<text x="${L+j*C+C/2}" y="${34+i*C+C/2+3.5}" text-anchor="middle" class="ax" style="fill:var(--fg)">${isPct?(v/Math.max(1,mat[i].reduce((a,b)=>a+b,0))*100).toFixed(0)+'%':fmt(v)}</text>`;
    }
  }
  s+='</svg>';
  document.getElementById('cTrans').innerHTML=s;
}
function motifs(idx,n,el){
  const c=new Map();
  idx.forEach(i=>{
    const comp=D.seq[i].map(r=>r[0]);
    for(let j=0;j<=comp.length-n;j++){
      const k=comp.slice(j,j+n).join(',');c.set(k,(c.get(k)||0)+1);
    }
  });
  const arr=[...c.entries()].sort((a,b)=>b[1]-a[1]).slice(0,12);
  const mx=arr.length?arr[0][1]:1;
  document.getElementById(el).innerHTML=arr.map(([k,v])=>{
    const ids=k.split(',').map(Number);
    const pills=ids.map(id=>`<span class="pill"><i style="width:7px;height:7px;border-radius:2px;display:inline-block;background:${CC[id]}"></i>${esc(CATS[id])}</span>`).join('<span class="muted">→</span>');
    return `<div class="motifrow"><div class="cols" style="flex:1">${pills}</div><div class="motifbar" style="width:${Math.max(6,v/mx*115)}px"></div><span class="muted" style="width:52px;text-align:right">${fmtN(v)}</span></div>`;
  }).join('')||'<div class="muted">当前筛选无数据</div>';
}
function models(){
  const rows=D.models.slice().sort((a,b)=>b.n-a.n);
  let s='<thead><tr><th>模型</th><th class="num">条数</th><th>难度层构成</th><th class="num">中位步数</th><th class="num">中位 token</th><th class="num">worked</th><th class="num">有结论</th><th class="num">漏斗通过</th><th class="num">工具多样性</th></tr></thead><tbody>';
  rows.forEach(r=>{
    const tot=r.n||1;
    const bars=LV.map((l,i)=>{const v=r.lv[l.slice(0,2)]||0;return v?`<span title="${l}:${v}" style="display:inline-block;height:10px;width:${(v/tot*100).toFixed(1)}%;background:${LC[i]};margin-right:1px"></span>`:'';}).join('');
    s+=`<tr class="row" data-model="${esc(r.m)}"><td>${esc(r.m)}</td><td class="num">${fmtN(r.n)}</td><td style="min-width:140px">${bars}</td>
    <td class="num">${r.med_s}</td><td class="num">${fmt(r.med_tok)}</td><td class="num">${r.worked}%</td><td class="num">${r.decided}%</td><td class="num">${r.pass_rate}%</td><td class="num">${r.cat_div}/9</td></tr>`;
  });
  document.getElementById('tModels').innerHTML=s+'</tbody>';
}
function cohorts(idx){
  const days=D.days,W=1260,H=300,pad={l:48,r:52,t:18,b:52},iw=W-pad.l-pad.r,ih=H-pad.t-pad.b;
  const bw=iw/Math.max(1,days.length);
  const byDay=days.map(()=>({n:0,lv:[0,0,0,0,0],pass:0,batch:0}));
  idx.forEach(i=>{const f=D.flow[i],d=byDay[f[4]];if(!d)return;d.n++;d.lv[f[1]]++;d.pass+=f[3];d.batch+=(f[5]&2)?1:0;});
  const mx=Math.max(1,...byDay.map(d=>d.n));
  let s=`<svg viewBox="0 0 ${W} ${H}" class="chart">`;
  for(let v=0;v<=4;v++){const y=pad.t+ih-v/4*ih;s+=`<line x1="${pad.l}" y1="${y}" x2="${W-pad.r}" y2="${y}" stroke="var(--line)" stroke-width=".5"/><text x="${pad.l-6}" y="${y+3}" text-anchor="end" class="ax">${fmt(Math.round(mx*v/4))}</text>`;}
  let ptsP=[],ptsB=[];
  byDay.forEach((d,i)=>{
    const x=pad.l+i*bw;let y=pad.t+ih;
    d.lv.forEach((v,k)=>{const h=v/mx*ih;y-=h;s+=`<rect x="${x+1}" y="${y.toFixed(1)}" width="${Math.max(1,bw-2)}" height="${h.toFixed(1)}" fill="${LC[k]}" opacity=".85" data-tip="${esc(days[i])} · ${LV[k]}：${fmtN(v)} 条"/>`;});
    const yp=pad.t+ih-(d.pass/Math.max(1,d.n))*ih, yb=pad.t+ih-(d.batch/Math.max(1,d.n))*ih;
    ptsP.push([x+bw/2,yp]);ptsB.push([x+bw/2,yb]);
    const tipHtml=`${esc(days[i])}：新增 ${fmtN(d.n)} 条 · 漏斗通过 ${d.pass} (${(d.pass/Math.max(1,d.n)*100).toFixed(1)}%) · 批量模板 ${d.batch} (${(d.batch/Math.max(1,d.n)*100).toFixed(1)}%) · 点击筛选当日`;
    s+=`<rect x="${x}" y="${pad.t}" width="${Math.max(1,bw)}" height="${ih}" fill="transparent" data-day="${i}" data-tip="${esc(tipHtml)}" style="cursor:pointer"/>`;
    if(days.length<=20||i%Math.ceil(days.length/12)===0)s+=`<text x="${x+bw/2}" y="${H-32}" text-anchor="middle" class="ax" transform="rotate(-35 ${x+bw/2} ${H-32})">${esc(days[i].slice(5))}</text>`;
  });
  if(ptsP.length>1){
    s+=`<polyline points="${ptsP.map(p=>p.join(',')).join(' ')}" fill="none" stroke="#22c55e" stroke-width="2"/>`;
    s+=`<polyline points="${ptsB.map(p=>p.join(',')).join(' ')}" fill="none" stroke="#ef4444" stroke-width="1.6" stroke-dasharray="4 3"/>`;
  }
  s+=`<text x="${pad.l-6}" y="10" text-anchor="end" class="ax">条数</text><text x="${W-pad.r+6}" y="10" class="ax">比率</text></svg>`;
  s+='<div class="legend"><span class="lg"><i style="background:#22c55e"></i>漏斗通过率</span><span class="lg"><i style="background:#ef4444"></i>批量模板占比</span>'+LV.map((l,i)=>`<span class="lg"><i style="background:${LC[i]}"></i>${l}</span>`).join('')+'</div>';
  document.getElementById('cCohort').innerHTML=s;
}
function inspector(){
  const pool=D.inspector.filter(s=>{
    if(S.lv.size&&!S.lv.has(['L1','L2','L3','L4','L5'].indexOf(s.lv)))return false;
    if(S.h!==''&&D.h_names[Number(S.h)]!==s.h)return false;
    if(S.o!==''&&OC[Number(S.o)]!==s.o)return false;
    if(S.m!==''&&D.m_names[Number(S.m)]!==s.m)return false;
    if(S.day!==''&&D.days[Number(S.day)]!==s.pubDay)return false;
    if(S.ex.batch&&s.f.includes('batch'))return false;
    if(S.ex.excerpt&&s.f.includes('excerpt'))return false;
    if(S.ex.synthetic&&s.f.includes('synthetic'))return false;
    if(S.ex.unsure&&s.o==='unsure')return false;
    return true;
  });
  const sel=document.getElementById('fIns');
  sel.innerHTML=pool.length?pool.map(s=>`<option value="${esc(s.id)}">[${s.lv}|${s.o}|${s.s}步] ${esc(s.h)} · ${esc(s.t.slice(0,62))}</option>`).join(''):'<option value="">（当前筛选无抽样轨迹）</option>';
  if(!pool.some(s=>s.id===S.insId))S.insId=pool.length?pool[0].id:'';
  sel.value=S.insId;
  const s=pool.find(x=>x.id===S.insId);
  if(!s){document.getElementById('insBody').innerHTML='<div class="muted" style="padding:20px">请放宽筛选条件以查看轨迹样本。</div>';return;}
  const roleC={user:'#4f8cff',assistant:'#2ec4b6',tool:'#a78bfa',system:'#64748b'};
  document.getElementById('insMeta').innerHTML=`<span class="tag ${s.pass?'ok':'bad'}">${s.pass?'漏斗通过':'漏斗剔除'}</span>
    <span class="tag">${esc(s.h)}</span><span class="tag">${esc(s.m)}</span><span class="tag">${s.s} 步</span><span class="tag">≈${fmt(s.est)} tok</span>
    ${s.url?`<a href="${esc(s.url)}" target="_blank" style="color:var(--c1);text-decoration:none">原页 ↗</a>`:''}`;
  const total=s.cats.reduce((a,r)=>a+r[1],0)||1;
  let s1='<svg viewBox="0 0 1200 62" class="chart">';
  let x=0;
  s.cats.forEach(r=>{const w=r[1]/total*1200;s1+=`<rect x="${x.toFixed(1)}" y="18" width="${Math.max(1,w).toFixed(1)}" height="26" fill="${CC[r[0]]}" opacity=".88" data-tip="${esc(CATS[r[0]])}：${fmtN(r[1])} 次 (${(r[1]/total*100).toFixed(1)}%)"/>`;x+=w;});
  let xr=0;const rt=s.roles.reduce((a,r)=>a+r[1],0)||1;
  s.roles.forEach(r=>{const w=r[1]/rt*1200;s1+=`<rect x="${xr.toFixed(1)}" y="0" width="${Math.max(1,w).toFixed(1)}" height="12" fill="${roleC[r[0]]||'#64748b'}" opacity=".8" data-tip="${esc(r[0])} 消息：${fmtN(r[1])} 条"/>`;xr+=w;});
  s1+=`<text x="0" y="56" class="ax">工具调用序列（共 ${fmtN(total)} 次，按类型着色，宽度按次数）</text></svg>`;
  document.getElementById('insBody').innerHTML=`<div class="timeline">
    <h3>${esc(s.t)}</h3>
    <div class="muted" style="font-size:11.5px;margin-bottom:6px">${esc(s.n)}</div>
    ${s1}
    <div class="legend">${CATS.map((c,i)=>`<span class="lg"><i style="background:${CC[i]}"></i>${c}</span>`).join('')}</div>
    <div class="snip"><b>首条用户指令</b>\n${esc(s.first)||'（无）'}</div>
    <div class="snip"><b>最后一条助手回复</b>\n${esc(s.last)||'（无）'}</div>
  </div>`;
}
function refresh(){
  const idx=filtered(false);
  kpis(idx);sankey(idx);trans(idx);motifs(idx,2,'cMotif2');motifs(idx,3,'cMotif3');cohorts(filtered(true));inspector();
  document.getElementById('fState').textContent=`当前 ${fmtN(idx.length)} / ${fmtN(D.total)} 条`;
  document.getElementById('dayChip').innerHTML=S.day!==''?`<span class="tag ok">日期 ${esc(D.days[Number(S.day)])} <button class="btn" id="clrDay" style="padding:1px 5px;font-size:10px">×</button></span>`:'';
  const b=document.getElementById('clrDay');if(b)b.onclick=()=>{S.day='';refresh();};
}
function bind(){
  const lvB=document.getElementById('lvBtns');
  lvB.innerHTML=LV.map((l,i)=>`<button class="btn lv" data-lv="${i}">${l.slice(0,2)}</button>`).join('');
  lvB.querySelectorAll('.lv').forEach(b=>b.onclick=()=>{const i=b.dataset.lv;S.lv.has(i)?S.lv.delete(i):S.lv.add(i);b.classList.toggle('on',S.lv.has(i));refresh();});
  const opts=(arr,sel)=>'<option value="">全部</option>'+arr.map((x,i)=>`<option value="${i}">${esc(x)}</option>`).join('');
  document.getElementById('fH').innerHTML=opts(D.h_names);document.getElementById('fO').innerHTML=opts(OC);document.getElementById('fM').innerHTML=opts(D.m_names);
  document.getElementById('fH').onchange=e=>{S.h=e.target.value;refresh();};
  document.getElementById('fO').onchange=e=>{S.o=e.target.value;refresh();};
  document.getElementById('fM').onchange=e=>{S.m=e.target.value;refresh();};
  document.getElementById('fTime').onchange=e=>{S.time=e.target.value;S.day='';refresh();};
  [['exBatch','batch'],['exExcerpt','excerpt'],['exSyn','synthetic'],['exUnsure','unsure']].forEach(([id,k])=>{
    document.getElementById(id).onchange=e=>{S.ex[k]=e.target.checked;refresh();};
  });
  document.getElementById('reset').onclick=()=>{
    S.lv.clear();Object.assign(S,{h:'',o:'',m:'',time:'all',day:'',ex:{batch:false,excerpt:false,synthetic:false,unsure:false}});
    document.querySelectorAll('.lv').forEach(b=>b.classList.remove('on'));
    ['fH','fO','fM'].forEach(id=>document.getElementById(id).value='');document.getElementById('fTime').value='all';
    ['exBatch','exExcerpt','exSyn','exUnsure'].forEach(id=>document.getElementById(id).checked=false);refresh();
  };
  document.getElementById('mAbs').onclick=()=>{S.vmode='abs';document.getElementById('mAbs').classList.add('on');document.getElementById('mPct').classList.remove('on');trans(filtered(false));};
  document.getElementById('mPct').onclick=()=>{S.vmode='pct';document.getElementById('mPct').classList.add('on');document.getElementById('mAbs').classList.remove('on');trans(filtered(false));};
  document.getElementById('tModels').addEventListener('click',e=>{const tr=e.target.closest('tr.row');if(!tr)return;
    const m=tr.dataset.model,idx=D.m_names.indexOf(m);S.m=String(idx);document.getElementById('fM').value=S.m;refresh();});
  document.getElementById('fIns').onchange=e=>{S.insId=e.target.value;inspector();};
  document.addEventListener('mousemove',e=>{const t=e.target.closest('[data-tip]');if(t)tip(e,t.getAttribute('data-tip'));else untip();});
  document.addEventListener('click',e=>{
    const d=e.target.closest('[data-day]');if(d){S.day=S.day===d.dataset.day?'':d.dataset.day;refresh();return;}
    if(!e.target.closest('#tt'))untip();
  });
}
models();bind();refresh();
</script></body></html>'''

out = HTML.replace("__DATA__", data)
p = os.path.join(BASE, "relation_dashboard.html")
with open(p, "w", encoding="utf-8") as f:
    f.write(out)
print("wrote", p, round(len(out) / 1e6, 2), "MB")
