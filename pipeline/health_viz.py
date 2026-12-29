#!/usr/bin/env python3
"""生成「轨迹健康度与失效诊断」可视化 health_dashboard.html（自包含，无外部依赖）。"""
import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
data = open(os.path.join(BASE, "health_data.json"), encoding="utf-8").read()
data = data.replace("</", "<\\/")

HTML = r'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>commontraces · 轨迹健康度与失效诊断</title><style>
:root{--bg:#0f1115;--card:#181b22;--card2:#202530;--fg:#e8eaf0;--muted:#9aa3b2;--line:#2c323e;
--c1:#4f8cff;--c2:#2ec4b6;--c3:#f59e0b;--c4:#a78bfa;--c5:#f472b6;--c6:#64748b;--c7:#22c55e;--c8:#ef4444;
--shadow:0 4px 20px rgba(0,0,0,.25)}
@media(prefers-color-scheme:light){:root{--bg:#f6f7f9;--card:#fff;--card2:#f0f2f6;--fg:#171b23;--muted:#606a7a;--line:#e2e6ed;--shadow:0 4px 20px rgba(0,0,0,.06)}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:13.5px/1.55 -apple-system,BlinkMacSystemFont,"PingFang SC","Segoe UI",sans-serif}
.wrap{max-width:1380px;margin:0 auto;padding:28px 22px 90px}h1{font-size:25px;font-weight:650;margin:0 0 4px;letter-spacing:-.3px}
h2{font-size:15.5px;font-weight:600;margin:28px 0 11px;padding-left:10px;border-left:3px solid var(--c1)}
h3{font-size:13px;font-weight:600;margin:0 0 9px}.sub,.muted{color:var(--muted)}.sub{font-size:12.5px;margin-bottom:18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:15px 17px}
.grid{display:grid;gap:13px}.g2{grid-template-columns:repeat(2,1fr)}.g3{grid-template-columns:repeat(3,1fr)}.g4{grid-template-columns:repeat(4,1fr)}.g21{grid-template-columns:1.55fr 1fr}
@media(max-width:980px){.g2,.g3,.g4,.g21{grid-template-columns:1fr}}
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
.legend{display:flex;flex-wrap:wrap;gap:11px;font-size:11.5px;color:var(--muted);margin-top:8px}
.lg{display:inline-flex;align-items:center;gap:5px}.lg i{width:9px;height:9px;border-radius:2px;display:inline-block}
table{width:100%;border-collapse:collapse;font-size:12px}th,td{padding:7px 8px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}
th{color:var(--muted);font-weight:500;font-size:11px;cursor:pointer;user-select:none}th:hover{color:var(--fg)}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
.tblwrap{max-height:520px;overflow:auto;border:1px solid var(--line);border-radius:9px}tr.row{cursor:pointer}tr.row:hover{background:var(--card2)}
.pill{display:inline-flex;align-items:center;gap:4px;font-size:10.5px;padding:1px 6px;border-radius:5px;background:var(--card2);color:var(--fg);margin:1px 2px 1px 0}
#tt{position:fixed;z-index:99;pointer-events:none;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px 10px;font-size:11.5px;box-shadow:var(--shadow);max-width:340px;display:none;line-height:1.6}
.tag{display:inline-block;font-size:10.5px;padding:1px 6px;border-radius:5px;background:var(--card2);color:var(--muted);margin-right:3px}
.tag.bad{background:color-mix(in srgb,var(--c8) 18%,transparent);color:var(--c8)}
.tag.ok{background:color-mix(in srgb,var(--c7) 18%,transparent);color:var(--c7)}
.switch{display:inline-flex;gap:5px;align-items:center}
.snip{background:var(--card2);border:1px solid var(--line);border-radius:8px;padding:9px 11px;font-size:11.5px;color:var(--muted);white-space:pre-wrap;word-break:break-word;max-height:130px;overflow:auto;margin-top:8px}
.tl{position:relative;margin:12px 0 4px;padding-left:14px;border-left:2px solid var(--line)}
.tl ev{display:block;position:relative;margin:7px 0;padding:6px 9px;background:var(--card2);border-radius:7px;font-size:11.5px}
.tl ev:before{content:"";position:absolute;left:-20px;top:11px;width:8px;height:8px;border-radius:50%;background:var(--c8)}
.ev .m{color:var(--muted);font-size:10.5px}
</style></head><body><div class="wrap">
<h1>commontraces · 轨迹健康度与失效诊断</h1>
<div class="sub">错误归因 · 恢复路径 · 卡死循环 · 上下文膨胀 · 效率前沿 · 用户干预 · 终止形态 · 案例时间线 · 数据截至 <span id="ts"></span></div>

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
<div class="fgroup">只看 <label class="chk"><input type="checkbox" id="onlyErr">含错误</label>
<label class="chk"><input type="checkbox" id="onlyLoop">循环卡死</label></div>
<button class="btn" id="reset">重置筛选</button>
<span class="muted" id="fState" style="margin-left:auto;font-size:12px"></span>
</div>
</div>

<div class="grid g4" id="kpis"></div>

<h2>1. 错误归因：六类失败信号在哪里出现</h2>
<div class="grid g21">
<div class="card"><div style="display:flex;align-items:center;gap:8px;margin-bottom:8px"><h3>按难度层的错误类型分布</h3>
<span class="switch" id="ecSwitch"><button class="btn on" data-v="pct">占比 %</button><button class="btn" data-v="n">命中轨迹数</button></span></div>
<div id="cErrTypes"></div><div class="hint">一条轨迹可命中多类错误；按「工具结果消息」文本识别，不把正文里偶然出现的 error 计入。</div></div>
<div class="card"><h3>首次错误发生的轨迹进度</h3><div id="cErrPhase"></div>
<div class="hint">横轴为消息进度 0–100%。早期报错多为环境/配置问题，后期报错多为测试与收尾问题。</div></div>
</div>

<h2>2. 恢复能力：报错之后还能不能走下去</h2>
<div class="grid g2">
<div class="card"><h3>按结果分组的健康度对比</h3><div id="cRecover"></div>
<div class="hint">含错率 = 工具结果中出现错误信号的轨迹占比；恢复率 = 含错轨迹中「错误后仍继续发起工具调用」的比例；循环率 = 同类错误出现 ≥3 次的轨迹占比。</div></div>
<div class="card"><h3>错误信号 × 最终结果</h3><div id="cErrOutcome"></div>
<div class="hint">对照「无错」与「含错」轨迹的最终结论分布，观察错误对任务结局的实际影响。</div></div>
</div>

<h2>3. 上下文膨胀曲线：token 随轨迹推进的增长</h2>
<div class="card"><div style="display:flex;align-items:center;gap:8px;margin-bottom:8px"><h3>累积 token 中位数（按进度 10 分位）</h3>
<span class="switch" id="grSwitch"><button class="btn on" data-v="med">中位数</button><button class="btn" data-v="avg">均值</button></span>
<span class="muted" style="margin-left:auto;font-size:11.5px">按当前筛选内的结果构成加权合成</span></div>
<div id="cGrowth"></div>
<div class="legend" id="grLegend"></div></div>

<h2>4. 效率前沿：步数、token 密度与结果</h2>
<div class="card"><div style="display:flex;align-items:center;gap:8px;margin-bottom:8px"><h3>单条轨迹散点（对数步数 × 每步 token）</h3>
<span class="muted" style="margin-left:auto;font-size:11.5px">点大小 = 错误事件数；最多抽样 900 条</span></div>
<div id="cScatter"></div><div class="legend" id="scLegend"></div></div>
<div class="card" style="margin-top:13px"><h3>步数分箱效率表</h3><div id="cEff"></div>
<div class="hint">每步 token 为中位数；平均错误数随步数上升的速度，可区分「合理复杂」与「陷入反复试错」。</div></div>

<h2>5. 用户干预节奏与终止形态</h2>
<div class="grid g2">
<div class="card"><h3>用户轮次 × 结果分布</h3><div id="cInter"></div>
<div class="hint">中途插话（user turns &gt; 1）往往意味着纠偏或追加需求。</div></div>
<div class="card"><h3>终止形态指标</h3><div id="cTerm"></div>
<div class="hint">末段错误率 = 最后 20% 消息中仍出现错误信号的比例；末尾助手文本长度取中位数（字符）。</div></div>
</div>

<h2>6. 框架健康度排行</h2>
<div class="card"><div class="tblwrap"><table id="tHarness"></table></div>
<div class="hint">点击框架行可设为全局筛选。恢复率分母为含错轨迹数。</div></div>

<h2>7. 诊断案例：错误事件时间线</h2>
<div class="card">
<div style="display:flex;flex-wrap:wrap;gap:9px;align-items:center">
<div class="fgroup"><span class="switch" id="caseTag"><button class="btn on" data-v="all">全部</button><button class="btn" data-v="failed">失败</button><button class="btn" data-v="recovered">错误后恢复</button><button class="btn" data-v="loop">循环卡死</button></span></div>
<div class="fgroup">案例 <select id="fCase" style="min-width:430px"></select></div>
<span class="muted" id="caseMeta" style="margin-left:auto;font-size:11.5px"></span>
</div>
<div id="caseBody"></div>
</div>

</div><div id="tt"></div>
<script id="DATA" type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('DATA').textContent);
const LV=['L1 轻量','L2 常规','L3 中等','L4 复杂','L5 极复杂'],OC=D.outcomes;
const EC=['#ef4444','#f97316','#f59e0b','#a78bfa','#4f8cff','#2ec4b6'];
const OCC={worked:'#22c55e',partly:'#f59e0b',failed:'#ef4444',unsure:'#64748b'};
const LVC=['#4f8cff','#2ec4b6','#f59e0b','#a78bfa','#f472b6'];
const S={lv:new Set(),h:'',o:'',m:'',time:'all',ex:{batch:false,excerpt:false,synthetic:false,unsure:false},onlyErr:false,onlyLoop:false,ecMode:'pct',grMode:'med',caseTag:'all',caseId:''};
const fmtN=n=>Number(n||0).toLocaleString('zh-CN');
const fmt=n=>n>=1e6?(n/1e6).toFixed(1)+'M':n>=1e3?(n/1e3).toFixed(1)+'k':''+n;
const esc=s=>String(s||'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct=(a,b)=>b?+(100*a/b).toFixed(1):0;
const tip=(e,html)=>{const t=document.getElementById('tt');t.innerHTML=html;t.style.display='block';
  t.style.left=Math.min(e.clientX+14,innerWidth-360)+'px';t.style.top=Math.min(e.clientY+14,innerHeight-180)+'px';};
const untip=()=>{document.getElementById('tt').style.display='none';};
document.getElementById('ts').textContent=new Date(D.generated*1000).toLocaleString('zh-CN');

function bitOf(){let m=0;if(S.ex.excerpt)m|=1;if(S.ex.batch)m|=2;if(S.ex.synthetic)m|=4;if(S.ex.unsure)m|=8;return m;}
function filtered(){
  const cut=(parseFloat(D.generated)-Number(S.time)*86400),mask=bitOf(),out=[];
  D.flow.forEach((f,i)=>{
    if(S.lv.size&&!S.lv.has(f[1]))return;
    if(S.h!==''&&f[0]!==Number(S.h))return;
    if(S.o!==''&&f[2]!==Number(S.o))return;
    if(S.m!==''&&f[6]!==Number(S.m))return;
    if(f[5]&mask)return;
    if(S.onlyErr&&f[9]===0)return;
    if(S.onlyLoop&&f[12]===0)return;
    if(S.time!=='all'&&cut&&D.days[f[4]]){
      const ts=Date.parse(D.days[f[4]]+'T00:00:00+08:00')/1000;
      if(ts<cut)return;
    }
    out.push(i);
  });
  return out;
}
function svgOpen(w,h){return '<svg class="chart" viewBox="0 0 '+w+' '+h+'" preserveAspectRatio="xMidYMid meet">';}
function txt(x,y,s,cls,anchor){return '<text class="'+(cls||'ax')+'" x="'+x+'" y="'+y+'"'+(anchor?' text-anchor="'+anchor+'"':'')+'>'+esc(s)+'</text>';}
function rect(x,y,w,h,fill,extra){return '<rect x="'+x+'" y="'+y+'" width="'+Math.max(0,w)+'" height="'+Math.max(0,h)+'" fill="'+fill+'" '+(extra||'')+'/>';}

function drawKpis(idx){
  const n=idx.length,err=idx.filter(i=>D.flow[i][9]>0).length;
  const rec=idx.filter(i=>D.flow[i][9]>0&&D.flow[i][11]===1).length;
  const loop=idx.filter(i=>D.flow[i][12]===1).length;
  const ev=idx.reduce((a,i)=>a+D.flow[i][9],0);
  const pass=idx.filter(i=>D.flow[i][3]===1).length;
  const k=[
    {n:fmtN(n),t:'当前筛选轨迹',d:'占全量 '+pct(n,D.total)+'% · 漏斗通过 '+fmtN(pass)+' ('+pct(pass,n)+'%)'},
    {n:pct(err,n)+'%',t:'含错误信号轨迹',d:fmtN(err)+' 条 · 共 '+fmtN(ev)+' 次错误事件'},
    {n:pct(rec,err)+'%',t:'错误后继续推进率',d:fmtN(rec)+' / '+fmtN(err)+' 条含错轨迹'},
    {n:pct(loop,n)+'%',t:'重复错误循环率',d:fmtN(loop)+' 条出现同类错误 ≥3 次'},
  ];
  document.getElementById('kpis').innerHTML=k.map(x=>'<div class="card kpi"><div class="n">'+x.n+'</div><div class="t">'+x.t+'</div><div class="d">'+x.d+'</div></div>').join('');
  document.getElementById('fState').textContent='当前 '+fmtN(n)+' / '+fmtN(D.total)+' 条';
}

function drawErrTypes(idx){
  const W=760,H=222,E=D.err_names,padL=88,padR=16,rowH=32,top=26;
  const byLv=[],totals=new Array(E.length).fill(0);
  const groups=[['ALL',idx]];
  for(let l=0;l<5;l++)groups.push(['L'+l,idx.filter(i=>D.flow[i][1]===l)]);
  groups.forEach(([g,ii])=>{
    const c=new Array(E.length).fill(0);
    ii.forEach(i=>{const m=D.flow[i][10];for(let k=0;k<E.length;k++)if(m&(1<<k))c[k]++;});
    if(g==='ALL')c.forEach((v,k)=>totals[k]=v);
    byLv.push({g,n:ii.length,c});
  });
  let s=svgOpen(W,H);
  for(let k=0;k<E.length;k++){
    const x=padL+(W-padL-padR)*k/E.length;
    s+=txt(x+4,12,E[k].slice(0,8),'ax');
    s+=txt(x+4,23,'('+(S.ecMode==='pct'?pct(totals[k],idx.length)+'%':fmtN(totals[k]))+')','ax');
  }
  byLv.forEach((r,ri)=>{
    const y=top+ri*rowH;
    s+=txt(4,y+18,LV[ri],'lbl');
    const bw=(W-padL-padR)/E.length;
    r.c.forEach((v,k)=>{
      const val=S.ecMode==='pct'?pct(v,r.n):v;
      const w=bw*Math.min(1,val/Math.max(1,(S.ecMode==='pct'?100:Math.max(1,Math.max(...byLv.map(q=>Math.max(...q.c)))))));
      const x=padL+k*bw;
      s+=rect(x+2,y+4,w-4,20,EC[k],'rx="3" data-tip="'+esc(LV[ri]+' · '+E[k]+'：'+fmtN(v)+' 条 ('+pct(v,r.n)+'%)')+'"');
      if(w>30)s+=txt(x+w/2,y+18,val.toFixed(S.ecMode==='pct'?1:0),'ax','middle');
    });
  });
  s+='</svg>';
  const lg='<div class="legend">'+E.map((e,k)=>'<span class="lg"><i style="background:'+EC[k]+'"></i>'+e+'</span>').join('')+'</div>';
  document.getElementById('cErrTypes').innerHTML=s+lg;
  bindTip();
}
function drawErrPhase(idx){
  const W=420,H=222,pad=28,bw=(W-56)/10;
  const byO=[['ALL',idx]].concat(OC.map(o=>[o,idx.filter(i=>D.flow[i][2]===OC.indexOf(o))]));
  const data=byO.map(([o,ii])=>{
    const c=new Array(10).fill(0);
    ii.forEach(i=>{const p=D.flow[i][16];if(p>=0)c[p]++;});
    return {o,c,n:ii.length};
  });
  const max=Math.max(1,...data.flatMap(r=>r.c));
  let s=svgOpen(W,H);
  for(let q=0;q<=4;q++){const y=H-28-q*(H-60)/4;s+=txt(4,y+3,Math.round(max*q/4),'ax');s+=rect(28,y,W-48,0.6,'var(--line)');}
  data.forEach((r,q)=>{
    r.c.forEach((v,k)=>{
      const h=(H-60)*v/max,x=28+k*bw+q*((bw-3)/5)+1,y=H-28-h;
      s+=rect(x,y,(bw-3)/5,h,OCC[r.o]||'#4f8cff','rx="2" data-tip="'+esc(r.o+' · '+(k*10)+'-'+(k*10+10)+'% 进度：'+v+' 次首次错误')+'"');
    });
  });
  for(let k=0;k<10;k+=2)s+=txt(28+k*bw+12,H-10,k*10+'%','ax');
  s+='<text class="ax" x="28" y="14">每组 5 根细柱：全量 / worked / partly / failed / unsure</text></svg>';
  document.getElementById('cErrPhase').innerHTML=s;
  bindTip();
}
function drawRecovery(idx){
  const W=620,H=232,padL=62,rowH=52,top=24;
  const colors=['#ef4444','#2ec4b6','#a78bfa'];
  let s=svgOpen(W,H);
  ['含错率','错误后继续推进率','循环率'].forEach((t,k)=>s+=txt(padL+k*(W-padL-10)/3+2,12,t,'ax'));
  OC.forEach((o,oi)=>{
    const ii=idx.filter(i=>D.flow[i][2]===oi),err=ii.filter(i=>D.flow[i][9]>0);
    const rec=err.filter(i=>D.flow[i][11]===1),loop=ii.filter(i=>D.flow[i][12]===1);
    const vals=[pct(err.length,ii.length),pct(rec.length,err.length),pct(loop.length,ii.length)];
    const y=top+oi*rowH;
    s+=txt(4,y+24,o,'lbl');
    vals.forEach((v,k)=>{
      const x=padL+k*(W-padL-10)/3,bw=(W-padL-10)/3-14;
      s+=rect(x,y+8,bw,18,'var(--card2)','rx="4"');
      s+=rect(x,y+8,bw*v/100,18,colors[k],'rx="4" data-tip="'+esc(o+' · '+['含错率','恢复率','循环率'][k]+'：'+v+'%')+'"');
      s+=txt(x+bw/2,y+21,v.toFixed(1)+'%','ax','middle');
    });
  });
  s+='</svg>';
  document.getElementById('cRecover').innerHTML=s+'<div class="legend">'+OC.map(o=>'<span class="lg"><i style="background:'+OCC[o]+'"></i>'+o+'</span>').join('')+'</div>';
  bindTip();
}
function drawErrOutcome(idx){
  const W=620,H=232,padL=96,top=22,rowH=46;
  let s=svgOpen(W,H),max=Math.max(1,idx.length);
  const groups=[['无错',idx.filter(i=>D.flow[i][9]===0)],['含错',idx.filter(i=>D.flow[i][9]>0)],
                ['含错且恢复',idx.filter(i=>D.flow[i][9]>0&&D.flow[i][11]===1)],['循环卡死',idx.filter(i=>D.flow[i][12]===1)]];
  groups.forEach(([g,ii],gi)=>{
    const y=top+gi*rowH;s+=txt(4,y+18,g,'lbl');
    let x=padL;
    OC.forEach((o,oi)=>{
      const v=ii.filter(i=>D.flow[i][2]===oi).length,w=(W-padL-14)*v/Math.max(1,ii.length);
      s+=rect(x,y+4,w,22,OCC[o],'rx="2" data-tip="'+esc(g+' · '+o+'：'+v+' 条 / '+ii.length+' ('+pct(v,ii.length)+'%)')+'"');
      if(w>32)s+=txt(x+w/2,y+19,pct(v,ii.length).toFixed(0)+'%','ax','middle');
      x+=w;
    });
    s+=txt(W-8,y+19,fmtN(ii.length),'ax','end');
  });
  s+='</svg><div class="legend">'+OC.map(o=>'<span class="lg"><i style="background:'+OCC[o]+'"></i>'+o+'</span>').join('')+'</div>';
  document.getElementById('cErrOutcome').innerHTML=s;bindTip();
}
function drawGrowth(idx){
  const W=1180,H=265,padL=58,padR=18,padT=18,padB=34;
  const gw=D.growth;
  const weights={};OC.forEach(o=>weights[o]=0);
  idx.forEach(i=>weights[OC[D.flow[i][2]]]++);
  const series=OC.map((o,oi)=>{const w=weights[o];return {o,oi,w,pts:gw[o][S.grMode]};});
  let max=1;series.forEach(s=>s.pts.forEach(v=>max=Math.max(max,v)));
  const X=k=>padL+(W-padL-padR)*k/9,Y=v=>H-padB-(H-padT-padB)*v/max;
  let s=svgOpen(W,H);
  for(let q=0;q<=4;q++){const v=max*q/4,y=Y(v);s+=txt(6,y+3,fmt(Math.round(v)),'ax');s+=rect(padL,y,W-padL-padR,0.6,'var(--line)');}
  series.forEach(se=>{
    if(!se.w)return;
    const d=se.pts.map((v,k)=>(k?'L':'M')+X(k).toFixed(1)+' '+Y(v).toFixed(1)).join(' ');
    s+='<path d="'+d+'" fill="none" stroke="'+OCC[se.o]+'" stroke-width="2.4" stroke-linejoin="round" opacity=".92"/>';
    se.pts.forEach((v,k)=>{s+='<circle cx="'+X(k)+'" cy="'+Y(v)+'" r="3" fill="'+OCC[se.o]+'" data-tip="'+esc(se.o+' · '+(k*100/9).toFixed(0)+'% 进度：'+fmtN(v)+' tok（'+S.grMode+'）')+'"/>';});
  });
  for(let k=0;k<10;k++)s+=txt(X(k),H-12,(k*100/9).toFixed(0)+'%','ax','middle');
  s+='</svg>';
  document.getElementById('cGrowth').innerHTML=s;
  document.getElementById('grLegend').innerHTML=series.map(se=>'<span class="lg"><i style="background:'+OCC[se.o]+'"></i>'+se.o+'（'+fmtN(se.w)+' 条）</span>').join('');
  bindTip();
}
function drawScatter(idx){
  const W=1180,H=310,padL=58,padR=18,padT=14,padB=34;
  const pts=idx.slice(0,900).map(i=>{const f=D.flow[i];return {x:Math.log10(Math.max(2,f[7])),y:f[8]/Math.max(1,f[7]),o:f[2],e:f[9],s:f[7],est:f[8],id:i};});
  const maxY=Math.max(500,...pts.map(p=>p.y));
  const X=v=>padL+(W-padL-padR)*(v-Math.log10(2))/(Math.log10(3000)-Math.log10(2));
  const Y=v=>H-padB-(H-padT-padB)*v/maxY;
  let s=svgOpen(W,H);
  for(let q=0;q<=4;q++){const v=maxY*q/4,y=Y(v);s+=txt(6,y+3,fmt(Math.round(v)),'ax');s+=rect(padL,y,W-padL-padR,0.6,'var(--line)');}
  [2,10,30,100,300,1000,3000].forEach(v=>s+=txt(X(Math.log10(v)),H-12,v+'','ax','middle'));
  pts.forEach(p=>{
    const r=Math.min(7,2.1+Math.sqrt(p.e)*1.3);
    s+='<circle cx="'+X(p.x).toFixed(1)+'" cy="'+Y(p.y).toFixed(1)+'" r="'+r.toFixed(1)+'" fill="'+OCC[OC[p.o]]+'" opacity=".62" data-tip="'+esc(OC[p.o]+' · '+fmtN(p.s)+' 步 · '+fmtN(p.est)+' tok · '+fmtN(p.y)+' tok/步 · '+p.e+' 次错误')+'"/>';
  });
  s+='</svg>';
  document.getElementById('cScatter').innerHTML=s;
  document.getElementById('scLegend').innerHTML=OC.map(o=>'<span class="lg"><i style="background:'+OCC[o]+'"></i>'+o+'</span>').join('')+'<span class="lg">圆点半径 ∝ 错误次数</span>';
  bindTip();
}
function drawEff(idx){
  const B=[[2,10],[11,30],[31,60],[61,100],[101,200],[201,400],[401,800],[801,1e9]];
  const names=['2-10','11-30','31-60','61-100','101-200','201-400','401-800','801+'];
  let h='<table><thead><tr><th>步数区间</th><th class="num">轨迹数</th><th class="num">中位 tok/步</th><th class="num">平均错误数</th><th class="num">漏斗通过率</th><th>结果构成</th></tr></thead><tbody>';
  B.forEach(([lo,hi],bi)=>{
    const sub=idx.filter(i=>D.flow[i][7]>=lo&&D.flow[i][7]<=hi);
    if(!sub.length){h+='<tr><td>'+names[bi]+'</td><td colspan="5" class="muted">无样本</td></tr>';return;}
    const tps=sub.map(i=>D.flow[i][8]/Math.max(1,D.flow[i][7])).sort((a,b)=>a-b);
    const med=Math.round(tps[Math.floor(tps.length/2)]);
    const avgE=sub.reduce((a,i)=>a+D.flow[i][9],0)/sub.length;
    const pass=pct(sub.filter(i=>D.flow[i][3]===1).length,sub.length);
    let stack='<div style="display:flex;width:220px;height:9px;border-radius:5px;overflow:hidden;background:var(--card2)">';
    OC.forEach((o,oi)=>{const v=sub.filter(i=>D.flow[i][2]===oi).length;stack+=rect(0,0,220*v/sub.length,9,OCC[o]);});
    stack+='</div>';
    h+='<tr><td>'+names[bi]+'</td><td class="num">'+fmtN(sub.length)+'</td><td class="num">'+fmtN(med)+'</td><td class="num">'+avgE.toFixed(2)+'</td><td class="num">'+pass.toFixed(1)+'%</td><td>'+stack+'</td></tr>';
  });
  document.getElementById('cEff').innerHTML=h+'</tbody></table>';
}
function drawInter(idx){
  const B=[[1,1],[2,2],[3,4],[5,9],[10,1e9]],names=['1 轮','2 轮','3-4 轮','5-9 轮','10+ 轮'];
  const W=620,H=240,padL=42,padB=38,padT=16,bw=(W-padL-20)/5;
  let s=svgOpen(W,H),maxN=1,med=[];
  const rows=B.map(([lo,hi])=>{const sub=idx.filter(i=>D.flow[i][13]>=lo&&D.flow[i][13]<=hi);
    const st=sub.map(i=>D.flow[i][7]).sort((a,b)=>a-b);med.push(st.length?st[Math.floor(st.length/2)]:0);
    maxN=Math.max(maxN,sub.length);return sub;});
  for(let q=0;q<=3;q++){const y=H-padB-q*(H-padB-padT)/3;s+=txt(4,y+3,fmt(Math.round(maxN*q/3)),'ax');s+=rect(padL,y,W-padL-14,0.6,'var(--line)');}
  rows.forEach((sub,bi)=>{
    let y=H-padB;
    OC.forEach((o,oi)=>{
      const v=sub.filter(i=>D.flow[i][2]===oi).length;
      const hh=(H-padB-padT)*v/maxN;
      s+=rect(padL+bi*bw+10,y-hh,bw-20,hh,OCC[o],'rx="2" data-tip="'+esc(names[bi]+' · '+o+'：'+v+' 条 ('+pct(v,sub.length)+'%)')+'"');
      y-=hh;
    });
    s+=txt(padL+bi*bw+bw/2,H-18,names[bi],'ax','middle');
    s+=txt(padL+bi*bw+bw/2,H-6,'中位 '+med[bi]+' 步','ax','middle');
  });
  s+='</svg><div class="legend">'+OC.map(o=>'<span class="lg"><i style="background:'+OCC[o]+'"></i>'+o+'</span>').join('')+'</div>';
  document.getElementById('cInter').innerHTML=s;bindTip();
}
function drawTerm(idx){
  const gr=[['ALL',idx]].concat(OC.map(o=>[o,idx.filter(i=>D.flow[i][2]===OC.indexOf(o))]));
  const cols=[['含错率',9,'>0'],['末段错误率',15,'==1'],['恢复率',11,'==1'],['循环率',12,'==1']];
  let h='<table><thead><tr><th>分组</th><th class="num">轨迹数</th>'+cols.map(c=>'<th class="num">'+c[0]+'</th>').join('')+'</tr></thead><tbody>';
  gr.forEach(([g,ii])=>{
    h+='<tr><td>'+(g==='ALL'?'全量':g)+'</td><td class="num">'+fmtN(ii.length)+'</td>';
    cols.forEach(([name,ci,op])=>{
      const v=ii.filter(i=>op==='>0'?D.flow[i][ci]>0:D.flow[i][ci]===1).length;
      h+='<td class="num">'+(op==='>0'?pct(v,ii.length):ci===11?pct(v,ii.filter(q=>D.flow[q][9]>0).length):pct(v,ii.length)).toFixed(1)+'%</td>';
    });
    h+='</tr>';
  });
  document.getElementById('cTerm').innerHTML=h+'</tbody></table>';
}
function drawHarness(idx){
  let h='<table><thead><tr><th>框架</th><th class="num">轨迹数</th><th class="num">含错率</th><th class="num">平均错误数</th><th class="num">恢复率</th><th class="num">循环率</th><th class="num">漏斗通过率</th></tr></thead><tbody>';
  D.h_names.forEach((name,hi)=>{
    const sub=idx.filter(i=>D.flow[i][0]===hi);
    if(!sub.length)return;
    const err=sub.filter(i=>D.flow[i][9]>0),rec=err.filter(i=>D.flow[i][11]===1),loop=sub.filter(i=>D.flow[i][12]===1),pass=sub.filter(i=>D.flow[i][3]===1);
    h+='<tr class="row" data-h="'+hi+'"><td>'+esc(name)+'</td><td class="num">'+fmtN(sub.length)+'</td><td class="num">'+pct(err.length,sub.length).toFixed(1)+'%</td><td class="num">'+(sub.reduce((a,i)=>a+D.flow[i][9],0)/sub.length).toFixed(2)+'</td><td class="num">'+pct(rec.length,err.length).toFixed(1)+'%</td><td class="num">'+pct(loop.length,sub.length).toFixed(1)+'%</td><td class="num">'+pct(pass.length,sub.length).toFixed(1)+'%</td></tr>';
  });
  document.getElementById('tHarness').innerHTML=h+'</tbody></table>';
  document.querySelectorAll('#tHarness tr.row').forEach(tr=>tr.onclick=()=>{S.h=document.getElementById('fH').value=tr.dataset.h;render();});
}
function renderCases(idx){
  const idSet=new Set(idx);
  const pool=D.cases.filter(c=>{
    const i=c._i;if(i===undefined)return true;
    return idSet.has(i)&&(S.caseTag==='all'||c.tag===S.caseTag);
  });
  const sel=document.getElementById('fCase');
  const cur=sel.value;
  sel.innerHTML=pool.map(c=>'<option value="'+esc(c.id)+'">['+c.tag+'] '+esc(c.o+' · '+c.lv+' · '+c.h)+' · '+esc(c.t.slice(0,58))+'</option>').join('');
  if(!pool.length){document.getElementById('caseBody').innerHTML='<div class="muted" style="padding:18px">当前筛选下没有匹配的诊断案例，请放宽筛选条件。</div>';return;}
  let pick=pool.find(c=>c.id===cur)||pool.find(c=>c.tag===S.caseTag)||pool[0];
  sel.value=pick.id;
  document.getElementById('caseMeta').innerHTML='<span class="tag '+(pick.pass?'ok':'bad')+'">'+(pick.pass?'漏斗通过':'漏斗剔除')+'</span> '+pick.s+' 步 · '+fmtN(pick.est)+' tok · '+pick.pubDay;
  let h='<div style="margin-top:12px"><b>'+esc(pick.t)+'</b> <span class="muted">'+esc(pick.id)+' · '+esc(pick.m)+'</span></div>';
  h+='<div class="tl">'+pick.events.map(e=>'<ev><span class="tag bad">'+esc(D.err_names[e[1]])+'</span> <span class="m">进度 '+e[0]+'% · '+esc(e[2].slice(0,180))+'</span></ev>').join('')+'</tl>';
  h+='<div class="snip"><b>首条用户消息</b>\n'+esc(pick.first||'(空)')+'</div>';
  h+='<div class="snip"><b>末条助手消息</b>\n'+esc(pick.last||'(空)')+'</div>';
  if(pick.url)h+='<div style="margin-top:9px"><a href="'+esc(pick.url)+'" target="_blank" rel="noopener" style="color:var(--c1);font-size:12px">查看原始轨迹 ↗</a></div>';
  document.getElementById('caseBody').innerHTML=h;
}
function bindTip(){
  document.querySelectorAll('[data-tip]').forEach(el=>{
    el.onmousemove=e=>tip(e,el.getAttribute('data-tip'));
    el.onmouseleave=untip;
  });
}
function render(){
  const idx=filtered();
  drawKpis(idx);drawErrTypes(idx);drawErrPhase(idx);drawRecovery(idx);drawErrOutcome(idx);
  drawGrowth(idx);drawScatter(idx);drawEff(idx);drawInter(idx);drawTerm(idx);drawHarness(idx);renderCases(idx);
}
// ---- 初始化控件 ----
document.getElementById('lvBtns').innerHTML=LV.map((l,i)=>'<button class="btn" data-lv="'+i+'">'+l+'</button>').join('');
document.querySelectorAll('#lvBtns .btn').forEach(b=>b.onclick=()=>{
  const v=Number(b.dataset.lv);S.lv.has(v)?S.lv.delete(v):S.lv.add(v);b.classList.toggle('on',S.lv.has(v));render();});
const fill=(id,arr,def)=>{document.getElementById(id).innerHTML='<option value="">'+def+'</option>'+arr.map((x,i)=>'<option value="'+i+'">'+esc(x)+'</option>').join('');};
fill('fH',D.h_names,'全部框架');fill('fO',OC,'全部结果');fill('fM',D.m_names,'全部模型');
['fH','fO','fM','fTime'].forEach(id=>document.getElementById(id).onchange=()=>{
  const k={fH:'h',fO:'o',fM:'m',fTime:'time'}[id];S[k]=document.getElementById(id).value;render();});
[['exBatch','batch'],['exExcerpt','excerpt'],['exSyn','synthetic'],['exUnsure','unsure'],['onlyErr','onlyErr'],['onlyLoop','onlyLoop']].forEach(([id,k])=>
  document.getElementById(id).onchange=e=>{
    if(k.startsWith('only'))S[k]=e.target.checked;else S.ex[k]=e.target.checked;render();});
document.querySelectorAll('#ecSwitch .btn').forEach(b=>b.onclick=()=>{S.ecMode=b.dataset.v;document.querySelectorAll('#ecSwitch .btn').forEach(q=>q.classList.toggle('on',q===b));drawErrTypes(filtered());});
document.querySelectorAll('#grSwitch .btn').forEach(b=>b.onclick=()=>{S.grMode=b.dataset.v;document.querySelectorAll('#grSwitch .btn').forEach(q=>q.classList.toggle('on',q===b));drawGrowth(filtered());});
document.querySelectorAll('#caseTag .btn').forEach(b=>b.onclick=()=>{S.caseTag=b.dataset.v;document.querySelectorAll('#caseTag .btn').forEach(q=>q.classList.toggle('on',q===b));renderCases(filtered());});
document.getElementById('fCase').onchange=e=>{S.caseId=e.target.value;renderCases(filtered());};
document.getElementById('reset').onclick=()=>{
  S.lv.clear();S.h='';S.o='';S.m='';S.time='all';S.ex={batch:false,excerpt:false,synthetic:false,unsure:false};S.onlyErr=false;S.onlyLoop=false;
  ['fH','fO','fM'].forEach(id=>document.getElementById(id).value='');document.getElementById('fTime').value='all';
  ['exBatch','exExcerpt','exSyn','exUnsure','onlyErr','onlyLoop'].forEach(id=>document.getElementById(id).checked=false);
  document.querySelectorAll('#lvBtns .btn').forEach(b=>b.classList.remove('on'));render();
};
render();
</script></body></html>'''

# 给案例附上 flow 索引，便于全局联动筛选
obj = json.loads(data.replace("<\\/", "</"))
OC_LIST = obj["outcomes"]
LV_LIST = ["L1", "L2", "L3", "L4", "L5"]
sig_map = {}
for i, f in enumerate(obj["flow"]):
    key = (f[7], f[8], f[2], f[0], f[1], f[6], f[4])
    sig_map.setdefault(key, i)
for c in obj["cases"]:
    if "_i" in c:
        continue
    key = (c["s"], c["est"], OC_LIST.index(c["o"]),
           obj["h_names"].index(c["h"]) if c["h"] in obj["h_names"] else len(obj["h_names"]) - 1,
           LV_LIST.index(c["lv"]),
           obj["m_names"].index(c["m"]) if c["m"] in obj["m_names"] else 20,
           obj["days"].index(c["pubDay"]) if c["pubDay"] in obj["days"] else -1)
    if key in sig_map:
        c["_i"] = sig_map[key]

data = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
out = HTML.replace("__DATA__", data)
p = os.path.join(BASE, "health_dashboard.html")
with open(p, "w", encoding="utf-8") as f:
    f.write(out)
print("wrote", p, round(os.path.getsize(p) / 1e6, 2), "MB")
