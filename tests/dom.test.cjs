const {test}=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');const path=require('node:path');const {JSDOM,ResourceLoader}=require('jsdom');
const root=path.join(__dirname,'..');const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function until(fn){const deadline=Date.now()+2500;while(Date.now()<deadline){if(fn())return;await sleep(10)}throw Error('condition timed out')}
function page(desktop=false){
 const state={monitors:[{id:'h',rect:[0,0,2560,1440],grid:'4'},{id:'v',rect:[2560,0,1080,1920],grid:'2v'},{id:'l',rect:[-1920,0,1920,1080],grid:'4'}],players:[],jobs:[],selected:null,main_area:null,auto_takeover:true,preview_color:'#22cc88'};const requests=[];
 const dom=new JSDOM(fs.readFileSync(path.join(root,'control.html'),'utf8'),{url:'http://teladrop.test/'+(desktop?'desktop':'control-ui')+'?token=test-token',runScripts:'dangerously',pretendToBeVisual:true,beforeParse(w){
  w.fetch=async(url,options={})=>{requests.push({url,options});if(options.headers?.['X-TelaDrop-Token']!=='test-token')return {ok:false,json:async()=>({error:'Unauthorized'})};if(url.startsWith('/api/job?'))return {ok:true,json:async()=>({status:'done'})};if(url.startsWith('/api/upload?'))return {ok:true,json:async()=>({id:'file'})};if(url==='/api/state')return {ok:true,json:async()=>structuredClone(state)};const d=JSON.parse(options.body);let out={};const p=state.players.find(p=>p.id===d.id);if(d.action==='desktop_open')out={job_id:'test-job'};if(d.action==='open'){const id=String(state.players.length+1);state.players.push({id,monitor:'h',area:String(state.players.length),title:'YouTube <safe>',backend:'web',platform:'youtube',independent:true,source_slot:null,volume:20,rate:1,time:0,duration:120,playing:true,seekable:true,audio_status:{confirmed:true}});state.selected=id;state.jobs.push({id:'job'+id,status:'done',message:'Video aberto'});out={job_id:'job'+id}}
  if(d.action==='volume'){p.volume=Math.max(0,Math.min(100,d.value));out.volume=p.volume}
  if(d.action==='volume_delta'){p.volume=Math.max(0,Math.min(100,p.volume+d.value));out.volume=p.volume}
  if(d.action==='select'){state.selected=d.id;out.selected=d.id;out.audio_status={confirmed:true};if(state.main_area){const old=p.area;const other=state.players.find(v=>v.id!==p.id&&v.monitor===state.main_area[0]&&v.area===state.main_area[1]);p.area=state.main_area[1];if(other)other.area=old}}
  if(d.action==='main_area')state.main_area=d.monitor?[d.monitor,d.area]:null;
  if(d.action==='close')state.players=state.players.filter(p=>p.id!==d.id);
  return {ok:true,json:async()=>out};};
  w.SVGSVGElement.prototype.createSVGPoint=()=>({x:0,y:0,matrixTransform(){return this}});w.SVGSVGElement.prototype.getScreenCTM=()=>({inverse(){return {}}});w.SVGSVGElement.prototype.setPointerCapture=()=>{};w.SVGSVGElement.prototype.hasPointerCapture=()=>false;
 }});return {dom,w:dom.window,state,requests};
}
function pointer(w,el,type,x,y){const e=new w.MouseEvent(type,{clientX:x,clientY:y,button:0,bubbles:true});Object.defineProperty(e,'isPrimary',{value:true});Object.defineProperty(e,'pointerId',{value:1});el['on'+type](e)}
async function dispose(p){await until(()=>p.w.eval('!busy&&!mutations&&!volFlight&&!finishing'));await sleep(10);p.w.close()}
async function open(p){const count=p.state.players.length+1;p.w.document.querySelector('#media-url').value='https://youtu.be/M7lc1UVf-VE';p.w.document.querySelector('#open-form').dispatchEvent(new p.w.Event('submit',{cancelable:true}));await until(()=>p.w.eval('state.players.length')===count&&!p.w.document.querySelector('#open-link').disabled)}
function seed(p,count=1){for(let i=0;i<count;i++)p.state.players.push({id:String(i+1),monitor:'h',area:String(i),title:'Video <safe>',backend:'web',platform:'youtube',independent:true,volume:20,rate:1,time:0,duration:120,playing:true,seekable:true,audio_status:{confirmed:true}});p.state.selected=String(count)}
async function loaded(p,count){await until(()=>p.w.eval('state.players.length')===count&&!p.w.eval('busy'))}
test('focused controller: no manual add/file controls, independent volume and title text',async()=>{const p=page();try{seed(p);await loaded(p,1);assert.equal(p.w.document.querySelector('#add-media'),null);assert.equal(p.w.document.querySelector('#media-url'),null);assert.equal(p.w.document.querySelector('#media-file'),null);assert.equal(p.w.document.querySelector('#voltext').textContent,'20%');assert.equal(p.w.document.querySelector('#title img'),null);assert.ok(!p.w.location.href.includes('token='));assert.equal(p.w.sessionStorage.getItem('teladrop-token'),'test-token');const volume=p.w.document.querySelector('#volume');volume.value='21';volume.dispatchEvent(new p.w.Event('input'));volume.dispatchEvent(new p.w.Event('change'));await until(()=>p.state.players[0].volume===21);await until(()=>p.w.document.querySelector('#voltext').textContent==='21%')}finally{await dispose(p)}});
test('three monitors, map tap and main-area swap preserve other player',async()=>{const p=page();try{seed(p,2);p.state.main_area=['h','0'];await loaded(p,2);const point=p.w.eval("(()=>{const b=boxes.find(x=>x.m.id==='h');return {x:b.x+b.w*.75,y:b.y+b.h*.25}})()");const map=p.w.document.querySelector('#map');pointer(p.w,map,'pointerdown',point.x,point.y);pointer(p.w,map,'pointerup',point.x,point.y);await until(()=>p.state.selected==='2'&&p.state.players[1].area==='0');assert.equal(p.state.players[0].area,'1');assert.equal(p.w.eval('boxes.length'),3)}finally{await dispose(p)}});
class EmbedResources extends ResourceLoader{fetch(url){if(url.includes('youtube.com/iframe_api'))return Promise.resolve(Buffer.from(`window.YT={Player:function(id,o){window.embedOptions=o;this.v=0;this.m=true;this.t=o.playerVars.start;this.playing=2;this.setVolume=v=>this.v=v;this.getVolume=()=>this.v;this.mute=()=>this.m=true;this.unMute=()=>this.m=false;this.isMuted=()=>this.m;this.playVideo=()=>this.playing=1;this.pauseVideo=()=>this.playing=2;this.getPlayerState=()=>this.playing;this.getCurrentTime=()=>this.t;this.getDuration=()=>120;this.seekTo=t=>this.t=t;setTimeout(()=>o.events.onReady(),0)}};onYouTubeIframeAPIReady();`));if(url.includes('twitch.tv'))return Promise.resolve(Buffer.from(`window.Twitch={Player:function(id,o){window.embedOptions=o;this.v=0;this.m=true;this.paused=true;this.t=0;this.setVolume=v=>this.v=v;this.getVolume=()=>this.v;this.setMuted=v=>this.m=v;this.getMuted=()=>this.m;this.play=()=>this.paused=false;this.pause=()=>this.paused=true;this.isPaused=()=>this.paused;this.quality='auto';this.getQualities=()=>['auto',{group:'720p60',name:'720p60'}];this.getQuality=()=>this.quality;this.setQuality=q=>this.quality=q;this.getCurrentTime=()=>this.t;this.getDuration=()=>120;this.seek=t=>this.t=t;this.addEventListener=(type,fn)=>{if(type==='ready')setTimeout(fn,0)}}};Object.assign(Twitch.Player,{READY:'ready',PLAYING:'playing',PAUSE:'pause',ENDED:'ended',PLAYBACK_BLOCKED:'blocked',OFFLINE:'offline'});`));return null}}
for(const platform of ['youtube','twitch'])test(platform+' adapter: commands, mute, seek and asynchronous acknowledgement',async()=>{const html=fs.readFileSync(path.join(root,'web_player.html'),'utf8').replace('__TELADROP_SOURCE__',JSON.stringify({platform,media_id:'M7lc1UVf-VE',start:62,channel:'test'}));const dom=new JSDOM(html,{url:'http://localhost/web-player?t=receiver-ticket',runScripts:'dangerously',resources:new EmbedResources()});const w=dom.window;try{await until(()=>w.teladropState.ready);if(platform==='youtube')assert.equal(w.embedOptions.playerVars.controls,0);
if(platform==='twitch'){await until(()=>w.teladropState.qualities?.length===2);w.teladropCommand('quality','720p60');await until(()=>w.teladropState.quality==='720p60');w.teladropCommand('quality','fake');assert.equal(w.teladropState.quality,'720p60')}w.teladropCommand('audio',{volume:20,mute:false,serial:1});await until(()=>w.teladropState.volume===20&&w.teladropState.audioSerial===1);w.teladropCommand('pause');w.teladropCommand('seek',70);await until(()=>!w.teladropState.playing&&w.teladropState.time===70);w.teladropCommand('audio',{volume:0,mute:true,serial:2});await until(()=>w.teladropState.volume===0&&w.teladropState.muted&&w.teladropState.audioSerial===2)}finally{w.close()}});
test('silent web startup acknowledges audio without waiting for the platform',async()=>{const html=fs.readFileSync(path.join(root,'web_player.html'),'utf8').replace('__TELADROP_SOURCE__',JSON.stringify({platform:'youtube',media_id:'M7lc1UVf-VE'}));const dom=new JSDOM(html,{url:'http://localhost/web-player?t=ticket',runScripts:'dangerously'});try{const w=dom.window;assert.equal(w.teladropState.ready,false);w.teladropCommand('audio',{volume:0,mute:true,serial:7});assert.equal(w.teladropState.audioSerial,7);w.teladropCommand('audio',{volume:20,mute:false,serial:8});assert.equal(w.teladropState.audioSerial,7);assert.equal(w.teladropState.volume,0);assert.equal(w.teladropState.muted,true)}finally{dom.window.close()}});
test('player excludes removed screen mirroring audio',()=>{const html=fs.readFileSync(path.join(root,'web_player.html'),'utf8');assert.doesNotMatch(html,/class PcmPlayback/)});
test('vertical glass volume control writes the selected player volume',async()=>{const p=page();try{seed(p);await loaded(p,1);const range=p.w.document.querySelector('#volume');range.value='53';range.dispatchEvent(new p.w.Event('input'));range.dispatchEvent(new p.w.Event('change'));await until(()=>p.state.players[0].volume===53);await until(()=>p.w.document.querySelector('#voltext').textContent==='53%');assert.equal(p.w.document.querySelector('#volfill').style.height,'53%')}finally{await dispose(p)}});
test('desktop starts without a phone and pairing can be opened and dismissed',async()=>{const state={monitors:[],players:[],jobs:[],selected:null,paired:false,phone_online:false,auto_takeover:true,preview_color:'#a879ff'};const dom=new JSDOM(fs.readFileSync(path.join(root,'control.html'),'utf8'),{url:'http://localhost/desktop?token=test-token',runScripts:'dangerously',beforeParse(w){w.URL.createObjectURL=()=> 'blob:qr-test';w.fetch=async url=>url==='/api/pair/qr'?{ok:true,blob:async()=>new w.Blob(['qr'])}:{ok:true,json:async()=>structuredClone(state)}}});try{const w=dom.window;await until(()=>w.document.body.classList.contains('desktop'));assert.equal(w.document.querySelector('#workspace').hidden,false);w.eval('showPairing()');await until(()=>w.document.querySelector('#pair-qr').getAttribute('src')==='blob:qr-test');assert.equal(w.document.querySelector('#onboarding').hidden,false);assert.equal(w.document.querySelector('#workspace').hidden,true);assert.equal(w.document.querySelector('input[type=url]'),null);w.eval('hidePairing()');state.phone_online=true;await w.eval('refresh()');await until(()=>w.document.querySelector('#onboarding').hidden===true);assert.equal(w.document.querySelector('#workspace').hidden,false);assert.equal(w.document.querySelector('#device-state').textContent,'Celular conectado')}finally{await until(()=>!dom.window.eval('busy'));dom.window.close()}});
test('dragging a video displays its title and highlights the destination before release',async()=>{
 const p=page();
 try{
  seed(p);await loaded(p,1);
  const map=p.w.document.querySelector('#map'),ghost=p.w.document.querySelector('#ghost');
  const b=p.w.eval("boxes.find(x=>x.m.id==='h')");
  pointer(p.w,map,'pointerdown',b.x+b.w*.25,b.y+b.h*.25);
  assert.equal(ghost.style.display,'block');
  assert.ok(ghost.textContent.includes('Video <safe>'));
  pointer(p.w,map,'pointermove',b.x+b.w*.75,b.y+b.h*.75);
  await until(()=>!!map.querySelector('#drag-overlay rect'));
  pointer(p.w,map,'pointerup',b.x+b.w*.75,b.y+b.h*.75);
  await until(()=>p.requests.some(r=>r.options.body && JSON.parse(r.options.body).action==='move'));
  assert.equal(ghost.style.display,'none');
 }finally{await dispose(p)}
});

