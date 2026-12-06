/* Extends the shared controller only in the Windows desktop document. */
if(desktopPanel){
 document.body.classList.add('desktop');
 const brand=document.querySelector('.brand svg');brand.innerHTML='<defs><linearGradient id="logo-fill" x2="1" y2="1"><stop stop-color="var(--glint)"/><stop offset="1" stop-color="var(--accent)"/></linearGradient></defs><path d="M9 5Q5 3 5 9v23q0 6 5 3l23-13q5-3 0-6Z" fill="url(#logo-fill)" stroke-width="1"/><path d="m14 13 13 8-13 8Z" fill="#20142f" stroke="none"/>';
 const rail=document.createElement('nav');rail.id='desktop-rail';rail.setAttribute('aria-label','MultiClean');
 for(const button of document.querySelectorAll('.top-actions > button'))rail.append(button);
 document.querySelector('.shell').append(rail);
 const watch=document.createElement('div');watch.id='watch-wrap';watch.innerHTML='<button id="watch-button"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M4 9V4h5m6 0h5v5m0 6v5h-5M9 20H4v-5"/></svg>Tela cheia</button><small>F11 · alternar menu e reprodução</small>';
 $('map-wrap').after(watch);
 const aside=document.createElement('aside');aside.id='captured-videos';aside.setAttribute('aria-label','Vídeos captados');aside.innerHTML='<h2>Vídeos captados</h2><div id="captured-list"></div>';
 document.querySelector('.layout').append(aside);
 $('watch-button').onclick=async()=>{try{await send({action:'presentation'});await refresh()}catch(e){$('pc-drop-status').textContent=e.message}};
 if(!/Windows/.test(navigator.userAgent))document.addEventListener('keydown',async e=>{if(e.key==='F11'&&!e.repeat){e.preventDefault();try{await send({action:'toggle_presentation'})}catch(error){$('pc-drop-status').textContent=error.message}}});
 const thumbs=new Map(),fetching=new Set(),attempts=new Map();let listKey='';
 function thumbnail(p){
  if(p.thumbnail&&/^https:\/\/(i\.ytimg\.com|static-cdn\.jtvnw\.net)\//.test(p.thumbnail))return p.thumbnail;
  if(thumbs.has(p.id))return thumbs.get(p.id);
  if(!fetching.has(p.id)&&(attempts.get(p.id)||0)<5){
   fetching.add(p.id);attempts.set(p.id,(attempts.get(p.id)||0)+1);
   fetch('/api/thumbnail?id='+encodeURIComponent(p.id),{headers:{'X-FlowLink-Token':token}}).then(r=>r.ok?r.blob():null).then(blob=>{if(blob&&state.players.some(v=>v.id===p.id)){thumbs.set(p.id,URL.createObjectURL(blob));lastDraw='';draw();listKey='';renderCaptures()}else setTimeout(()=>{fetching.delete(p.id);lastDraw='';draw()},2500)}).catch(()=>{fetching.delete(p.id)});
  }
  return '';
 }
 function safeText(text){return String(text).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
 function renderCaptures(){
  $('watch-button').disabled=!state.players.length;
  const key=JSON.stringify([state.detected_video,state.players.map(p=>[p.id,p.title,p.monitor,p.area,p.is_live,selected===p.id,thumbs.get(p.id)])]);
  if(key===listKey)return;listKey=key;
  for(const [id,url] of thumbs)if(!state.players.some(p=>p.id===id)){URL.revokeObjectURL(url);thumbs.delete(id);fetching.delete(id)}
  const host=$('captured-list');host.replaceChildren();
  const detected=state.detected_video;
  if(detected){
   const card=document.createElement('button');card.className='capture-card detected-card';card.draggable=true;
   const picture=document.createElement('span');picture.className='capture-thumb';picture.textContent='▷';
   const label=document.createElement('span');label.className='capture-label';const title=document.createElement('span');title.className='capture-title';title.textContent=detected.platform==='youtube'?'YouTube':detected.platform==='twitch'?'Twitch':'Vídeo detectado';
   const meta=document.createElement('span');meta.className='capture-meta';meta.textContent='Link detectado · arraste para uma tela';label.append(title,meta);card.append(picture,label);
   card.ondragstart=e=>{e.dataTransfer.setData('text/uri-list',detected.uri);e.dataTransfer.effectAllowed='copy'};
   card.onclick=()=>{$('pc-drop-status').textContent='Arraste o vídeo detectado para uma região livre.'};host.append(card);
  }
  if(!state.players.length&&!detected){host.innerHTML='<div class="capture-empty"><b>▷</b>Seus vídeos aparecem aqui.<br>Arraste um arquivo ou link para uma região da tela.</div>';return}
  for(const p of state.players){
   const card=document.createElement('button');card.className='capture-card';card.draggable=true;card.dataset.player=p.id;card.setAttribute('aria-pressed',String(p.id===selected));
   const picture=document.createElement('span');picture.className='capture-thumb';const url=thumbnail(p);
   if(url){const img=document.createElement('img');img.src=url;img.alt='';picture.append(img)}else picture.textContent=p.platform==='twitch'?'◉':'▷';
   const label=document.createElement('span');label.className='capture-label';const title=document.createElement('span');title.className='capture-title';title.textContent=p.title||'Vídeo';title.title=title.textContent;
   const meta=document.createElement('span');meta.className='capture-meta';meta.textContent=describeArea([p.monitor,p.area])+(p.is_live?' · AO VIVO':'');label.append(title,meta);
   const handle=document.createElement('span');handle.className='capture-handle';handle.textContent='⠿';handle.setAttribute('aria-hidden','true');card.append(picture,label,handle);
   card.onclick=()=>cmd('select',null,p.id);
   card.ondragstart=e=>{e.dataTransfer.setData('application/x-multiclean-player',p.id);e.dataTransfer.effectAllowed='move'};
   host.append(card);
  }
 }
 const originalDraw=draw;
 draw=function(){
  if(!document.body.classList.contains('desktop'))return originalDraw();
  renderCaptures();
  const W=1000,H=Math.max(360,Math.min(780,1000*$('map').clientHeight/Math.max(1,$('map').clientWidth))),signature=JSON.stringify([state.monitors,state.display_profile,state.players.map(p=>[p.id,p.title,p.monitor,p.area]),selected,accent,state.main_area,state.default,selectedEmpty,H,[...thumbs.keys()]]);
  if(signature===lastDraw)return;lastDraw=signature;
  $('map').setAttribute('viewBox',`0 0 ${W} ${H}`);
  let profile=state.display_profile||defaultDisplay(state.monitors);
  const ms=state.monitors;
  const horizontalAuto=profile.mode==='auto'&&ms.every((m,i)=>ms.every((n,j)=>i===j||m.rect[0]+m.rect[2]<=n.rect[0]||n.rect[0]+n.rect[2]<=m.rect[0]));
  if(horizontalAuto)profile={...profile,mode:'h',align:'bottom'};
  else if(profile.mode==='h')profile={...profile,align:'bottom'};
  const ordered=horizontalAuto?ms.slice().sort((a,b)=>a.rect[0]-b.rect[0]):ms;
  boxes=displayFit(ordered,profile,W,H-125,20).map(b=>({...b,x:b.x+b.w*.03,y:b.y+b.h*.06+45,w:b.w*.94,h:b.h*.94}));
  let svg='<defs><linearGradient id="monitor-frame" x2=".7" y2="1"><stop stop-color="#a79aae"/><stop offset=".15" stop-color="#211a2b"/><stop offset=".87" stop-color="#15101e"/><stop offset="1" stop-color="#6b577e"/></linearGradient><linearGradient id="monitor-foot" x2=".3" y2="1"><stop stop-color="#54435e"/><stop offset=".6" stop-color="#19141f"/><stop offset="1" stop-color="#766384"/></linearGradient><radialGradient id="monitor-glow"><stop stop-color="'+accent+'" stop-opacity=".35"/><stop offset="1" stop-color="'+accent+'" stop-opacity="0"/></radialGradient></defs>';
  boxes.forEach(({m,i,x,y,w,h})=>{
   const ps=state.players.filter(p=>p.monitor===m.id),full=ps.find(p=>p.area==='full'),zz=full?[[0,0,1,1]]:zones(m),cx=x+w/2;
   const common=(a,b)=>b?common(b,a%b):a,g=common(m.rect[2],m.rect[3]),exact=m.rect[2]/m.rect[3],ratios=[[32/9,'32:9'],[21/9,'21:9'],[16/9,'16:9'],[16/10,'16:10'],[9/16,'9:16'],[10/16,'10:16']],ratio=ratios.find(([r])=>Math.abs(r-exact)/r<.04)?.[1]||m.rect[2]/g+':'+m.rect[3]/g;
   svg+=`<ellipse cx="${cx}" cy="${y+h+63}" rx="${w*.55}" ry="23" fill="url(#monitor-glow)"/><rect x="${cx-13}" y="${y+h+5}" width="26" height="43" fill="url(#monitor-foot)"/><path d="M${cx-w*.28},${y+h+59} Q${cx},${y+h+30} ${cx+w*.28},${y+h+59} L${cx+w*.3},${y+h+64} H${cx-w*.3}Z" fill="url(#monitor-foot)" stroke="#6f5b7b" stroke-width="1.5"/><rect x="${x-7}" y="${y-7}" width="${w+14}" height="${h+14}" rx="10" fill="url(#monitor-frame)" stroke="#9e88ae" stroke-width="1.2"/><rect x="${x-2}" y="${y-2}" width="${w+4}" height="${h+4}" rx="5" fill="#05040a" stroke="#d4b7eb55"/><text x="${cx}" y="${y-29}" text-anchor="middle" fill="#c8bddc" font-size="20">Tela ${i+1} · ${ratio}</text>`;
   zz.forEach((z,j)=>{
    const p=full||ps.find(p=>Number(p.area)===j),chosen=p?.id===selected&&!selectedEmpty;
    const rx=x+z[0]*w+2,ry=y+z[1]*h+2,rw=Math.max(1,z[2]*w-4),rh=Math.max(1,z[3]*h-4),clip='preview-'+i+'-'+j;
    svg+=`<rect x="${rx}" y="${ry}" width="${rw}" height="${rh}" rx="3" fill="#06060b" stroke="${chosen?accent:'#4e3c6266'}" stroke-width="${chosen?2:1}"/>`;
    if(p){const url=thumbnail(p);if(url)svg+=`<defs><clipPath id="${clip}"><rect x="${rx+1}" y="${ry+1}" width="${Math.max(1,rw-2)}" height="${Math.max(1,rh-2)}" rx="2"/></clipPath></defs><image href="${safeText(url)}" x="${rx}" y="${ry}" width="${rw}" height="${rh}" preserveAspectRatio="xMidYMid slice" clip-path="url(#${clip})"/>`;else svg+=`<rect x="${rx+1}" y="${ry+1}" width="${Math.max(1,rw-2)}" height="${Math.max(1,rh-2)}" rx="2" fill="${accent}" fill-opacity=".13"/><text x="${rx+rw/2}" y="${ry+rh/2}" text-anchor="middle" fill="#c6b6dc" font-size="${Math.max(10,Math.min(28,rh*.23))}">▷</text>`;}
    for(const [dest,main] of [[state.main_area,true],[state.default,false]])if(dest?.[0]===m.id&&(dest[1]==='full'||String(j)===dest[1]))svg+=`<rect x="${rx+2}" y="${ry+2}" width="${Math.max(1,rw-4)}" height="${Math.max(1,rh-4)}" fill="none" stroke="${accent}" stroke-width="2" stroke-dasharray="${main?'none':'5 4'}"/>`;
   });
  });
  $('map').innerHTML=svg+'<g id="drag-overlay"></g>';
 };
 // A captured video can be moved directly from the right-hand list to a cell.
 map.addEventListener('drop',async e=>{
  const id=e.dataTransfer?.getData('application/x-multiclean-player');if(!id)return;
  e.preventDefault();e.stopImmediatePropagation();$('pc-highlight')?.remove();
  const t=hit(e);if(!t)return;
  try{await send({action:'move',id,monitor:t.monitor,area:t.area});await refresh()}catch(error){$('pc-drop-status').textContent=error.message}
 },true);
 new ResizeObserver(()=>{lastDraw='';if(!drag)draw()}).observe($('map'));
 lastDraw='';draw();
}
