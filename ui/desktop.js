// TelaDrop desktop window. Same engine and API as beta 9 (/api/state, /api/command); new look.
'use strict';
const $=id=>document.getElementById(id);
const APP=document.querySelector('.app');

// ---- connection --------------------------------------------------------------
const supplied=new URLSearchParams(location.search).get('token');
if(supplied){sessionStorage.setItem('teladrop-token',supplied);history.replaceState(null,'',location.pathname)}
const token=supplied||sessionStorage.getItem('teladrop-token');
async function send(d){
  const r=await fetch('/api/command',{method:'POST',cache:'no-store',
    headers:{'Content-Type':'application/json','X-TelaDrop-Token':token},body:JSON.stringify(d)});
  const j=await r.json().catch(()=>({}));
  if(!r.ok)throw Error(j.error||'O PC não aceitou o comando.');
  return j}
function friendly(e){const m=String(e&&e.message||e);
  return /fetch|network|Failed/i.test(m)?'O TelaDrop do PC não respondeu. Ele está aberto?':m}
async function act(d,ok){try{const out=await send(d);if(ok)toast(ok[0],ok[1]);refresh();return out}
  catch(e){toast('Não deu certo',friendly(e));refresh()}}

// ---- glass and water -----------------------------------------------------------
// Light frost only: the regular material blurs before it refracts, and bending a blur is invisible.
LiquidGlass.materials.regular.blur=1.2;
LiquidGlass.materials.regular.dark.fillOpacity=0.10;
LiquidGlass.materials.regular.light.fillOpacity=0.10;
LiquidGlass.init();
const water=AquaBackground.mount($('water'),{theme:'dark',intensity:0.75});
const local=(k,v)=>{try{if(v===undefined)return localStorage.getItem(k);localStorage.setItem(k,v)}catch(e){return null}};

// ---- state ---------------------------------------------------------------------
let S={players:[],monitors:[],detected_monitors:[],jobs:[]},busy=false,again=false,lastNotice=null,tick=0;
async function refresh(){
  if(busy){again=true;return}busy=true;
  try{
    const r=await fetch('/api/state?desktop=1',{headers:{'X-TelaDrop-Token':token},cache:'no-store'});
    if(!r.ok)throw Error('Conexão recusada');
    const next=await r.json();
    const before=new Set(S.players.map(p=>p.id));
    S=next;
    S.players.filter(p=>!before.has(p.id)&&before.size+S.players.length>0&&initial===false)
      .forEach(p=>toast('Vídeo na tela',where(p)));
    initial=false;
    if(S.notice&&S.notice!==lastNotice)toast('TelaDrop',S.notice);lastNotice=S.notice;
    render()}
  catch(e){$('device-t').textContent='PC sem resposta';$('device').dataset.on='false'}
  finally{busy=false;if(again){again=false;queueMicrotask(refresh)}}}
let initial=true;
setInterval(refresh,1000);setInterval(()=>tick++,4000);

const sel=()=>S.players.find(p=>p.id===S.selected)||S.players[0]||null;
const monIndex=id=>S.monitors.findIndex(m=>m.id===id);
function where(p){const i=monIndex(p.monitor);
  return (i>=0?'Tela '+(i+1):'Tela')+(p.area==='full'?' · tela inteira':' · região '+(+p.area+1))}
const fmt=t=>{t=Math.max(0,Math.floor(t||0));const h=t/3600|0,m=(t%3600)/60|0,s=t%60;
  return (h?h+':'+String(m).padStart(2,'0'):m)+':'+String(s).padStart(2,'0')};
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