test('color and quality follow the selected video in the player panel',async()=>{
 const p=page();
 try {
  seed(p);
  p.state.preview_color='#ff8142';
  Object.assign(p.state.players[0],{qualities:[{id:'a',label:'720p'},{id:'b',label:'1080p'}],quality:'b'});
  await loaded(p,1);
  const select=p.w.document.querySelector('.playback-module #video-quality');
  assert.equal(select.value,'b');
  assert.equal(select.parentElement.hidden,false);
  assert.equal(p.w.document.documentElement.style.getPropertyValue('--rgb'),'255,129,66');
  select.value='a';select.dispatchEvent(new p.w.Event('change'));
  await until(()=>p.requests.some(r=>r.options.body&&JSON.parse(r.options.body).action==='quality'));
 }finally{await dispose(p)}
});

test('screen pages follow the count and keep per-screen draft settings',async()=>{
 const p=page();try{
  await until(()=>p.w.document.querySelector('.display-count button'));
  const doc=p.w.document;
  doc.querySelectorAll('.display-count button')[1].click();
  assert.deepEqual([...doc.querySelectorAll('.screen-tabs button')].map(b=>b.textContent),['Tela 1','Tela 2']);
  doc.querySelector('#screen-tab-1').click();
  assert.deepEqual([...doc.querySelectorAll('.orientation button')].map(b=>b.textContent),['Horizontal','Vertical']);
  assert.equal(doc.querySelector('.orientation [aria-pressed=true]').textContent,'Vertical');
  doc.querySelectorAll('.orientation button')[0].click();
  const size=doc.querySelector('.size-roller');
  assert.equal(size.closest('dialog'),doc.querySelector('#preferences'));
  assert.equal(size.closest('details'),null);
  assert.equal(doc.querySelector('#workspace #screen-config'),null);
  assert.equal(doc.querySelector('#preferences #grid-settings').closest('#screen-config'),size.closest('#screen-config'));
  assert.equal(doc.querySelectorAll('.display-count button').length,3);
  size.setPointerCapture=()=>{};
  const old=Number(size.getAttribute('aria-valuenow'));
  const event=(x)=>({clientX:x,pointerId:1,button:0});
  size.onpointerdown(event(100));size.onpointermove(event(76));size.onpointerup(event(76));
  const expected=String((Math.round(old*10)+1)/10);
  await sleep(180);
  assert.equal(size.getAttribute('aria-valuenow'),expected);
  assert.equal(size.children[1].style.opacity,'0.5');
  assert.equal(size.children[2].style.opacity,'1');
  assert.equal(size.children[3].style.opacity,'0.5');
  doc.querySelector('#screen-tab-0').click();
  doc.querySelector('#screen-tab-1').click();
  assert.equal(doc.querySelector('.size-roller').getAttribute('aria-valuenow'),expected);
  assert.equal(doc.querySelector('.orientation [aria-pressed=true]').textContent,'Horizontal');
  doc.querySelectorAll('.display-count button')[0].click();
  assert.equal(doc.querySelectorAll('.screen-tabs button').length,1);
  assert.equal(doc.querySelector('[aria-selected=true]').textContent,'Tela 1');
 }finally{await dispose(p)}
});
test('custom hue and RGB picker save a nonpreset color',async()=>{
 const p=page();try{
  await until(()=>p.w.document.querySelector('.screen-tabs button'));
  const doc=p.w.document;
  doc.querySelector('#sv-disc').getContext=()=>({createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)}),putImageData(){}});
  assert.equal(doc.querySelector('[data-color]'),null);
  const details=doc.querySelector('#theme-menu');details.open=true;details.ontoggle();
  const hex=doc.querySelector('#hex-code');hex.value='#a337cb';hex.onchange({target:hex});
  assert.equal(doc.querySelector('#channel-g').value,'55');
  doc.querySelector('#hue-pad').dispatchEvent(new p.w.KeyboardEvent('keydown',{key:'ArrowRight'}));
  const value=hex.value;assert.notEqual(value,'#a337cb');
  await p.w.eval('refresh()');
  assert.equal(p.w.eval('accent'),value);
  doc.querySelector('#theme-save').click();
  await until(()=>p.requests.some(r=>r.options.body&&JSON.parse(r.options.body).value===value));
 }finally{await dispose(p)}
});

