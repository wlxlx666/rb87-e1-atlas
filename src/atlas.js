'use strict';
const L = DATA.levels, T = DATA.transitions;
const $ = id => document.getElementById(id);
const NS = 'http://www.w3.org/2000/svg';
const by = Object.fromEntries(L.map(a => [a.id, a]));
const maxN=Math.max(...L.map(a=>a.n)), minN=Math.min(...L.map(a=>a.n));
const columns=Math.max(...L.map(a=>a.col))+1, plotWidth=110+(columns-1)*99+84;
let selected = null, visible = [], plotSegments = [];
const format = (n, digits=5) => Number.isFinite(n) ? Number(n.toPrecision(digits)).toString() : '未提供';
const scientific = n => Number.isFinite(n) ? n.toExponential(4) : '未提供';
const sourceNames = {literature_experiment:'文献实验值', literature_theory:'文献理论值', model:'ARC 模型积分'};
const sourceLabel = t => sourceNames[t.dipole_source_type] || t.dipole_source_type;
function option(id, value, text) { $(id).add(new Option(text, value)); }
option('grp', 'all', '全部系列');
[...new Set(T.map(t => t.group))].forEach(g => option('grp', g, g));
option('lev', 'all', '全部能级');
L.forEach(a => option('lev', a.id, a.id));
const viewDefaults={grp:'S-P',lev:'all',axis:'E',metric:'all',dipoleUnit:'D2',labels:'selected',min:'',max:''};
// Selects fall back to their first option, so apply the defaults explicitly
// before the URL is read.
for (const [id,value] of Object.entries(viewDefaults)) if(id!=='min'&&id!=='max') $(id).value=value;
function readView() {
  const params=new URLSearchParams(location.search);
  for (const id of Object.keys(viewDefaults)) {
    const value=params.get(id);
    if(value===null)continue;
    if(['min','max'].includes(id)) {
      if(value===''||(Number.isFinite(Number(value))&&Number(value)>=0))$(id).value=value;
    } else if([...$(id).options].some(o=>o.value===value))$(id).value=value;
  }
  const key=params.get('transition');
  if(key)selected=T.find(t=>`${t.upper}|${t.lower}`===key)||null;
}
function viewUrl() {
  const url=new URL(location.href);
  // Keep unrelated parameters and fragments intact, for hosting and deep links.
  for (const [id,defaultValue] of Object.entries(viewDefaults)) {
    const value=$(id).value;
    if(value!==defaultValue)url.searchParams.set(id,value);else url.searchParams.delete(id);
  }
  if(selected)url.searchParams.set('transition',`${selected.upper}|${selected.lower}`);
  else url.searchParams.delete('transition');
  return url;
}
function rememberView() {
  const url=viewUrl();
  if(url.href!==location.href)history.replaceState(null,'',url.href);
  if(!$('sharePanel').hidden)$('shareLink').value=url.href;
}
readView();
function dipole(t) {
  return $('dipoleUnit').value === 'D2'
    ? `${format(t.dipole_ratio_to_D2)} D₂`
    : `${format(t.dipole_matrix_element_au)} ea₀`;
}
// The data tabulates γ/2π in Hz, so the bracketed number is the rate in Hz.
const gammaHz = t => t.gamma_over_2pi_Hz;
const gamma = t => `2π × ${scientific(gammaHz(t))} Hz`;
function parameterLines(t) {
  const m = $('metric').value, lines = [];
  if (m === 'wavelength' || m === 'all') lines.push(`λ = ${format(t.lambda_nm, t.quality === 'estimated' ? 5 : 7)} nm`);
  if (['dipole', 'both', 'all'].includes(m)) lines.push(`|D| = ${dipole(t)}`);
  if (['rate', 'both', 'all'].includes(m)) lines.push(`γ = ${gamma(t)}`);
  return lines;
}
function tooltip(t) {
  return `${t.upper} → ${t.lower}\nλ = ${format(t.lambda_nm,8)} nm\n|D| = ${dipole(t)}\nγ = ${gamma(t)}\n${sourceLabel(t)}`;
}
function nearestTransition(event) {
  const matrix=$('plot').getScreenCTM();
  if(!matrix)return null;
  // Measure in screen pixels, so zoom, SVG scaling and horizontal scrolling
  // do not change the amount of precision required to select a line.
  const touch=(event.pointerType||lastPlotPointer)==='touch';
  let distance=touch?18:8, nearest=null;
  for(const {t,x1,y1,x2,y2} of plotSegments) {
    const ax=matrix.a*x1+matrix.c*y1+matrix.e, ay=matrix.b*x1+matrix.d*y1+matrix.f;
    const bx=matrix.a*x2+matrix.c*y2+matrix.e, by=matrix.b*x2+matrix.d*y2+matrix.f;
    const dx=bx-ax, dy=by-ay, length=dx*dx+dy*dy;
    const u=length?Math.max(0,Math.min(1,((event.clientX-ax)*dx+(event.clientY-ay)*dy)/length)):0;
    const d=Math.hypot(event.clientX-ax-u*dx,event.clientY-ay-u*dy);
    if(d<distance){distance=d;nearest=t;}
  }
  return nearest;
}
let lastPlotPointer='mouse';
$('plot').addEventListener('pointerdown',event=>{lastPlotPointer=event.pointerType;});
$('plot').addEventListener('pointermove',event=>{
  if(event.pointerType==='touch')return;
  const t=nearestTransition(event);
  $('plot').style.cursor=t?'pointer':'';
});
$('plot').addEventListener('pointerleave',()=>{$('plot').style.cursor='';});
$('plot').addEventListener('click',event=>{
  // Energy-level clicks retain their existing filtering behavior.
  if(event.target.closest('#energyLevels'))return;
  const t=nearestTransition(event);
  if(t){selected=t;draw();}
});
function draw() {
  const g = $('grp').value, l = $('lev').value;
  const min = $('min').value === '' ? 0 : Number($('min').value);
  const max = $('max').value === '' ? Infinity : Number($('max').value);
  visible = T.filter(t => (g === 'all' || t.group === g) &&
    (l === 'all' || t.lower === l || t.upper === l) && t.lambda_nm >= min && t.lambda_nm <= max);
  if (!visible.includes(selected)) selected = null;
  const s = $('plot'); s.replaceChildren();
  s.setAttribute('viewBox',`0 0 ${plotWidth} 800`);
  s.style.minWidth=`${Math.ceil(plotWidth*1200/1580)}px`;
  plotSegments=[];
  const add = (tag, attributes={}, text, parent=s) => {
    const e = document.createElementNS(NS,tag);
    Object.entries(attributes).forEach(([k,v]) => e.setAttribute(k,v));
    if (text !== undefined) e.textContent=text;
    parent.appendChild(e); return e;
  };
  const x = a => 110+a.col*99;
  const y = a => $('axis').value === 'E' ? 720-a.E/33691*620 : 720-(a.n-minN)*620/(maxN-minN);
  add('title', {}, `Rb n≤${maxN} 能级与 E1 跃迁`);
  add('text', {x:12,y:26,'font-size':12,fill:'#52677c'}, $('axis').value === 'E' ? 'E / cm⁻¹' : '按 n 示意');
  for (let col=0;col<columns;col++) {
    const a=L.find(a=>a.col===col);
    add('rect',{x:x(a)-47,y:60,width:94,height:680,fill:col%2?'#f6f8fb':'#edf2f8'});
    add('text',{x:x(a),y:47,'text-anchor':'middle','font-size':15,'font-weight':600},a.id.replace(/^\d+/,''));
  }
  if ($('axis').value === 'E') {
    for (let energy=0;energy<=30000;energy+=5000) {
      const yy=y({E:energy});
      add('text',{x:60,y:yy+4,'text-anchor':'end','font-size':11,fill:'#637589'},String(energy));
      add('line',{x1:67,x2:plotWidth-30,y1:yy,y2:yy,stroke:'#dce5ef','stroke-dasharray':'3 5'});
    }
  }
  const links=add('g',{id:'transitionLinks'}), levelLayer=add('g',{id:'energyLevels'}), labelLayer=add('g',{id:'transitionLabels'});
  // Draw the selected transition last in the link layer.
  const ordered=visible.filter(t=>t!==selected).concat(selected?[selected]:[]);
  for (const t of ordered) {
    const a=by[t.lower],b=by[t.upper],on=t===selected;
    const line=add('line',{x1:x(a),x2:x(b),y1:y(a),y2:y(b),stroke:on?'#bd481d':t.quality==='estimated'?'#b57738':'#3978ac','stroke-width':on?3:1.2,opacity:on?1:0.43},undefined,links);
    plotSegments.push({t,x1:x(a),y1:y(a),x2:x(b),y2:y(b)});
    add('title',{},tooltip(t),line);
    line.style.cursor='pointer';
    const mode=$('labels').value;
    const show=mode==='all'||(mode==='selected'&&on)||(mode==='auto'&&(on||visible.length<=12));
    if (show) {
      const lines=parameterLines(t);
      const tx=add('text',{x:(x(a)+x(b))/2,y:Math.max(80,(y(a)+y(b))/2-6),'text-anchor':'middle','font-size':11,fill:'#9c401c','paint-order':'stroke',stroke:'white','stroke-width':3,'stroke-linejoin':'round'},undefined,labelLayer);
      tx.style.pointerEvents='none';
      lines.forEach((str,i)=>add('tspan',{x:(x(a)+x(b))/2,dy:i?15:0},str,tx));
    }
  }
  for (const a of L) {
    const attrs={x1:x(a)-35,x2:x(a)+35,y1:y(a),y2:y(a),stroke:a.source.includes('Model')?'#b45d16':'#173d67','stroke-width':3,'stroke-dasharray':a.source.includes('Model')?'5 3':'none'};
    const line=add('line',attrs,undefined,levelLayer);
    add('title',{},`${a.id}: ${a.E} cm⁻¹\nF=${a.F.join(',')}\n${a.source}`,line);
    const choose=()=>{$('lev').value=a.id;$('grp').value='all';selected=null;draw();};
    line.style.cursor='pointer';line.onclick=choose;
    const text=add('text',{x:x(a),y:y(a)-7,'text-anchor':'middle','font-size':11,fill:'#17283c','paint-order':'stroke',stroke:'white','stroke-width':3},a.id,levelLayer);
    text.style.cursor='pointer';text.onclick=choose;
    if ($('axis').value==='n') add('text',{x:x(a),y:y(a)+15,'text-anchor':'middle','font-size':10,fill:'#52677c'},`F=${a.F.join(',')}`,levelLayer);
  }
  $('count').textContent=`当前显示 ${visible.length} / ${T.length} 条跃迁${min>max?'；最小波长大于最大波长':''}。图上标签随参数选择切换；点击表格行可定位详情。`;
  const d2=T.find(t=>t.lower==='5S1/2'&&t.upper==='5P3/2').dipole_matrix_element_au;
  $('metricNote').textContent=`偶极矩采用 J 基底约化矩阵元的绝对值；D₂ 基准 = ${format(d2,7)} ea₀。γ = 2π × ν（ν = γ/2π，单位 Hz）为高能级 → 低能级的单通道自发辐射速率。`;
  drawTable(); drawDetail(); rememberView();
}
function drawTable() {
  const metric=$('metric').value;
  const cols=[['低能级',t=>t.lower],['高能级',t=>t.upper],['真空波长 / nm',t=>format(t.lambda_nm,t.quality==='estimated'?5:8)],['频率 / GHz',t=>format(t.frequency_GHz,7)]];
  if (['dipole','both','all'].includes(metric)) cols.push([$('dipoleUnit').value==='D2'?'|D| / D₂':'|D| / ea₀',t=>format($('dipoleUnit').value==='D2'?t.dipole_ratio_to_D2:t.dipole_matrix_element_au)]);
  if (['rate','both','all'].includes(metric)) cols.push(['γ / Hz',t=>`2π × ${scientific(gammaHz(t))}`]);
  cols.push(['偶极矩来源',sourceLabel],['能量来源',t=>t.quality==='estimated'?'含模型估算':'编录能级差']);
  $('tableHead').replaceChildren();
  const h=$('tableHead').insertRow();
  cols.forEach(([name])=>{const th=document.createElement('th');th.textContent=name;th.scope='col';h.appendChild(th);});
  $('rows').replaceChildren();
  for (const t of visible) {
    const row=$('rows').insertRow();row.dataset.index=T.indexOf(t);row.tabIndex=0;
    row.classList.toggle('selected',selected===t);row.setAttribute('aria-selected',String(selected===t));
    cols.forEach(([,value])=>{const cell=row.insertCell();cell.textContent=value(t);cell.className='num';});
    row.title=tooltip(t);
    row.onclick=()=>{selected=t;draw();};
    row.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();selected=t;draw();}};
  }
}
function drawDetail() {
  const el=$('detail');el.replaceChildren();
  if (!selected) {el.textContent='点击一条跃迁，查看偶极矩、自发辐射速率和计算来源。';return;}
  const t=selected;
  const title=document.createElement('strong');title.textContent=`${t.upper} → ${t.lower}`;el.appendChild(title);
  const grid=document.createElement('div');grid.className='detail-grid';
  for (const str of [`λ = ${format(t.lambda_nm,8)} nm`,`|D| = ${dipole(t)}`,`γ = ${gamma(t)}`]) {const span=document.createElement('span');span.textContent=str;grid.appendChild(span);} el.appendChild(grid);
  const info=document.createElement('p');info.textContent=`${sourceLabel(t)}。${t.dipole_reference}。${t.dipole_source_comment}${t.dipole_uncertainty_au!==null?`；文献给出的 |D| 绝对误差估计：${format(t.dipole_uncertainty_au)} ea₀`: '；未提供可信的不确定度'}。`;el.appendChild(info);
  if (t.dipole_reference_doi) {
    const url=t.dipole_reference_doi.startsWith('http')?t.dipole_reference_doi:'https://doi.org/'+t.dipole_reference_doi;
    if (/^https?:\/\//.test(url)) {const a=document.createElement('a');a.href=url;a.textContent='查看文献';a.target='_blank';a.rel='noopener';el.appendChild(a);}
  }
  const note=document.createElement('p');note.className='note';note.textContent=`能量审计：${t.audit_status}。γ 使用原图波长和上述 |D| 计算；未包含黑体辐射、超精细分支和介质环境修正。`;el.appendChild(note);
}
for (const id of ['grp','lev','axis','metric','dipoleUnit','labels']) $(id).addEventListener('change',draw);
// Update while typing, so leaving a wavelength field does not replace a row
// between pointer-down and click when the user selects a transition.
for (const id of ['min','max']) $(id).addEventListener('input',draw);
$('clear').onclick=()=>{$('grp').value='all';$('lev').value='all';$('min').value='';$('max').value='';selected=null;draw();};
$('showQr').onclick=()=>$('qrDialog').showModal();
$('closeQr').onclick=()=>$('qrDialog').close();
$('copyView').onclick=async()=>{
  const url=viewUrl().href;
  $('sharePanel').hidden=false;
  $('shareLink').value=url;
  // The input also provides a manual copy path when clipboard access is denied.
  $('shareStatus').textContent='复制这个网址，可在其他设备打开相同视图。';
  try {
    if(!navigator.clipboard?.writeText)throw new Error('Clipboard unavailable');
    await navigator.clipboard.writeText(url);
    $('shareStatus').textContent='已复制。打开此链接即可恢复当前筛选、显示参数和选中跃迁。';
  } catch {
    $('shareLink').focus();$('shareLink').select();
    $('shareStatus').textContent='请复制下方已选中的网址，可在其他设备打开相同视图。';
  }
};
addEventListener('popstate',()=>{
  for(const [id,value] of Object.entries(viewDefaults))$(id).value=value;
  selected=null;readView();draw();
});
function download(text,name,type) {
  const url=URL.createObjectURL(new Blob([text],{type}));const a=document.createElement('a');a.href=url;a.download=name;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
$('exportCsv').onclick=()=>{
  const cols=Object.keys(T[0]);
  const quote=v=>'"'+String(v??'').replaceAll('"','""')+'"';
  download('\ufeff'+[cols.map(quote).join(','),...visible.map(t=>cols.map(k=>quote(t[k])).join(','))].join('\r\n'),`Rb87_n${maxN}_E1_filtered.csv`,'text/csv;charset=utf-8');
};
$('exportSvg').onclick=()=>{
  const copy=$('plot').cloneNode(true);copy.setAttribute('xmlns',NS);
  copy.setAttribute('width',String(plotWidth));copy.setAttribute('height','800');copy.setAttribute('font-family','system-ui, sans-serif');
  copy.style.background='white';
  const footer=document.createElementNS(NS,'text');footer.setAttribute('x','20');footer.setAttribute('y','778');footer.setAttribute('font-size','12');footer.textContent=`${$('grp').selectedOptions[0].text} · ${$('lev').selectedOptions[0].text} · ${$('metric').selectedOptions[0].text} · ${visible.length} 条跃迁；γ: 2π × Hz，|D|: ${$('dipoleUnit').value==='D2'?'D₂':'ea₀'}`;copy.appendChild(footer);
  download(new XMLSerializer().serializeToString(copy),`Rb87_n${maxN}_E1_current.svg`,'image/svg+xml;charset=utf-8');
};
draw();