// ---- theme colour (preview_color, as in beta 9) ----------------------------------
function applyAccent(hex){
  if(!/^#[0-9a-f]{6}$/i.test(hex||''))return;
  const n=parseInt(hex.slice(1),16),r=n>>16,g=n>>8&255,b=n&255,ink=(r*299+g*587+b*114)/1000>150?'#04131A':'#FFFFFF';
  const st=document.documentElement.style;
  st.setProperty('--td-accent',hex);st.setProperty('--td-accent-rgb',`${r} ${g} ${b}`);st.setProperty('--td-accent-ink',ink)}

// ---- render ----------------------------------------------------------------------
function render(){
  applyAccent(S.preview_color);
  const online=!!S.phone_online;
  $('device').dataset.on=online;
  $('device-t').textContent=online?'Celular conectado':S.paired?'Celular desconectado':'Nenhum celular';
  $('version').textContent='TelaDrop '+(S.version||'').replace('-',' ');
  $('auto-take').checked=S.auto_takeover===true;$('startup').checked=S.startup===true;
  $('apk-link').hidden=!S.apk_available;
  paintSteps();paintScreens();paintRail();paintNow();
  if($('sheetw').dataset.open==='true')paintPrefs(false);
}
function paintSteps(){
  const steps=[['Parear o celular',!!S.paired],['Mandar um vídeo para a tela',S.players.length>0],
               ['Dividir uma tela em regiões',S.monitors.some(m=>m.grid!=='full')]];
  $('steps').innerHTML=steps.map(([t,d],i)=>`<li data-done="${d}"><b>${d?'✓':i+1}</b>${t}</li>`).join('')}

// Monitors in their real proportions; each grid cell is a region, full-screen players cover it.
const vertical=m=>m.rect[3]>m.rect[2];
const inches=m=>{const e=(S.display_profile?.screens||{})[m.id]||{},w=m.rect[2],h=m.rect[3],
  ratio=Math.max(w,h)/Math.min(w,h),size=e.size||27,short=size/Math.sqrt(1+ratio*ratio);
  return vertical(m)?{w:short,h:short*ratio}:{w:short*ratio,h:short}};
function occupant(m,area){return S.players.find(p=>p.monitor===m.id&&p.area===area)}
function cellsOf(m){
  const full=occupant(m,'full');
  if(full||m.grid==='full')return [{area:'full',box:[0,0,1,1],p:full||null}];
  return (m.layouts[m.grid]||[[0,0,1,1]]).map((box,j)=>({area:String(j),box,p:occupant(m,String(j))||null}))}
function art(p){
  if(p.backend!=='web')return `<img class="thumb-img" alt="" src="/api/thumbnail?id=${encodeURIComponent(p.id)}&v=${tick}" onerror="this.remove()">`;
  return `<div class="art ${p.platform==='twitch'?'art-2':'art-1'}"></div><div class="scan"></div>`}
function paintScreens(){
  const el=$('screens'),selId=sel()?.id;
  el.style.alignItems={top:'flex-start',center:'center',bottom:'flex-end'}[S.display_profile?.align]||'flex-start';
  // never rebuild under the pointer: a drag in progress would lose its element
  if(drag)return;
  const html=S.monitors.map((m,i)=>{
    const cs=cellsOf(m),split=cs.length>1;
    return `<div class="td-screen" data-m="${esc(m.id)}" style="flex:0 1 ${Math.round(inches(m).w*20)}px">
      <div class="td-screen-frame${split?' split':''}" style="aspect-ratio:${m.rect[2]}/${m.rect[3]}">`+
      cs.map(c=>{const [x,y,w,h]=c.box,inset=split?7:0;
        return `<div class="cell${c.p?'':' empty'}" data-m="${esc(m.id)}" data-a="${c.area}" data-sel="${!!c.p&&c.p.id===selId}"
          style="left:calc(${x*100}% + ${inset}px);top:calc(${y*100}% + ${inset}px);width:calc(${w*100}% - ${inset*2}px);height:calc(${h*100}% - ${inset*2}px)">`+
          (c.p?art(c.p)+(c.p.is_live?'<span class="badge-live"><i></i>AO VIVO</span>':'')
              +(c.p.playing?'':'<span class="paused"><svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z" fill="currentColor"/></svg></span>')
              +(c.p.error?`<span class="err">${esc(c.p.error)}</span>`:'')
              +`<span class="cell-title">${esc(c.p.title||'Vídeo')}</span>`
            :`<div class="empty-hint">${isDefault(m,c.area)?'<span class="next">Próximo vídeo aqui</span>':
              '<svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M12 3v12M8 11l4 4 4-4M4 19h16"/></svg><span>Solte um vídeo aqui</span>'}</div>`)
          +'</div>'}).join('')+
      `</div><div class="td-screen-label"><span class="td-dot"></span>Tela ${i+1} · ${m.rect[2]}×${m.rect[3]}</div></div>`}).join('');
  if(el.dataset.h===html)return;
  el.dataset.h=html;el.innerHTML=html;wireCells();requestAnimationFrame(paintPanes)}
const isDefault=(m,area)=>Array.isArray(S.default)&&S.default[0]===m.id&&String(S.default[1])===area;

// Empty regions are panes of liquid glass. The glass must live outside the content layer to
// refract it, so each pane is laid over its region; panes ignore the pointer.
function paintPanes(){
  const box=$('panes'),lr=box.getBoundingClientRect(),empty=[...document.querySelectorAll('.cell.empty')];
  const keys=empty.map(c=>c.dataset.m+':'+c.dataset.a+':'+c.textContent.trim()).join(',');
  if(box.dataset.keys!==keys){box.dataset.keys=keys;box.innerHTML='';
    empty.forEach(c=>{const p=document.createElement('div');p.className='glass pane';
      p.setAttribute('data-glass-bezel','22');p.setAttribute('data-glass-refraction','75');
      p.setAttribute('data-glass-magnify','1.08');p.setAttribute('data-glass-dispersion','0.06');
      p.innerHTML=c.querySelector('.empty-hint').outerHTML;box.append(p);LiquidGlass.apply(p)})}
  empty.forEach((c,n)=>{const r=c.getBoundingClientRect(),p=box.children[n];if(!p)return;
    Object.assign(p.style,{left:r.left-lr.left+'px',top:r.top-lr.top+'px',width:r.width+'px',height:r.height+'px'});
    // small regions keep only the arrow; very small ones are just glass
    p.dataset.size=r.width<64||r.height<44?'tiny':r.width<140||r.height<84?'small':'';
    p.classList.toggle('over',c.classList.contains('over'))})}
addEventListener('resize',()=>requestAnimationFrame(paintPanes));
document.querySelector('.stage').addEventListener('transitionend',()=>requestAnimationFrame(paintPanes));

// ---- regions: select, move, set the next destination, drop files -----------------
let drag=null,previewKey=null,previewAt=0;
function preview(t){const k=t?t.m+':'+t.a:'';const now=performance.now();
  if(k===previewKey&&now-previewAt<1000)return;previewKey=k;previewAt=now;
  send(t?{action:'preview',monitor:t.m,area:t.a}:{action:'cancel'}).catch(()=>{})}
function cellAt(x,y){return document.elementsFromPoint(x,y).find(e=>e.classList&&e.classList.contains('cell'))}
function wireCells(){
  document.querySelectorAll('#screens .cell').forEach(c=>{
    const m=c.dataset.m,a=c.dataset.a,p=S.players.find(p=>p.monitor===m&&p.area===a);
    c.onpointerdown=e=>{if(e.button!==0)return;
      drag={from:c,p,x:e.clientX,y:e.clientY,moved:false,over:null};c.setPointerCapture(e.pointerId)};
    c.onpointermove=e=>{if(!drag||drag.from!==c)return;
      if(!drag.moved&&Math.hypot(e.clientX-drag.x,e.clientY-drag.y)<6)return;
      if(!drag.p)return;           // empty regions are not dragged
      drag.moved=true;c.classList.add('dragging-src');
      const t=cellAt(e.clientX,e.clientY);
      if(drag.over&&drag.over!==t)drag.over.classList.remove('over');
      drag.over=t&&t!==c?t:null;if(drag.over)drag.over.classList.add('over');
      preview(drag.over?{m:drag.over.dataset.m,a:drag.over.dataset.a}:null);requestAnimationFrame(paintPanes)};
    c.onpointerup=async e=>{if(!drag||drag.from!==c)return;const d=drag;drag=null;
      c.classList.remove('dragging-src');if(d.over)d.over.classList.remove('over');
      if(d.moved&&d.p&&d.over){
        await act({action:'move',id:d.p.id,monitor:d.over.dataset.m,area:d.over.dataset.a},['Vídeo movido','']);
        send({action:'cancel'}).catch(()=>{})}
      else if(d.moved){send({action:'cancel'}).catch(()=>{})}
      else if(p){await act({action:'select',id:p.id})}
      else{await act({action:'default',monitor:m,area:a},['Próximo vídeo vai para cá','Ele aparece nessa região quando chegar'])}};
    c.onpointercancel=()=>{if(drag&&drag.from===c){drag=null;c.classList.remove('dragging-src');send({action:'cancel'}).catch(()=>{})}};
    c.oncontextmenu=e=>{e.preventDefault();if(p){act({action:'select',id:p.id});openMenu(p,e.clientX,e.clientY)}};
    // a file dragged from the Explorer straight onto a region
    c.ondragover=e=>{if(e.dataTransfer?.types?.includes('Files')){e.preventDefault();c.classList.add('over');requestAnimationFrame(paintPanes)}};
    c.ondragleave=()=>{c.classList.remove('over');requestAnimationFrame(paintPanes)};
    c.ondrop=e=>{e.preventDefault();c.classList.remove('over');const f=e.dataTransfer.files[0];if(f)upload(f,m,a)}})}
async function upload(file,m,a){
  toast('Enviando arquivo',file.name);
  try{const r=await fetch(`/api/upload?desktop=1&monitor=${encodeURIComponent(m)}&area=${encodeURIComponent(a)}`,
      {method:'POST',headers:{'X-TelaDrop-Token':token,'X-File-Name':encodeURIComponent(file.name)},body:file});
    const j=await r.json().catch(()=>({}));if(!r.ok)throw Error(j.error||'Falha ao enviar.');
    toast('Arquivo na tela',file.name);refresh()}
  catch(e){toast('Não deu certo',friendly(e))}}

// ---- right-click menu on a region: the video's own speed, quality, volume -----------
const RATES=[.5,.75,1,1.25,1.5,2];
function openMenu(p,x,y){
  const m=$('vmenu'),q=p.qualities||[];
  m.innerHTML=`<div class="vm-g"><span class="td-eyebrow">Velocidade</span><div class="vm-row">`+
    RATES.map(r=>`<button data-r="${r}" aria-pressed="${p.rate===r}">${String(r).replace('.',',')}×</button>`).join('')+'</div></div>'+
    (q.length?`<div class="vm-g"><span class="td-eyebrow">Qualidade</span><div class="vm-row">`+
      q.map(o=>`<button data-q="${esc(o.id)}" aria-pressed="${p.quality===o.id}">${esc(o.label)}</button>`).join('')+'</div></div>':'')+
    `<div class="vm-g"><span class="td-eyebrow">Volume · ${p.volume}%</span><div class="lg-slider"><input type="range" min="0" max="100" value="${p.volume}" id="vmv" aria-label="Volume"></div></div>
     <button class="vm-off" data-off>Encerrar este vídeo</button>`;
  m.querySelectorAll('[data-r]').forEach(b=>b.onclick=()=>{act({action:'rate',id:p.id,value:+b.dataset.r});closeMenu()});
  m.querySelectorAll('[data-q]').forEach(b=>b.onclick=()=>{act({action:'quality',id:p.id,value:b.dataset.q});closeMenu()});
  m.querySelector('#vmv').onchange=e=>act({action:'volume',id:p.id,value:+e.target.value});
  m.querySelector('[data-off]').onclick=()=>{act({action:'close',id:p.id},['Vídeo encerrado',p.title||'']);closeMenu()};
  m.style.left=Math.min(x,innerWidth-250)+'px';m.style.top=Math.min(y,innerHeight-330)+'px';m.dataset.open='true'}
function closeMenu(){$('vmenu').dataset.open=''}
addEventListener('pointerdown',e=>{if($('vmenu').dataset.open==='true'&&!e.target.closest('#vmenu'))closeMenu()},true);
addEventListener('keydown',e=>{if(e.key==='Escape'){closeMenu();closeCaps(null);$('pairw').dataset.open='false'}});

// ---- rail: playing now, being prepared, what the bubble found -----------------------
function paintRail(){
  const selId=sel()?.id,jobs=(S.jobs||[]).filter(j=>!['done','error','cancelled'].includes(j.status));
  let h=S.players.map(p=>`<button class="rail-row" data-id="${esc(p.id)}" aria-current="${p.id===selId}">
      <span class="th">${p.backend!=='web'?`<img alt="" src="/api/thumbnail?id=${encodeURIComponent(p.id)}&v=${tick}" onerror="this.remove()">`:''}</span>
      <span><b>${esc(p.title||'Vídeo')}</b><small>${esc(where(p))}${p.playing?'':' · pausado'}</small></span></button>`).join('');
  if(jobs.length)h+='<div class="rail-sub">Preparando</div>'+jobs.map(j=>`<div class="rail-row" aria-disabled="true">
      <span class="th"></span><span><b>${esc(j.title||j.message||'Vídeo')}</b><small>Preparando<span class="jobdots"><i></i><i></i><i></i></span></small></span></div>`).join('');
  const d=S.detected_video;
  if(d&&(d.uri||typeof d==='string'))h+=`<div class="rail-sub">Encontrado no PC</div><div class="rail-row" style="display:block">
      <b>${esc(d.title||d.uri||d)}</b><small>A bolha achou este vídeo. Mande para a região escolhida ou a próxima livre.</small>
      <button class="send-btn" id="send-detected">Mandar para a tela</button></div>`;
  if(!h)h=`<p class="rail-empty">Nada tocando ainda.<br>Compartilhe um vídeo pelo celular, use <b>Transmitir</b> num app, ou arraste um arquivo do PC para uma região.</p>`;
  const list=$('rail');if(list.dataset.h===h)return;list.dataset.h=h;list.innerHTML=h;
  list.querySelectorAll('button.rail-row').forEach(b=>b.onclick=()=>act({action:'select',id:b.dataset.id}));
  const sd=$('send-detected');if(sd)sd.onclick=()=>{
    const dest=Array.isArray(S.default)?S.default:freeSpot();
    act({action:'desktop_open',uri:d.uri||d,monitor:dest?.[0],area:dest?.[1]},['Preparando o vídeo','Ele aparece na tela em instantes'])}}
function freeSpot(){for(const m of S.monitors)for(const c of cellsOf(m))if(!c.p)return [m.id,c.area];return null}

// ---- player capsules: the selected video -------------------------------------------
let seeking=false;
function paintNow(){
  const p=sel();$('playerbar').dataset.empty=!p;
  if(!p){$('t-cur').textContent='0:00';$('t-dur').textContent='0:00';return}
  $('play').setAttribute('aria-label',p.playing?'Pausar':'Continuar');$('play').title=$('play').getAttribute('aria-label');
  $('play').querySelector('svg').innerHTML=p.playing?'<rect x="6" y="4.5" width="4" height="15" rx="1.4" fill="currentColor"/><rect x="14" y="4.5" width="4" height="15" rx="1.4" fill="currentColor"/>'
    :'<path d="M7 4.8v14.4c0 .8.9 1.3 1.6.9l11.3-7.2c.6-.4.6-1.3 0-1.7L8.6 3.9C7.9 3.5 7 4 7 4.8z" fill="currentColor"/>';
  const seek=$('seek');seek.max=Math.max(1,p.duration||1);seek.disabled=!p.seekable;
  if(!seeking)seek.value=p.time||0;
  $('t-cur').textContent=p.is_live?'AO VIVO':fmt(p.time);$('t-dur').textContent=p.is_live?'':fmt(p.duration);
  $('speed').querySelector('.cap-v').textContent=String(p.rate).replace('.',',')+'×';
  $('quality').parentElement.hidden=!(p.qualities&&p.qualities.length);
  const ql=(p.qualities||[]).find(q=>q.id===p.quality);$('quality').querySelector('.cap-v').textContent=ql?ql.label.replace(/\s.*$/,''):'Auto';
  if($('vol').dataset.open!=='true'){$('volr').value=p.volume;$('volv').textContent=p.volume;$('volr').style.setProperty('--f',p.volume+'%')}
  $('fullbar').setAttribute('aria-pressed',p.area==='full')}
$('play').onclick=()=>{const p=sel();if(p)act({action:p.playing?'pause':'play',id:p.id})};
const seekEl=$('seek');
seekEl.addEventListener('pointerdown',()=>seeking=true);
seekEl.addEventListener('input',()=>{seeking=true;$('t-cur').textContent=fmt(seekEl.value)});
seekEl.addEventListener('change',async()=>{const p=sel();if(p)await act({action:'seek',id:p.id,value:+seekEl.value});seeking=false});
// "tela inteira": the video takes the whole monitor, and goes back to its region on the second press
const lastArea=new Map();
$('fullbar').onclick=()=>{const p=sel();if(!p)return;
  if(p.area==='full'){const back=lastArea.get(p.id);if(back)act({action:'move',id:p.id,monitor:p.monitor,area:back})}
  else{lastArea.set(p.id,p.area);act({action:'move',id:p.id,monitor:p.monitor,area:'full'})}};

// speed, quality and volume grow out of their own capsule
function closeCaps(except){['vol','speed','quality'].forEach(id=>{if(id!==except){
  $(id).dataset.open='false';$(id==='vol'?'volb':id+'b').setAttribute('aria-expanded','false')}})}
function toggleCap(id){const open=$(id).dataset.open!=='true';closeCaps(open?id:null);
  $(id).dataset.open=open;$(id==='vol'?'volb':id+'b').setAttribute('aria-expanded',open);return open}
function pickList(id,items,cur,on){const list=$(id).querySelector('.pick-list');
  list.innerHTML=items.map(([v,t])=>`<button data-v="${esc(v)}" aria-pressed="${String(cur)===String(v)}">${esc(t)}</button>`).join('');
  list.querySelectorAll('button').forEach(b=>b.onclick=e=>{e.stopPropagation();$(id).dataset.open='false';on(b.dataset.v)})}
$('speedb').onclick=e=>{e.stopPropagation();const p=sel();if(!p||!toggleCap('speed'))return;
  pickList('speed',[.5,1,1.5,2].map(r=>[r,String(r).replace('.',',')+'×']),p.rate,v=>act({action:'rate',id:p.id,value:+v}))};
$('qualityb').onclick=e=>{e.stopPropagation();const p=sel();if(!p||!toggleCap('quality'))return;
  pickList('quality',(p.qualities||[]).slice(0,4).map(q=>[q.id,q.label.replace(/\s.*$/,'')]),p.quality,v=>act({action:'quality',id:p.id,value:v}))};
$('volb').onclick=e=>{e.stopPropagation();const p=sel();if(!p)return;toggleCap('vol')};
let volTimer;
$('volr').oninput=e=>{const p=sel();if(!p)return;const v=+e.target.value;$('volv').textContent=v;e.target.style.setProperty('--f',v+'%');
  clearTimeout(volTimer);volTimer=setTimeout(()=>act({action:'volume',id:p.id,value:v}),120)};
addEventListener('pointerdown',e=>{if(!e.target.closest('.volcap'))closeCaps(null)},true);

// ---- toast ---------------------------------------------------------------------------
let toastTimer;
function toast(t,d){$('notice-t').textContent=t;$('notice-d').textContent=d||'';const n=$('notice');
  n.dataset.show='true';clearTimeout(toastTimer);toastTimer=setTimeout(()=>n.dataset.show='false',2600)}

// ---- pairing ----------------------------------------------------------------------------
$('qr').onclick=async()=>{$('pairw').dataset.open='true';
  try{const r=await fetch('/api/pair/qr',{headers:{'X-TelaDrop-Token':token},cache:'no-store'});
    if(!r.ok)throw Error(await r.text());$('pair-qr').src=URL.createObjectURL(await r.blob())}
  catch(e){toast('QR Code indisponível',friendly(e))}
  $('apk-link').href='/download/android?token='+encodeURIComponent(token)};
$('close-pair').onclick=()=>$('pairw').dataset.open='false';
$('pairw').onclick=e=>{if(e.target===$('pairw'))$('pairw').dataset.open='false'};

// ---- theme ---------------------------------------------------------------------------------
document.querySelectorAll('.glass').forEach(el=>el.dataset.base=el.getAttribute('data-glass')||'regular');
function setTheme(t){document.documentElement.dataset.theme=t;document.documentElement.setAttribute('data-glass-appearance',t);
  document.querySelectorAll('.glass').forEach(el=>{const v=t==='light'?'regular':(el.dataset.base||'regular');
    if(v==='regular')el.removeAttribute('data-glass');else el.setAttribute('data-glass',v);LiquidGlass.apply(el)});
  water&&water.setTheme(t);LiquidGlass.refresh();local('teladrop-theme',t);
  $('mode').querySelectorAll('[role=tab]').forEach((b,i)=>b.setAttribute('aria-selected',i===(t==='light'?0:1)))}
$('theme').onclick=()=>setTheme(document.documentElement.dataset.theme==='dark'?'light':'dark');
$('mode').addEventListener('lg:change',e=>setTheme(e.detail.index===0?'light':'dark'));
$('motion').onchange=e=>{water&&water.setMotion(e.target.checked);local('teladrop-motion',e.target.checked?'1':'0')};
$('inten').oninput=e=>{water&&water.setIntensity(e.target.value/100);local('teladrop-water',e.target.value)};
if(local('teladrop-theme')==='light')setTheme('light');
if(local('teladrop-motion')==='0'){$('motion').checked=false;water&&water.setMotion(false)}
if(local('teladrop-water')){$('inten').value=local('teladrop-water');water&&water.setIntensity(+local('teladrop-water')/100)}
const SWATCHES=['#FF5C4D','#36CFE0','#7C6CFF','#2ED47A','#FFB020','#FF4FA3'];
function paintSwatches(){const cur=(S.preview_color||'').toUpperCase();
  $('swatches').innerHTML=SWATCHES.map(c=>`<button style="--c:${c}" data-c="${c}" aria-label="Cor ${c}" aria-pressed="${cur===c}"></button>`).join('')+
    `<label title="Outra cor"><input type="color" id="color-any" value="${S.preview_color||'#FF5C4D'}" aria-label="Escolher outra cor"></label>`;
  $('swatches').querySelectorAll('button').forEach(b=>b.onclick=()=>act({action:'preview_color',value:b.dataset.c}));
  $('color-any').onchange=e=>act({action:'preview_color',value:e.target.value})}

// ---- behaviour -------------------------------------------------------------------------------
$('auto-take').onchange=e=>act({action:'auto_takeover',value:e.target.checked});
$('startup').onchange=e=>act({action:'startup',value:e.target.checked});
$('close-all').onclick=()=>{if(confirm('Encerrar todos os vídeos das telas?'))act({action:'close_all'},['Vídeos encerrados',''])};

// ---- preferences: the display profile and grids of beta 9 ------------------------------------
let draft=null,which=null;
const GRID_NAMES={full:'Tela inteira','2h':'2 colunas','3h':'3 colunas','4':'4 regiões','2v':'2 linhas','3v':'3 linhas',wide3:'Principal + 3',center4:'Centro + 4'};
const MODES=[['auto','Automática'],['h','Lado a lado'],['v','Empilhados'],['custom','Livre']];
const ALIGN=m=>[['top',m==='v'?'Esquerda':'Topo'],['center','Centro'],['bottom',m==='v'?'Direita':'Base']];
function openPrefs(){draft=JSON.parse(JSON.stringify(S.display_profile||{count:0,order:[],mode:'auto',align:'top',screens:{}}));
  which=which&&S.detected_monitors.some(m=>m.id===which)?which:(sel()?.monitor||S.monitors[0]?.id||S.detected_monitors[0]?.id);
  $('sheetw').dataset.open='true';APP.dataset.sheet='true';paintPrefs(true)}
$('gear').onclick=openPrefs;
$('close-sheet').onclick=()=>{$('sheetw').dataset.open='false';APP.dataset.sheet=''};
const dm=()=>S.detected_monitors||[];
const entry=id=>(draft.screens[id]=draft.screens[id]||{size:27,orientation:'auto'});
const isVert=m=>{const o=entry(m.id).orientation;return o==='v'||(o==='auto'&&m.rect[3]>m.rect[2])};
function inchBox(m){const w=m.rect[2],h=m.rect[3],r=Math.max(w,h)/Math.min(w,h),s=entry(m.id).size/Math.sqrt(1+r*r);
  return isVert(m)?{w:s,h:s*r}:{w:s*r,h:s}}
function activeIds(){const ids=draft.order.length?draft.order.filter(i=>dm().some(m=>m.id===i)):dm().map(m=>m.id);
  dm().forEach(m=>{if(!ids.includes(m.id))ids.push(m.id)});draft.order=ids;return ids.slice(0,draft.count||ids.length)}
function layout(){const ms=activeIds().map(id=>dm().find(m=>m.id===id)),boxes=ms.map(m=>({m,...inchBox(m)}));
  if(draft.mode==='custom'){let along=0;boxes.forEach(b=>{const p=entry(b.m.id).position;
    if(Array.isArray(p)){b.x=p[0];b.y=p[1]}else{b.x=along;b.y=0}along+=b.w+.8});return boxes}
  const vert=draft.mode==='v',span=Math.max(...boxes.map(b=>vert?b.w:b.h));let run=0;
  boxes.forEach(b=>{const own=vert?b.w:b.h,off=draft.align==='center'?(span-own)/2:draft.align==='bottom'?span-own:0;
    if(vert){b.x=off;b.y=run;run+=b.h+.8}else{b.x=run;b.y=off;run+=b.w+.8}});return boxes}
const overlap=bs=>bs.some((a,i)=>bs.some((b,j)=>j>i&&a.x<b.x+b.w-.01&&b.x<a.x+a.w-.01&&a.y<b.y+b.h-.01&&b.y<a.y+a.h-.01));
function seg(id,opts,cur,on){const el=$(id);
  el.innerHTML=opts.map(([v,t])=>`<button data-v="${esc(v)}" aria-pressed="${String(cur)===String(v)}">${t}</button>`).join('');
  el.querySelectorAll('button').forEach(b=>b.onclick=()=>on(b.dataset.v))}
const MON_ICON=n=>`<svg viewBox="0 0 ${n*16+4} 16" width="${n*14+4}" height="14" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">`+
  Array.from({length:n},(_,i)=>`<rect x="${i*16+2}" y="2.5" width="13" height="9" rx="1.6"/><path d="M${i*16+6} 13.5h5"/>`).join('')+'</svg>';
let mapScale=1;
function paintPrefs(full){
  if(!draft)return;
  const total=dm().length;
  seg('count',[1,2,3].filter(n=>n<=Math.max(1,total)).map(n=>[n,MON_ICON(n)+`<span>${n} tela${n>1?'s':''}</span>`]),
    draft.count||total,v=>{draft.count=+v===total?0:+v;paintPrefs(true)});
  $('count').classList.add('big');
  seg('mode-seg',MODES,draft.mode,v=>{draft.mode=v;paintPrefs(true)});
  seg('align-seg',ALIGN(draft.mode),draft.align,v=>{draft.align=v;if(draft.mode==='custom'||draft.mode==='auto')draft.mode='h';paintPrefs(true)});
  const m=dm().find(m=>m.id===which)||dm()[0];if(!m)return;which=m.id;
  const ids=activeIds(),pos=ids.indexOf(m.id);
  $('mon-name').textContent=(pos>=0?'Tela '+(pos+1):'Oculta')+' · Monitor '+(dm().indexOf(m)+1)+(m.primary?' (principal)':'');
  $('mon-res').textContent=m.rect[2]+' × '+m.rect[3];
  $('mon-prev').disabled=pos<=0;$('mon-next').disabled=pos<0||pos>=ids.length-1;
  const sz=entry(m.id).size,n=v=>v.toFixed(1).replace('.',',');
  $('ruler').innerHTML=`<span>${n(sz-.1)}</span><b>${String(+sz.toFixed(1)).replace('.',',')}</b><span>${n(sz+.1)}</span>`;
  seg('orient',[['auto','Automática'],['h','Horizontal'],['v','Vertical']],entry(m.id).orientation,v=>{entry(m.id).orientation=v;paintPrefs(true)});
  paintMap();
  // grids come from the real monitor and the engine's own rules
  const live=S.monitors.find(x=>x.id===m.id)||S.detected_monitors.find(x=>x.id===m.id);
  $('div-head').textContent='Monitor '+(dm().indexOf(m)+1)+' · '+m.rect[2]+'×'+m.rect[3];
  const grids=Object.keys(live.layouts||{full:[[0,0,1,1]]}),cur=live.grid;
  $('divide').innerHTML=grids.map(g=>`<button class="divbub" data-g="${g}" aria-pressed="${g===cur}">
      <svg viewBox="0 0 ${vertical(live)?32:54} ${vertical(live)?54:32}" aria-hidden="true">${(live.layouts[g]||[]).map(([x,y,w,h])=>{
        const W=vertical(live)?32:54,H=vertical(live)?54:32;
        return `<rect class="z" x="${x*W+1.6}" y="${y*H+1.6}" width="${w*W-3.2}" height="${h*H-3.2}" rx="3"/>`}).join('')}</svg>
      <span>${GRID_NAMES[g]||g}</span></button>`).join('');
  $('divide').querySelectorAll('.divbub').forEach(b=>b.onclick=()=>act({action:'grid',monitor:m.id,value:b.dataset.g},['Divisão alterada',GRID_NAMES[b.dataset.g]||'']));
  if(full)paintSwatches()}
function paintMap(){
  const el=$('map'),bs=layout(),pad=10;if(!bs.length){el.innerHTML='';return}
  const minX=Math.min(...bs.map(b=>b.x)),minY=Math.min(...bs.map(b=>b.y));
  const w=Math.max(...bs.map(b=>b.x+b.w))-minX,h=Math.max(...bs.map(b=>b.y+b.h))-minY,box=el.getBoundingClientRect();
  mapScale=Math.min((box.width-pad*2)/w,(box.height-pad*2)/h);
  const ox=(box.width-w*mapScale)/2-minX*mapScale,oy=(box.height-h*mapScale)/2-minY*mapScale;
  el.innerHTML=bs.map((b,i)=>`<div class="mon" data-id="${esc(b.m.id)}" aria-current="${b.m.id===which}"
      style="left:${b.x*mapScale+ox}px;top:${b.y*mapScale+oy}px;width:${b.w*mapScale}px;height:${b.h*mapScale}px">
      <span>${i+1}<small>${String(+entry(b.m.id).size.toFixed(1)).replace('.',',')}"</small></span></div>`).join('');
  const bad=overlap(bs);el.dataset.bad=bad;
  $('map-note').textContent=bad?'Os monitores estão sobrepostos. Separe-os antes de salvar.':'Clique numa tela para ajustá-la. Arraste para reposicionar, sem sobrepor.';
  el.querySelectorAll('.mon').forEach(node=>{const id=node.dataset.id;
    node.onpointerdown=e=>{which=id;const b=bs.find(b=>b.m.id===id),st={x:e.clientX,y:e.clientY,ox:b.x,oy:b.y};let moved=false;
      paintPrefs(false);
      const mv=ev=>{const dx=ev.clientX-st.x,dy=ev.clientY-st.y;if(!moved&&Math.hypot(dx,dy)<4)return;
        if(!moved){moved=true;if(draft.mode!=='custom'){layout().forEach(q=>entry(q.m.id).position=[q.x,q.y]);draft.mode='custom'}}
        const x=st.ox+dx/mapScale,y=st.oy+dy/mapScale;
        entry(id).position=[Math.max(-300,Math.min(300,x)),Math.max(-300,Math.min(300,y))];paintPrefs(false)};
      const up=()=>{removeEventListener('pointermove',mv);removeEventListener('pointerup',up)};
      addEventListener('pointermove',mv);addEventListener('pointerup',up)}})}
function moveMon(d){const ids=draft.order,i=ids.indexOf(which),j=i+d;if(i<0||j<0||j>=ids.length)return;
  [ids[i],ids[j]]=[ids[j],ids[i]];if(draft.mode==='auto'||draft.mode==='custom')draft.mode='h';paintPrefs(false)}
$('mon-prev').onclick=()=>moveMon(-1);$('mon-next').onclick=()=>moveMon(1);
$('ruler').onpointerdown=e=>{const id=which,st={x:e.clientX,v:entry(id).size};
  const mv=ev=>{entry(id).size=Math.min(100,Math.max(10,Math.round((st.v+(ev.clientX-st.x)/9)*10)/10));paintPrefs(false)};
  const up=()=>{removeEventListener('pointermove',mv);removeEventListener('pointerup',up)};
  addEventListener('pointermove',mv);addEventListener('pointerup',up)};
$('ruler').onkeydown=e=>{const d=e.key==='ArrowRight'?.1:e.key==='ArrowLeft'?-.1:0;if(!d)return;e.preventDefault();
  entry(which).size=Math.min(100,Math.max(10,Math.round((entry(which).size+d)*10)/10));paintPrefs(false)};
$('save-disp').onclick=()=>{if(overlap(layout())){toast('Monitores sobrepostos','Separe as telas antes de salvar');return}
  act({action:'display_profile',value:draft},['Disposição salva',''])};

refresh();