test('favorite saves the current region in one click, including fullscreen and empty destinations',async()=>{
 const p=page();try{
  seed(p);await loaded(p,1);
  const b=p.w.document.querySelector('#main-pick');
  b.click();await until(()=>p.state.main_area?.[1]==='0'&&!b.disabled);
  b.click();await until(()=>p.state.main_area===null&&!b.disabled);
  p.state.players[0].area='full';await p.w.eval('refresh()');
  b.click();await until(()=>p.state.main_area?.[1]==='full'&&!b.disabled);
  p.state.default=['v','1'];p.w.eval('selectedEmpty=true');await p.w.eval('refresh()');
  b.click();await until(()=>p.state.main_area?.[0]==='v'&&!b.disabled);
  assert.deepEqual(p.state.main_area,['v','1']);
 }finally{await dispose(p)}
});

test('external desktop drops use the pointed monitor and region for links and files',async()=>{
 const p=page(true);
 try{
  await until(()=>p.w.eval('boxes.length')===3);
  const w=p.w,map=w.document.querySelector('#map'),b=w.eval("boxes.find(b=>b.m.id==='h')");
  const drop=(type,files)=>{
   const e=new w.MouseEvent(type,{bubbles:true,cancelable:true,clientX:b.x+b.w*.75,clientY:b.y+b.h*.75});
   Object.defineProperty(e,'dataTransfer',{value:{files,getData:k=>!files.length&&k==='text/uri-list'?'https://example.com/test.mp4':''}});
   map.dispatchEvent(e);
  };
  drop('dragover',[]);assert.ok(map.querySelector('#pc-highlight'));
  drop('drop',[]);await until(()=>p.requests.some(r=>r.url.startsWith('/api/job?')));
  const req=p.requests.map(r=>r.options.body).filter(Boolean).map(JSON.parse).find(r=>r.action==='desktop_open');
  assert.equal(req.monitor,'h');assert.equal(req.area,'3');
  await until(()=>w.document.querySelector('#pc-drop-status').textContent.startsWith('Vídeo aberto'));
  drop('drop',[new w.File(['vid'],'test.mp4')]);
  await until(()=>p.requests.some(r=>r.url==='/api/upload?desktop=1&monitor=h&area=3'));
 }finally{await dispose(p)}
});
test('ultrawide map uses receiver regions for both the picker and the drag destination',async()=>{
 const p=page(true);
 try{
  const zones=[[0,0,.75,1],[.75,0,.25,1/3],[.75,1/3,.25,1/3],[.75,2/3,.25,1/3]];
  Object.assign(p.state.monitors[0],{rect:[0,0,3440,1440],grid:'wide3',layouts:{wide3:zones}});
  await until(()=>p.w.document.querySelector('[data-grid="wide3"]'));
  assert.equal(p.w.document.querySelector('[data-grid="wide3"]').getAttribute('aria-pressed'),'true');
  const areas=p.w.eval("(()=>{let b=boxes.find(b=>b.m.id==='h');return [[.22,.5],[.88,.16],[.88,.5],[.88,.84]].map(([x,y])=>hit({clientX:b.x+b.w*x,clientY:b.y+b.h*y}).area)})()");
  assert.deepEqual(Array.from(areas),['0','1','2','3']);
 }finally{await dispose(p)}
});
