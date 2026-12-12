import re, os, sys, json, threading, queue, secrets, socket, time, ctypes, ctypes.wintypes as wt
from pathlib import Path
import tkinter as tk
from tkinter import ttk, colorchooser, filedialog
import receiver as dlna
import http.server
import logging
from logging.handlers import RotatingFileHandler
from urllib.parse import urlsplit, parse_qs, unquote
from xml.sax.saxutils import escape
import xml.etree.ElementTree as ET

from sources import SourceError, classify, resolve_isolated
from jobs import Jobs
from prepared import Prepared
from pairing import Pairing
from web_backend import WebPlayer, WebWindow, EmptyMedia, desktop_worker
from player_state import seek_player, is_live, controls_state
from desktop_keys import DesktopKeys
import uploads

VERSION='0.8.0-beta.1'
BUNDLED_VLC=False
ANDROID_VERSION_CODE=801
if getattr(sys,'frozen',False):
    # The installer ships VLC next to TelaDrop.exe; python-vlc reads these before loading libvlc.
    _vlc=Path(sys.executable).with_name('vlc')
    if (_vlc/'libvlc.dll').exists():
        os.environ.setdefault('PYTHON_VLC_LIB_PATH',str(_vlc/'libvlc.dll'));os.environ.setdefault('PYTHON_VLC_MODULE_PATH',str(_vlc/'plugins'));os.environ.setdefault('VLC_PLUGIN_PATH',str(_vlc/'plugins'))
        if hasattr(os,'add_dll_directory'):_vlc_dll=os.add_dll_directory(str(_vlc))
        BUNDLED_VLC=True
BRAND_COLOR='#36CFE0'
OLD_BRAND_COLOR='#ff5c4d'
DEFAULT_VOLUME=20
OSD_SECONDS=2.0
AUTO_TAKEOVER_DELAY=1.0

BASE=Path(os.getenv('LOCALAPPDATA',str(Path.home())))/'TelaDrop'
LEGACY_BASE=BASE.with_name('FlowLink')
if not BASE.exists() and LEGACY_BASE.is_dir():
    # Earlier versions kept settings, the pairing token and installs here; keep phones paired.
    try:LEGACY_BASE.rename(BASE)
    except OSError:
        import shutil;shutil.copytree(LEGACY_BASE,BASE)
BASE.mkdir(parents=True,exist_ok=True)
CONFIG=BASE/'settings.json'
logger=logging.getLogger('teladrop.http')
logger.setLevel(logging.INFO)
logger.propagate=False
try:
    handler=RotatingFileHandler(BASE/'http.log',maxBytes=512000,backupCount=1,encoding='utf-8')
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
    logger.addHandler(handler)
except OSError:
    logger.addHandler(logging.NullHandler())
def load():
    for path in (CONFIG,CONFIG.with_suffix('.json.bak')):
        try:
            data=json.loads(path.read_text(encoding='utf-8'))
            if isinstance(data,dict):return data
        except (OSError,ValueError):pass
    return {}
cfg=load(); cfg.setdefault('token',secrets.token_urlsafe(24)); cfg.setdefault('screens',{}); cfg.setdefault('exclusive',True); cfg.setdefault('auto_takeover',True)
def brand_icon(size=64):
    """TelaDrop app icon (coral tile, screen with a falling drop), drawn at 4x and downsampled."""
    from PIL import Image,ImageDraw
    k=size*4/24; big=int(size*4)
    tile=Image.new('RGBA',(big,big))
    top,bottom=(0xFF,0x7A,0x45),(0xF2,0x3D,0x5C)
    for y in range(big):
        t=y/big; ImageDraw.Draw(tile).line((0,y,big,y),fill=tuple(round(a+(b-a)*t) for a,b in zip(top,bottom))+(255,))
    mask=Image.new('L',(big,big)); ImageDraw.Draw(mask).rounded_rectangle((0,0,big-1,big-1),radius=int(big*.22),fill=255)
    icon=Image.new('RGBA',(big,big)); icon.paste(tile,mask=mask)
    ink=(0xFF,0xF7,0xF3,255); pad=big*.125; u=(big-2*pad)/24; w=max(1,round(1.9*u))
    P=lambda x,y:(pad+x*u,pad+y*u)
    d=ImageDraw.Draw(icon)
    d.rounded_rectangle((*P(3,6),*P(21,19)),radius=3.5*u,outline=ink,width=w)
    # Reopen the gap in the screen's top edge where the drop falls through.
    gap=Image.new('L',(big,big)); ImageDraw.Draw(gap).rectangle((*P(9.6,4.5),*P(14.4,7.4)),fill=255)
    icon.paste(tile,mask=Image.composite(gap,Image.new('L',(big,big)),mask))
    d.ellipse((*P(8.9,6.4),*P(15.1,12.6)),fill=ink)
    d.polygon([P(12,2.6),P(9.15,8.6),P(14.85,8.6)],fill=ink)
    d.line((*P(9.5,22),*P(14.5,22)),fill=ink,width=w); d.ellipse((*P(9.5-.95,22-.95),*P(9.5+.95,22+.95)),fill=ink); d.ellipse((*P(14.5-.95,22-.95),*P(14.5+.95,22+.95)),fill=ink)
    return icon.resize((size,size),Image.LANCZOS)
def valid_color(value):
    return isinstance(value,str) and re.fullmatch(r'#[0-9a-fA-F]{6}',value) is not None
if not isinstance(cfg.get('token'),str) or not cfg['token'].isascii() or not cfg['token']:cfg['token']=secrets.token_urlsafe(24)
if not isinstance(cfg.get('screens'),dict):cfg['screens']={}
for setting in ('exclusive','auto_takeover'):
    if not isinstance(cfg.get(setting),bool):cfg[setting]=True
if not valid_color(cfg.get('preview_color')) or str(cfg.get('preview_color')).lower()==OLD_BRAND_COLOR: cfg['preview_color']=BRAND_COLOR
def save():
    import shutil
    if CONFIG.exists(): shutil.copy2(CONFIG,CONFIG.with_suffix('.json.bak'))
    temporary=CONFIG.with_name('settings-'+secrets.token_hex(6)+'.tmp'); temporary.write_text(json.dumps(cfg,indent=2),encoding='utf-8'); temporary.replace(CONFIG)

def regions(rect,grid):
    x,y,w,h=rect
    if grid == 'wide3':
        side = min(w // 2, round(h * 16 / 27))
        return [(x, y, w - side, h)] + regions((x + w - side, y, side, h), '3v')
    if grid == 'center4':
        side = w // 4
        return ([(x + side, y, w - 2 * side, h)] +
                regions((x, y, side, h), '2v') +
                regions((x + w - side, y, side, h), '2v'))
    cols,rows={'full':(1,1),'2h':(2,1),'3h':(3,1),'4':(2,2),'2v':(1,2),'3v':(1,3)}[grid]
    return [(x+w*i//cols,y+h*j//rows,w*(i+1)//cols-w*i//cols,h*(j+1)//rows-h*j//rows) for j in range(rows) for i in range(cols)]
def monitors():
    if sys.platform!='win32': return [{'id':'demo','rect':(0,0,1920,1080),'primary':True}]
    class MI(ctypes.Structure): _fields_=[('cbSize',wt.DWORD),('rcMonitor',wt.RECT),('rcWork',wt.RECT),('dwFlags',wt.DWORD),('szDevice',wt.WCHAR*32)]
    result=[]
    CB=ctypes.WINFUNCTYPE(wt.BOOL,wt.HANDLE,wt.HDC,ctypes.POINTER(wt.RECT),wt.LPARAM)
    def cb(h,dc,r,p):
        m=MI(); m.cbSize=ctypes.sizeof(m); ctypes.windll.user32.GetMonitorInfoW(ctypes.c_void_p(h),ctypes.byref(m)); r=m.rcMonitor
        result.append({'id':m.szDevice,'rect':(r.left,r.top,r.right-r.left,r.bottom-r.top),'primary':bool(m.dwFlags&1)}); return True
    callback=CB(cb); ctypes.windll.user32.EnumDisplayMonitors(None,None,callback,0)
    return sorted(result,key=lambda m:(not m['primary'],m['rect'][0],m['rect'][1]))[:3]
def allowed_grids(m):
    w,h=m['rect'][2:]
    if h>w:return ('full','2v','3v')
    regular=('full','2h','3h','4')
    if w/h>=3:return (*regular,'wide3','center4')
    if w/h>=2:return (*regular,'wide3')
    return regular

def monitor_layout(m):
    w,h=m['rect'][2:]
    layouts={}
    for grid in allowed_grids(m):
        layouts[grid]=[[x/w,y/h,rw/w,rh/h] for x,y,rw,rh in regions((0,0,w,h),grid)]
    return dict(m,grid=grid_for(m),layouts=layouts)

def grid_for(m):
    allowed=allowed_grids(m)
    if 'center4' in allowed:default='2h'
    elif 'wide3' in allowed:default='wide3'
    elif '2v' in allowed:default='2v'
    else:default='4'
    g=cfg['screens'].get(m['id'],{}).get('grid',default)
    return g if g in allowed else default

def display_profile(ms, value=None):
    """Presentation only: preserve actual Windows rectangles and monitor IDs."""
    value=cfg.get('display_profile',{}) if value is None else value
    if not isinstance(value,dict): value={}
    ids=[m['id'] for m in ms]
    order=value.get('order',[])
    if not isinstance(order,list):order=[]
    order=list(dict.fromkeys(i for i in order if isinstance(i,str) and i in ids))
    order += [i for i in ids if i not in order]
    count=value.get('count',0)
    if type(count) is not int or count not in (0,1,2,3):count=0
    mode=value.get('mode','auto');mode=mode if mode in ('auto','h','v','custom') else 'auto'
    align=value.get('align','top');align=align if align in ('top','center','bottom') else 'top'
    entries=value.get('screens',{});entries=entries if isinstance(entries,dict) else {}
    screens={}
    for m in ms:
        e=entries.get(m['id'],{});e=e if isinstance(e,dict) else {}
        w,h=m['rect'][2:];default=32 if (w,h)==(2560,1440) else 23 if (w,h)==(1080,1920) else 27
        size=e.get('size',default)
        if type(size) not in (int,float) or not 10<=size<=100:size=default
        orientation=e.get('orientation','auto');orientation=orientation if orientation in ('auto','h','v') else 'auto'
        entry={'size':size,'orientation':orientation}
        xy=e.get('position')
        if isinstance(xy,list) and len(xy)==2 and all(type(v) in (int,float) and -300<=v<=300 for v in xy):entry['position']=xy
        screens[m['id']]=entry
    return {'count':count,'order':order,'mode':mode,'align':align,'screens':screens}

def check_custom_positions(ms,profile):
    if profile['mode']!='custom':return
    placed=[];along=0
    for m in active_displays(ms,profile):
        e=profile['screens'][m['id']];w,h=m['rect'][2:];ratio=max(w,h)/min(w,h)
        short=e['size']/(1+ratio*ratio)**.5;long=short*ratio
        vertical=e['orientation']=='v' or (e['orientation']=='auto' and h>w)
        w,h=(short,long) if vertical else (long,short)
        x,y=e.get('position',[along,0]);along+=w+.8
        if any(x<px+pw-.001 and x+w>px+.001 and y<py+ph-.001 and y+h>py+.001 for px,py,pw,ph in placed):
            raise SourceError('Os monitores não podem se sobrepor no mapa. Separe as telas antes de salvar.')
        placed.append((x,y,w,h))

def active_displays(ms,profile=None):
    p=display_profile(ms,profile); ids=p['order'][:p['count'] or len(ms)]
    return [next(m for m in ms if m['id']==i) for i in ids]

def target_rect(ms,mid,area):
    m=next(m for m in ms if m['id']==mid)
    if area=='full': return m['rect']
    i=int(area); rr=regions(m['rect'],grid_for(m)); assert 0<=i<len(rr); return rr[i]

# All GUI/VLC commands run on the Tk main thread.
def open_twitch_chrome(uri):
    import subprocess,shutil
    source=classify(uri)
    if source.get('platform')!='twitch' or source['backend']!='web':
        raise SourceError('Endereço da Twitch inválido.')
    chrome=shutil.which('chrome.exe')
    if not chrome:
        for key in ('PROGRAMFILES','PROGRAMFILES(X86)','LOCALAPPDATA'):
            base=os.environ.get(key)
            if base:
                exe=Path(base)/'Google/Chrome/Application/chrome.exe'
                if exe.is_file():chrome=str(exe);break
    if not chrome:raise SourceError('Chrome não encontrado no PC.')
    target='https://www.twitch.tv/'+(source.get('channel') or 'videos/'+source['video'][1:])
    subprocess.Popen([chrome,target])

class App:
    def __init__(self):
        import vlc, pystray
        from PIL import Image,ImageDraw
        self.vlc=vlc; self.instance=vlc.Instance('--no-video-title-show','--quiet','--aout=directsound','--no-volume-save'); self.root=tk.Tk(); self.root.withdraw(); self.root.title('TelaDrop '+VERSION); self.root.protocol('WM_DELETE_WINDOW',self.root.withdraw)
        self.presentation=False;self.desktop_watch=None;self.keys=DesktopKeys()
        if sys.platform!='win32':self.root.bind_all('<F11>',lambda e:self.toggle_presentation())
        self.q=queue.Queue(); self.players={}; self.last=None; self.preview=None; self.preview_visible=False; self.preview_rect=None; self.preview_at=0; self.slots={i:{'uri':'','pid':None} for i in (1,2,3)}; self.ms=monitors(); self.default=None; self.notice=None; self.main_area=cfg.get('main_area'); self.selected=None; self.audio_check_at=0; self.osd=None; self.osd_timer=None; self.osd_pid=None
        self.dark_windows={};self.dark_session=False;self.jobs=Jobs(); self.prepared=Prepared(); self.pairing=Pairing(cfg.get('devices',{})); self.desktop_process=None; self.web_tickets={}; self.upload_dir=BASE/'uploads'
        self.root.after(60,self.tick); self.root.after(500,self.refresh_monitors)
        img=brand_icon(64)
        try:
            from PIL import ImageTk
            self.root.iconphoto(True,ImageTk.PhotoImage(brand_icon(256)))
        except Exception:pass
        from desktop_bubble import DesktopBubble
        self.bubble=DesktopBubble(self,lambda:active_displays(self.ms),regions,grid_for,lambda:cfg['preview_color'])
        self.tray=pystray.Icon('TelaDrop',img,'TelaDrop '+VERSION,menu=pystray.Menu(pystray.MenuItem('Abrir TelaDrop',lambda *_:self.q.put((self.show_desktop,None)),default=True),pystray.MenuItem('Mostrar bolha',lambda *_:self.q.put((self.bubble.show,None))),pystray.MenuItem('Preferencias',lambda *_:self.q.put((self.show_desktop,None))),pystray.MenuItem('Encerrar',lambda *_:self.q.put((self.close,None)))))
        threading.Thread(target=self.tray.run,daemon=True).start()
    def call(self,fn):
        ev=threading.Event(); cancelled=threading.Event(); result=[]
        self.q.put((lambda:None if cancelled.is_set() else fn(),(ev,result)))
        if not ev.wait(10):
            cancelled.set(); raise RuntimeError('GUI timeout')
        if isinstance(result[0],Exception): raise result[0]
        return result[0]
    def tick(self):
        while True:
            try: fn,wait=self.q.get_nowait()
            except queue.Empty: break
            try: value=fn()
            except Exception as e: value=e; logger.exception('Erro GUI')
            if wait: wait[1].append(value); wait[0].set()
        self.check_desktop_keys()
        if self.preview_visible and time.monotonic()-self.preview_at>4: self.hide_preview()
        if time.monotonic()-self.audio_check_at>=.6:
            self.audio_check_at=time.monotonic(); self.sync_audio()
        self.check_auto_takeover()
        for p in list(self.players.values()):
            if isinstance(p['mp'],WebPlayer):
                p['mp'].update()
                while p['mp'].events:
                    event=p['mp'].events.pop(0)
                    try:self.command(dict(event,id=p['id']))
                    except Exception as e:logger.info('Controle recusado: %s',type(e).__name__)
                if p['id'] not in self.players:continue
                if time.monotonic()-p.get('ui_sent_at',0)>.25:
                    p['mp'].send('ui_state',self.player_controls_state(p));p['ui_sent_at']=time.monotonic()
            if 'switch_from' in p or 'resume_variant' in p:self.update_variant(p)
            if p['rate']!=1 and not p.get('native_rate') and time.monotonic()-p['last_seek']>=.5:
                mp=p['mp'];t=mp.get_time();length=mp.get_length();now=time.monotonic();elapsed=min(1,now-p['last_seek']);p['last_seek']=now
                if mp.is_seekable() and mp.is_playing() and t>=0 and length>0:mp.set_time(max(0,min(length-1,t+int((p['rate']-1)*elapsed*1000))))
            if p['mp'].get_state() in (self.vlc.State.Ended,'web-ended'): self.remove(p['id'])
        if not getattr(self,'closing',False):
            self.update_dark_background()
            self.root.after(60,self.tick)

    def check_desktop_keys(self):
        ids=[]
        desktop=getattr(self,'desktop_process',None)
        if desktop is not None and desktop.is_alive():ids.append(desktop.pid)
        ids.extend(p['mp'].process.pid for p in self.players.values() if isinstance(p['mp'],WebPlayer))
        if self.keys.pressed(ids):self.toggle_presentation()

    def start_presentation(self):
        if not self.players:raise SourceError('Abra um vídeo em uma das telas para iniciar.')
        self.presentation=True;self.dark_session=True
        for p in self.players.values():
            win=p.get('win')
            if isinstance(win,WebWindow):p['mp'].send('raise')
            elif win is not None:win.lift()
        event=getattr(self,'desktop_watch',None)
        if event is not None:event.set()
        return {'presentation':True}

    def drawer_model(self):
        """What the bubble drawer shows: playing videos and where each one can go."""
        ms=active_displays(self.ms);players=[]
        for pid,p in list(self.players.items()):
            try:st=self.player_controls_state(p)
            except Exception:st={'title':p.get('title'),'playing':True}
            i=next((k for k,m in enumerate(ms) if m['id']==p.get('monitor')),-1);area=str(p.get('area'))
            where=(f'Tela {i+1} · ' if i>=0 else '')+('tela inteira' if area=='full' else f'região {int(area)+1}' if area.isdigit() else '')
            players.append(dict(id=pid,title=st.get('title') or 'Vídeo',where=where,playing=bool(st.get('playing'))))
        monitors=[]
        for m in ms:
            g=grid_for(m);x0,y0,w,h=m['rect']
            cells=[('full',(0,0,1,1))] if g=='full' else [(str(j),((rx-x0)/w,(ry-y0)/h,rw/w,rh/h)) for j,(rx,ry,rw,rh) in enumerate(regions(m['rect'],g))]
            monitors.append(dict(id=m['id'],rect=m['rect'],cells=[dict(area=a,box=b,pid=next(iter(self.occupants(m['id'],a)),None)) for a,b in cells]))
        return dict(players=players,monitors=monitors)
    def destinations(self,pid):
        """Regions a video can move to, for the player's right-click menu."""
        out=[]
        for i,m in enumerate(active_displays(self.ms)):
            grid=grid_for(m)
            areas=['full'] if grid=='full' else [str(j) for j in range(len(regions(m['rect'],grid)))]+['full']
            for area in areas:
                label=f'Tela {i+1} · '+('tela inteira' if area=='full' else f'região {int(area)+1}')
                out.append((label,(m['id'],area),bool(self.occupants(m['id'],area,exclude={pid}))))
        return out
    def everyone(self,action):
        if action in ('pause','play'):
            for pid in list(self.players):
                try:self.command(dict(action=action,id=pid))
                except (ValueError,KeyError):pass
        else:self.command(dict(action=action))
    def toggle_presentation(self):
        if getattr(self,'presentation',False) or not self.players:
            self.show_desktop();return {'presentation':False}
        return self.start_presentation()

    def player_controls_state(self,p):
        return controls_state(p,self.quality_state(p),not self.audio_target(p)[1])

    def thumbnail(self,pid):
        p=self.players.get(pid)
        if p is None or p.get('backend')=='web':return None
        path=BASE/('preview-'+pid+'.png')
        try:
            if not path.exists():p['mp'].video_take_snapshot(0,str(path),480,0)
            return path.read_bytes() if path.exists() else None
        except (OSError,AttributeError):return None
    def update_dark_background(self):
        if not hasattr(self,'dark_windows'):return
        rects=set()
        if self.dark_session and not self.players:self.dark_session=False
        if self.dark_session:
            for m in active_displays(self.ms):
                players=[p for p in self.players.values() if p['monitor']==m['id']]
                if not players:
                    rects.add(tuple(m['rect']))
                elif not any(p['area']=='full' for p in players):
                    occupied={str(p['area']) for p in players}
                    rects.update(tuple(r) for i,r in enumerate(regions(m['rect'],grid_for(m))) if str(i) not in occupied)
        for rect in self.dark_windows.keys()-rects:self.dark_windows.pop(rect).destroy()
        for rect in rects-self.dark_windows.keys():
            w=tk.Toplevel(self.root);w.withdraw();w.overrideredirect(True);w.configure(bg='black')
            w.attributes('-alpha',0)
            w.deiconify()
            self.geometry(w,rect)
            w.lift()
            w.attributes('-alpha',1)
            w.bind('<Button-1>',lambda e:self.show_desktop())
            self.dark_windows[rect]=w

    def open_desktop_source(self,source,mid,area):
        monitor=next((m for m in active_displays(self.ms) if m['id']==mid),None)
        if monitor is None:raise SourceError('A tela escolhida está indisponível.')
        cells=regions(monitor['rect'],grid_for(monitor))
        if area!='full' and area not in {str(i) for i in range(len(cells))}:
            raise SourceError('A região mudou. Escolha novamente no mapa.')
        pid=self.open_source(source,mid,area)
        self.dark_session=True
        return pid
    def refresh_monitors(self):
        self.ms=monitors(); self.root.after(1500,self.refresh_monitors)
    def geometry(self,win,rect):
        if isinstance(win,WebWindow): win.move_rect(rect); return
        x,y,w,h=rect; win.geometry(f'{w}x{h}+0+0'); win.update_idletasks()
        if sys.platform=='win32':
            u=ctypes.windll.user32; u.GetParent.argtypes=[wt.HWND]; u.GetParent.restype=wt.HWND; u.SetWindowPos.argtypes=[wt.HWND,wt.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wt.UINT]; hwnd=u.GetParent(win.winfo_id()) or win.winfo_id(); u.SetWindowPos(hwnd,None,x,y,w,h,0x14)
        else: win.geometry(f'{w}x{h}{x:+d}{y:+d}')
    def configure_audio_output(self,mp):
        # MMDevice may use a shared Windows audio-session volume. DirectSound
        # controls its own playback buffer instead. Choose before playback.
        rc=mp.audio_output_set('directsound')
        if rc!=0:
            logger.error('DirectSound indisponivel: retorno=%s',rc)
            mp.release()
            raise RuntimeError('Saída DirectSound indisponível. Verifique a instalação do VLC.')
        logger.info('Saída de áudio configurada: directsound')
    def media_for(self,uri,headers=None,local=False):
        media=self.instance.media_new_path(uri) if local else self.instance.media_new(uri)
        for key,value in (headers or {}).items():
            if key in ('user-agent','referer'):
                media.add_option((':http-user-agent=' if key=='user-agent' else ':http-referrer=')+value)
        return media
    def launch(self,uri,mid=None,area=None,local=False,headers=None):
        if not local:
            u=urlsplit(uri); assert u.scheme in ('http','https') and u.hostname
        mid,area=(mid,area) if mid is not None else self.free_destination()
        area=str(area); rect=target_rect(self.ms,mid,area)
        if self.occupants(mid,area): raise ValueError('Regiao ocupada. Escolha outra area.')
        mp=self.instance.media_player_new(); self.configure_audio_output(mp)
        pid=secrets.token_hex(6); win=tk.Toplevel(self.root); win.withdraw(); win.title('TelaDrop Player'); win.overrideredirect(True); panel=tk.Frame(win,bg='black'); panel.pack(fill='both',expand=True)
        media=self.media_for(uri,headers,local)
        mp.set_media(media); win.deiconify(); self.geometry(win,rect); panel.update_idletasks(); mp.set_hwnd(panel.winfo_id()); mp.video_set_mouse_input(False); mp.video_set_key_input(False)
        p={'id':pid,'win':win,'mp':mp,'media':media,'uri':uri,'monitor':mid,'area':area,'volume':DEFAULT_VOLUME,'rate':1,'last_seek':0,'audio_status':None,'source_slot':None,'independent':False,'backend':'vlc','platform':'dlna','title':'Vídeo transmitido'}; self.players[pid]=p; self.last=pid
        from desktop_controls import vlc_bar
        vlc_bar(win,lambda:self.player_controls_state(p),lambda action,value=None:self.command(dict(action=action,value=value,id=pid,**(value if isinstance(value,dict) else {}))),lambda:cfg['preview_color'],
                lambda:self.destinations(pid),self.everyone)
        win.bind('<Escape>',lambda e:self.show_desktop());win.protocol('WM_DELETE_WINDOW',lambda:self.remove(pid));mp.audio_set_volume(0);mp.play();self.audio(pid,feedback=True);return pid
    def open_source(self,source,mid=None,area=None,replace_id=None):
        if source.get('platform')=='mirror':raise SourceError('Espelhamento removido. Compartilhe o link do vídeo.')
        mid,area=(mid,str(area)) if mid is not None else self.free_destination()
        rect=target_rect(self.ms,mid,area)
        occupied=self.occupants(mid,area)
        if replace_id is not None:
            if len(occupied)!=1 or occupied[0]['id']!=replace_id or (occupied[0]['monitor'],occupied[0]['area'])!=(mid,area):raise SourceError('O destino mudou. Confirme novamente.')
        elif occupied:raise SourceError('Regiao ocupada. Escolha outra area.')
        if source['backend']=='web':
            import importlib.util
            if importlib.util.find_spec('webview') is None:
                raise SourceError('Execute Instalar.bat para instalar o player web e instale o Microsoft Edge WebView2 Runtime.')
            pid=secrets.token_hex(6); ticket=secrets.token_urlsafe(24)
            public={k:source[k] for k in ('platform','media_id','channel','video','start','session','is_live','title') if k in source}
            self.web_tickets[ticket]=public
            try: mp=WebPlayer(f'http://localhost:{dlna.PORT}/web-player?t={ticket}',rect,remember_twitch=source['platform']=='twitch')
            except Exception:
                self.web_tickets.pop(ticket,None); raise SourceError('Não foi possível iniciar o player web.') from None
            p={'id':pid,'win':WebWindow(mp),'mp':mp,'media':EmptyMedia(),'uri':source['uri'],'monitor':mid,'area':area,'volume':DEFAULT_VOLUME,'rate':1,'last_seek':0,'audio_status':None,'source_slot':None,'independent':True,'backend':'web','web_ticket':ticket}
            self.players[pid]=p; self.last=pid
            mp.send('theme',cfg['preview_color'])
        else:
            pid=self.launch(source['uri'],mid,area,local=source.get('local',False),headers=source.get('headers'))
            p=self.players[pid]; p['independent']=True
        p['variants']=source.get('variants',[])
        if source.get('media_id'):p['thumbnail']='https://i.ytimg.com/vi/'+source['media_id']+'/hqdefault.jpg'
        elif source.get('channel'):p['thumbnail']='https://static-cdn.jtvnw.net/previews-ttv/live_user_'+source['channel']+'-320x180.jpg'
        p.update(title=source.get('title','Video'),platform=source.get('platform','link'),temporary=source.get('temporary',False),is_live=source.get('is_live') is True)
        if replace_id is not None:self.remove(replace_id)
        self.consume_destination(mid,area); self.audio(pid,feedback=True)
        return pid
    def submit_link(self,d,prepare=False):
        uri=d.get('uri'); mode=d.get('mode','auto')
        if prepare and isinstance(d.get('youtube_metadata'),dict) and uri is None:
            uri=d['youtube_metadata']
        else:
            classify(uri,mode)
        mid=d.get('monitor'); area=d.get('area'); replace_id=d.get('replace_id')
        if replace_id is not None and (not isinstance(replace_id,str) or mid is None or prepare):raise SourceError('Substituicao invalida.')
        if (mid is None)!=(area is None): raise SourceError('Informe monitor e área juntos.')
        def commit(source,cancelled):
            def on_gui():
                if cancelled(): return None
                if prepare:return self.prepared.add(source)
                if d.get('action')=='desktop_open':return self.open_desktop_source(source,mid,area)
                return self.open_source(source,mid,area,replace_id=replace_id) if replace_id is not None else self.open_source(source,mid,area)
            return self.call(on_gui)
        return self.jobs.submit(lambda:resolve_isolated(uri,mode),commit,prepare=prepare)
    def choose_files(self):
        paths=filedialog.askopenfilenames(parent=self.root,title='Abrir vídeos ou áudios no TelaDrop',filetypes=[('Vídeos e áudios',' '.join('*'+e for e in sorted(uploads.MEDIA_EXTENSIONS))),('Todos','*.*')])
        for path in paths:
            try:self.open_source(dict(backend='vlc',uri=path,local=True,title=Path(path).name,platform='arquivo'))
            except Exception:
                self.notice='Não foi possível abrir outro arquivo. Confira a grade e as regiões livres.'; break
    def player_error(self,p):
        if isinstance(p['mp'],WebPlayer):
            p['mp'].update(); return p['mp'].status.get('error')
        if p['mp'].get_state()==self.vlc.State.Error: return 'VLC não conseguiu reproduzir esta fonte. Confira o link e a disponibilidade.'
        return None
    def remove(self,pid):
        p=self.players.pop(pid,None)
        if p: self.notice=None
        if self.osd_pid==pid: self.hide_audio_osd()
        if p: p['mp'].stop(); p['mp'].release(); p['media'].release(); p['win'].destroy()
        if p and 'switch_from' in p:p['switch_from'][0].release()
        if p and p.get('web_ticket'):
            self.web_tickets.pop(p['web_ticket'],None)
        if p:
            try:(BASE/('preview-'+pid+'.png')).unlink(missing_ok=True)
            except OSError:pass
        if p and p.get('temporary'):
            try: Path(p['uri']).unlink(missing_ok=True)
            except OSError: logger.warning('Arquivo temporário será removido ao encerrar')
        for slot in self.slots.values():
            if slot['pid']==pid: slot['pid']=None
        if self.last==pid: self.last=next(reversed(self.players),None)
        if self.selected==pid: self.selected=None; self.audio(next(iter(self.players),None),feedback=True)
        if not self.players and getattr(self,'presentation',False) and not getattr(self,'closing',False):self.show_desktop()
    def audio(self,pid,feedback=False):
        self.selected=pid if pid in self.players else None
        self.sync_audio(force=True)
        if feedback:
            if self.selected: self.show_audio_osd(self.selected)
            else: self.hide_audio_osd()
    def hide_audio_osd(self):
        if self.osd_timer is not None:
            self.root.after_cancel(self.osd_timer); self.osd_timer=None
        if self.osd is not None: self.osd.withdraw()
        self.osd_pid=None
    def show_audio_osd(self,pid):
        # One reusable, non-activating overlay; never interrupts the VLC player.
        try:
            p=self.players[pid]; x,y,w,h=target_rect(self.ms,p['monitor'],p['area'])
            if self.osd is None:
                win=tk.Toplevel(self.root); win.withdraw(); win.overrideredirect(True)
                win.configure(bg='#30243d'); win.attributes('-alpha',0); win.attributes('-topmost',True)
                self.osd=win; self.osd_canvas=tk.Canvas(win,bg='#30243d',highlightthickness=0,bd=0); self.osd_canvas.pack(fill='both',expand=True)
            win=self.osd; c=self.osd_canvas; width=min(300,max(100,w-16)); height=min(76,max(36,h-12))
            left=x+(w-width)//2; top=y+h-height-min(28,max(6,h//12))
            volume=p['volume']; color=cfg['preview_color']; muted=self.audio_target(p)[1]
            c.delete('all'); c.configure(width=width,height=height)
            c.create_text(14,18,anchor='w',fill='white',font=('Segoe UI',11),text='Som silenciado' if muted else 'Áudio ativo')
            c.create_text(width-14,18,anchor='e',fill='white',font=('Segoe UI',13,'bold'),text=f'{volume}%')
            c.create_rectangle(14,height-24,width-14,height-15,fill='#70637e',outline='')
            if volume: c.create_rectangle(14,height-24,14+(width-28)*volume/100,height-15,fill=color,outline='')
            rect=(left,top,width,height)
            if self.osd_pid is None or getattr(self,'osd_rect',None)!=rect:
                if self.osd_pid is None:
                    win.attributes('-alpha',0); win.geometry(f'{width}x{height}{left:+d}{top:+d}'); win.deiconify(); win.update_idletasks()
                if sys.platform=='win32':
                    u=ctypes.windll.user32
                    u.GetAncestor.argtypes=[wt.HWND,wt.UINT]; u.GetAncestor.restype=wt.HWND
                    hwnd=u.GetAncestor(win.winfo_id(),2) or win.winfo_id()
                    u.GetWindowLongW.argtypes=[wt.HWND,ctypes.c_int]; u.GetWindowLongW.restype=ctypes.c_long
                    u.SetWindowLongW.argtypes=[wt.HWND,ctypes.c_int,ctypes.c_long]
                    u.SetWindowLongW(hwnd,-20,u.GetWindowLongW(hwnd,-20)|0x08000000|0x80|0x20)
                    u.SetWindowPos.argtypes=[wt.HWND,wt.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wt.UINT]; u.SetWindowPos.restype=wt.BOOL
                    if not u.SetWindowPos(hwnd,ctypes.c_void_p(-1),left,top,width,height,0x0010|0x0040): raise RuntimeError('OSD position')
                else: win.geometry(f'{width}x{height}{left:+d}{top:+d}'); win.lift()
                win.attributes('-alpha',.86); self.osd_rect=rect
            self.osd_pid=pid
            if self.osd_timer is not None: self.root.after_cancel(self.osd_timer)
            self.osd_timer=self.root.after(int(OSD_SECONDS*1000),self.hide_audio_osd)
        except Exception:
            logger.exception('Falha na indicação de áudio'); self.hide_audio_osd()
    def audio_target(self,p):
        silent=(cfg['exclusive'] and p['id']!=self.selected) or (p['rate']!=1 and not p.get('native_rate'))
        return (0 if silent else p['volume'], bool(silent or p['volume']==0))
    def sync_audio(self,force=False):
        # Keep the saved volume independent of VLC's effective output. Avoid
        # setting mute=True as the usual routing mechanism: some Windows audio
        # outputs retain mute when their output is recreated.
        ordered=sorted(self.players.values(),key=lambda p:p['id']==self.selected)
        for p in ordered:
            mp=p['mp']; volume,mute=self.audio_target(p)
            try:
                actual=mp.audio_get_volume(); muted=mp.audio_get_mute()
                if mute:
                    if force or actual!=0: mp.audio_set_volume(0)
                    # Fallback if the output refuses zero volume.
                    actual=mp.audio_get_volume()
                    if actual!=0 and muted!=1: mp.audio_set_mute(True)
                else:
                    if cfg['exclusive'] and any(isinstance(q['mp'],WebPlayer) and q['id']!=p['id'] and not q['mp'].silence_confirmed() for q in ordered):
                        mp.audio_set_volume(0); continue
                    # Unmute first, then restore the saved volume; retry after
                    # VLC initializes or if either operation did not take effect.
                    if force or muted!=0: mp.audio_set_mute(False)
                    if force or actual!=volume or muted!=0: mp.audio_set_volume(volume)
                    if mp.audio_get_mute()==1: mp.audio_set_mute(False)
            except Exception:
                if force: logger.exception('Falha ao aplicar controle de áudio')
        # Read all players AFTER the last write, not just after each individual
        # write. Shared output bugs can otherwise falsely confirm every player.
        for p in ordered:
            mp=p['mp']; volume,mute=self.audio_target(p)
            try:
                actual=mp.audio_get_volume(); muted=mp.audio_get_mute()
                confirmed=(actual==0 or muted==1) if mute else (actual==volume and muted==0)
                status={'backend':'web' if isinstance(mp,WebPlayer) else 'directsound','desired_volume':volume,'desired_mute':mute,'actual_volume':actual,'actual_mute':muted,'confirmed':confirmed}
                if force or p.get('audio_status')!=status:
                    logger.info('Audio player=%s selected=%s target=%s actual=%s mute=%s confirmed=%s',p['id'],p['id']==self.selected,volume,actual,muted,confirmed)
                p['audio_status']=status
            except Exception:
                p['audio_status']=None
                if force: logger.exception('Falha no controle de áudio')
    def move(self,pid,mid,area):
        p=self.players[pid]; area=str(area); rect=target_rect(self.ms,mid,area)
        others=self.occupants(mid,area,exclude={pid})
        if len(others)>1: raise ValueError('Destino ocupado por vários vídeos. Libere a região primeiro.')
        if others:
            other=others[0]; old=(p['monitor'],p['area'])
            if self.occupants(*old,exclude={pid,other['id']}) or self.overlap(rect,target_rect(self.ms,*old)):
                raise ValueError('Não há espaço para trocar os vídeos sem sobrepor.')
            self.geometry(other['win'],target_rect(self.ms,*old)); other.update(monitor=old[0],area=old[1])
        self.geometry(p['win'],rect); p.update(monitor=mid,area=area); self.hide_preview()
        if self.osd_pid in ({pid}|{q['id'] for q in others}): self.show_audio_osd(self.osd_pid)
    @staticmethod
    def overlap(a,b):
        return a[0]<b[0]+b[2] and b[0]<a[0]+a[2] and a[1]<b[1]+b[3] and b[1]<a[1]+a[3]
    def occupants(self,mid,area,exclude=()):
        rect=target_rect(self.ms,mid,area); result=[]
        for p in self.players.values():
            if p['id'] in exclude: continue
            try:
                if self.overlap(rect,target_rect(self.ms,p['monitor'],p['area'])): result.append(p)
            except (StopIteration,AssertionError,ValueError): pass
        return result
    def get_main_area(self):
        area=getattr(self,'main_area',None)
        if area is None: return None
        try: target_rect(self.ms,*area)
        except (StopIteration,AssertionError,ValueError,TypeError): return None
        return tuple(area)
    def set_main_area(self,mid=None,area=None):
        if mid is None: self.main_area=None
        else:
            area=str(area); target_rect(self.ms,mid,area)
            if len(self.occupants(mid,area))>1: raise ValueError('Escolha uma região com no máximo um vídeo.')
            self.main_area=(mid,area)
        cfg['main_area']=self.main_area; save(); self.hide_preview()
        return {'main_area':self.main_area}
    def select_video(self,pid):
        main=self.get_main_area(); p=self.players[pid]
        if main and (p['monitor'],p['area'])!=main:
            self.move(pid,*main)
        self.hide_preview(); self.audio(pid,feedback=True)
        return {'selected':self.selected,'audio_status':p.get('audio_status')}
    def show_preview(self,mid,area):
        rect=target_rect(self.ms,mid,area)
        self.preview_at=time.monotonic()
        if self.preview_visible and self.preview_rect==rect: return
        if self.preview is None:
            w=tk.Toplevel(self.root); w.withdraw(); w.overrideredirect(True)
            w.configure(bg=cfg['preview_color']); w.attributes('-alpha',0); w.attributes('-topmost',True)
            self.preview=w
        w=self.preview
        x,y,width,height=rect
        if not self.preview_visible:
            w.attributes('-alpha',0); w.geometry(f'{width}x{height}{x:+d}{y:+d}'); w.deiconify(); w.update_idletasks()
        if sys.platform=='win32':
            u=ctypes.windll.user32
            u.GetAncestor.argtypes=[wt.HWND,wt.UINT]; u.GetAncestor.restype=wt.HWND
            hwnd=u.GetAncestor(w.winfo_id(),2) or w.winfo_id()
            u.GetWindowLongW.argtypes=[wt.HWND,ctypes.c_int]; u.GetWindowLongW.restype=ctypes.c_long
            u.SetWindowLongW.argtypes=[wt.HWND,ctypes.c_int,ctypes.c_long]
            if not self.preview_visible:
                u.SetWindowLongW(hwnd,-20,u.GetWindowLongW(hwnd,-20)|0x08000000|0x80|0x20)
            u.SetWindowPos.argtypes=[wt.HWND,wt.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wt.UINT]; u.SetWindowPos.restype=wt.BOOL
            if not u.SetWindowPos(hwnd,ctypes.c_void_p(-1),x,y,width,height,0x0010|0x0040):
                raise RuntimeError('Não foi possível posicionar a prévia')
        else:
            w.geometry(f'{width}x{height}{x:+d}{y:+d}'); w.lift()
        if not self.preview_visible: w.attributes('-alpha',.42)
        self.preview_rect=rect; self.preview_visible=True
    def hide_preview(self):
        if self.preview_visible:
            self.preview.withdraw(); self.preview_visible=False; self.preview_rect=None
    def set_preview_color(self,value):
        if not valid_color(value): raise ValueError('Cor invalida')
        cfg['preview_color']=value.lower(); save()
        if self.preview is not None: self.preview.configure(bg=cfg['preview_color'])
        for p in getattr(self,'players',{}).values():
            if p.get('backend')=='web':p['mp'].send('theme',cfg['preview_color'])
        return {'preview_color':cfg['preview_color']}
    def choose_preview_color(self,button):
        _,value=colorchooser.askcolor(color=cfg['preview_color'],parent=self.root,title='Cor do destaque')
        if value:
            self.set_preview_color(value); button.configure(text='Cor do destaque: '+cfg['preview_color'])
    def free_destination(self):
        # Prefer the explicitly selected next region, then the optional main area,
        # then configured grid cells. Never fall back to an overlapping fullscreen.
        preferred=getattr(self,'default',None)
        main=self.get_main_area()
        options=([preferred] if preferred else [])+([main] if main else [])
        active=active_displays(self.ms); allowed={m['id'] for m in active}
        options=[d for d in options if d[0] in allowed]
        options += [(m['id'],'full' if grid_for(m)=='full' else str(i)) for m in active for i in range(len(regions(m['rect'],grid_for(m))))]
        for mid,area in options:
            try:
                if not self.occupants(mid,area): return mid,area
            except (StopIteration,AssertionError,ValueError): continue
        self.notice='Todas as regiões estao ocupadas. Encerre ou mova um vídeo.'
        raise ValueError(self.notice)
    def consume_destination(self,mid,area):
        self.default=None; self.notice=None
    def route_cast(self,d,peer):
        now=time.monotonic()
        routes={ip:r for ip,r in getattr(self,'cast_routes',{}).items() if r['expires']>now}
        self.cast_routes=routes
        if d['action']=='cast_cancel':
            if peer in routes and routes[peer]['ticket']==d.get('ticket'):routes.pop(peer)
            return {}
        ticket=d.get('ticket')
        if not isinstance(ticket,str) or not re.fullmatch(r'[a-fA-F0-9-]{36}',ticket):raise SourceError('Seleção inválida.')
        mid,area=d.get('monitor'),str(d.get('area'))
        target_rect(self.ms,mid,area)
        if self.occupants(mid,area):raise SourceError('A região escolhida está ocupada.')
        routes[peer]=dict(ticket=ticket,monitor=mid,area=area,expires=now+25)
        return {}
    def set_dlna_uri(self,session,uri,peer,metadata=None):
        from variants import from_dlna
        if metadata or uri!=session.get('uri'):
            session['variants']=from_dlna(uri,metadata)
        route=getattr(self,'cast_routes',{}).pop(peer,None)
        if route is None and session.get('uri')==uri and session.get('peer')==peer:
            route=session.get('route')
        session.update(uri=uri,released=False,peer=peer,route=route if route and route['expires']>time.monotonic() else None)
    def dlna_play(self,slot):
        current=self.slots[slot]; p=self.players.get(current['pid']); uri=current['uri']
        if not uri and current.get('released'): return
        route=current.get('route')
        if p and p['uri']==uri and not route:
            if current.get('variants'):p['variants']=current['variants']
            self.command({'action':'play','id':p['id']})
            return
        u=urlsplit(uri)
        if u.scheme not in ('http','https') or not u.hostname: raise ValueError('URL não suportada')
        if route:
            mid,area=route['monitor'],route['area']
            if route['expires']<=time.monotonic() or self.occupants(mid,area):
                raise SourceError('Escolha a região novamente.')
        if not route:
            if p:self.remove(p['id'])
            mid,area=self.free_destination()
        current['pid']=self.launch(uri,mid,area)
        if p and route:p.update(source_slot=None,independent=True)
        self.players[current['pid']]['variants']=current.get('variants',[])
        current.pop('route',None)
        self.consume_destination(mid,area)
        current['released']=False
        self.players[current['pid']]['source_slot']=slot
    def check_auto_takeover(self,now=None):
        now=time.monotonic() if now is None else now
        for p in list(self.players.values()):
            slot=p.get('source_slot')
            if not cfg['auto_takeover'] or slot is None or p.get('independent') or self.slots[slot]['pid']!=p['id']:
                p.pop('playing_since',None); continue
            if not p['mp'].is_playing():
                p.pop('playing_since',None); continue
            since=p.setdefault('playing_since',now)
            if now-since>=AUTO_TAKEOVER_DELAY:
                try: self.take_over(p['id'])
                except ValueError: p.pop('playing_since',None)
    def set_auto_takeover(self,value):
        if not isinstance(value,bool): raise ValueError('Valor invalido')
        cfg['auto_takeover']=value
        for p in self.players.values(): p.pop('playing_since',None)
        save()
        return {'auto_takeover':value}
    def take_over(self,pid):
        p=self.players[pid]
        if p.get('independent'): return {}
        slot=p.get('source_slot')
        if slot is None or self.slots[slot]['pid']!=pid: raise ValueError('Vídeo não está conectado a um receptor DLNA')
        if not p['mp'].is_playing(): raise ValueError('Inicie a reprodução antes de assumir o controle')
        # Transfer control ownership only; keep the same media/player and its position.
        # Do not renew credentials, copy media or bypass server-side restrictions.
        self.slots[slot].update(pid=None,uri='',released=True)
        p.update(independent=True,source_slot=None)
        logger.info('Controle local assumido; slot=%s liberado',slot)
        return {}
    def command(self,d):
        action=d['action']; pid=d.get('id',self.last)
        if action=='presentation':return self.start_presentation()
        if action=='toggle_presentation':return self.toggle_presentation()
        if action=='show_menu':self.show_desktop();return {'presentation':False}
        if action=='startup':
            from windows_setup import set_startup
            if not isinstance(d.get('value'),bool):raise SourceError('Valor invalido.')
            set_startup(d['value']);return {'startup':d['value']}
        if action=='close_all':
            for video in list(self.players):self.remove(video)
            return {}
        if action=='display_profile':
            value=d.get('value')
            if value is None:value={}
            if not isinstance(value,dict):raise SourceError('Perfil de telas inválido.')
            profile=display_profile(self.ms,value)
            check_custom_positions(self.ms,profile)
            allowed={m['id'] for m in active_displays(self.ms,profile)}
            if any(p['monitor'] not in allowed for p in self.players.values()):raise SourceError('Mova ou encerre os vídeos antes de ocultar um monitor.')
            cfg['display_profile']=profile if value else {}
            if self.default and self.default[0] not in allowed:self.default=None
            if self.main_area and self.main_area[0] not in allowed:self.main_area=None;cfg['main_area']=None
            save();self.hide_preview();return {'display_profile':profile}
        if action=='grid':
            mid=d.get('monitor'); m=next((m for m in self.ms if m['id']==mid),None)
            if m is None or d.get('value') not in allowed_grids(m):raise SourceError('Grade inválida para a orientação real do monitor.')
            if any(p['monitor']==mid for p in self.players.values()):raise SourceError('Encerre os vídeos deste monitor antes de alterar a grade.')
            self.set_grid(mid,d['value'],None);return {}
        if action=='play_prepared':
            token=d.get('prepared_id');source=self.prepared.get(token)
            mid=d.get('monitor');area=d.get('area')
            if (mid is None)!=(area is None):raise SourceError('Informe monitor e área juntos.')
            replace_id=d.get('replace_id')
            if replace_id is not None and (not isinstance(replace_id,str) or mid is None):raise SourceError('Substituicao invalida.')
            pid=self.open_source(source,mid,area,replace_id=replace_id) if replace_id is not None else self.open_source(source,mid,area)
            self.prepared.consume(token);return {'id':pid}
        if action=='cancel_job': return self.jobs.cancel(d['job_id'])
        if action=='auto_takeover': return self.set_auto_takeover(d.get('value'))
        if action=='main_area': return self.set_main_area(d.get('monitor'),d.get('area'))
        if action=='preview_color': return self.set_preview_color(d.get('value'))
        if action=='preview': self.show_preview(d['monitor'],d['area']); return {}
        if action=='cancel': self.hide_preview(); return {}
        if action=='default':
            area=str(d['area']); mid=d['monitor']; target_rect(self.ms,mid,area)
            if self.occupants(mid,area): raise ValueError('Região ocupada. Escolha um espaço livre.')
            self.default=(mid,area); self.show_preview(*self.default); return {}
        if action=='test_video':
            clip=int(d['value']); assert clip in (1,2)
            mid,area=self.free_destination(); pid=self.launch(str(Path(__file__).with_name(f'teste-{clip}.mp4')),mid,area,local=True); self.consume_destination(mid,area); return {'id':pid}
        if action=='open':
            source=classify(d['uri'],d.get('mode','auto'))
            if source['backend']=='extract': raise SourceError('Envie este link pelo painel para prepara-lo em segundo plano.')
            return {'id':self.open_source(source,d.get('monitor'),d.get('area'))}
        p=self.players[pid]; mp=p['mp']
        if action=='quality':
            value=d.get('value')
            if value not in [q['id'] for q in self.quality_state(p).get('qualities',[])]:raise SourceError('Esta qualidade não está disponível.')
            if p.get('backend')=='web':mp.send('quality',value)
            elif p.get('variants'):
                target=next(q for q in p['variants'] if q['id']==value)
                if p.get('active_uri',p['uri'])==target['uri']:return {}
                if 'switch_from' in p:raise SourceError('Aguarde a troca de fonte.')
                position=max(0,mp.get_time())
                paused=mp.get_state()==self.vlc.State.Paused
                media=self.media_for(target['uri'],target['headers'])
                p['switch_from']=(p['media'],p.get('active_uri',p['uri']),position,paused,time.monotonic())
                mp.set_media(media)
                p.update(media=media,active_uri=target['uri'])
                if mp.play()==-1:
                    self.restore_variant(p)
                    raise SourceError('Não foi possível abrir a fonte.')
                self.sync_audio(force=True)
            elif mp.video_set_track(int(value))!=0:raise SourceError('O player não aceitou a faixa selecionada.')
            return {}
        if action=='twitch_chrome':
            if p.get('platform')!='twitch':raise SourceError('Selecione um vídeo da Twitch.')
            open_twitch_chrome(p['uri'])
            mp.set_pause(1)
            return {}
        if action=='take_over': return self.take_over(pid)
        if action=='move': self.move(pid,d['monitor'],d['area'])
        elif action=='select': return self.select_video(pid)
        elif action=='close': self.remove(pid)
        elif action in ('volume','volume_delta'):
            value=int(d['value']); value=p['volume']+value if action=='volume_delta' else value
            p['volume']=max(0,min(100,value)); self.sync_audio(force=True)
            if pid==self.selected: self.show_audio_osd(pid)
            return {'volume':p['volume']}
        elif action=='play':mp.play()
        elif action=='pause':mp.set_pause(1)
        elif action in ('seek','jump'):
            seek_player(p,float(d['value']),relative=action=='jump')
        elif action=='rate':
            r=float(d['value']); assert r in (-16,-8,-4,-2,.5,.75,1,1.25,1.5,2,4,8,16)
            if r!=1 and not mp.is_seekable(): raise ValueError('Fonte não permite busca')
            if p.get('backend')=='web':
                native=r in getattr(mp,'status',{}).get('rates',[1])
                mp.send('rate',r if native else 1)
            else:
                native=r>0 and callable(getattr(mp,'set_rate',None)) and mp.set_rate(r)==0
                if not native and callable(getattr(mp,'set_rate',None)):mp.set_rate(1)
            p.update(rate=r,native_rate=native,last_seek=time.monotonic());mp.play();self.audio(self.selected)
        else: raise ValueError('Comando desconhecido')
        return {}
    def restore_variant(self,p):
        old,uri,position,paused,_=p.pop('switch_from')
        mp=p['mp']
        mp.set_media(old)
        p['media'].release()
        p.update(media=old,active_uri=uri)
        mp.play()
        p['resume_variant']=(position,paused,time.monotonic())
        self.notice='A fonte falhou. Voltando à fonte anterior.'

    def update_variant(self,p):
        mp=p['mp']
        switch=p.get('switch_from')
        if switch:
            state=mp.get_state()
            if state in (self.vlc.State.Error,self.vlc.State.Ended) or time.monotonic()-switch[4]>15:
                self.restore_variant(p)
            elif state==self.vlc.State.Playing:
                old,_,position,paused,_=p.pop('switch_from')
                old.release()
                p['resume_variant']=(position,paused,time.monotonic())
        resume=p.get('resume_variant')
        if resume and mp.is_playing():
            position,paused,start=resume
            if position and mp.is_seekable():mp.set_time(position)
            elif position and time.monotonic()-start<1:return
            if paused:mp.set_pause(1)
            p.pop('resume_variant')

    def quality_state(self,p):
        if p.get('variants'):
            rows=p['variants']
            return dict(qualities=[dict(id=q['id'],label=q['label']) for q in rows],
                        quality=next((q['id'] for q in rows if q['uri']==p.get('active_uri',p['uri'])),None))
        mp=p['mp']
        if p.get('backend')=='web':
            if p.get('platform')=='twitch':
                state=getattr(mp,'status',{})
                return {'qualities':state.get('qualities',[]),'quality':state.get('quality')}
            return {}
        # Some VLC sources expose several named resolution tracks.
        describe=getattr(mp,'video_get_track_description',None)
        if not callable(describe):return {}
        try:
            choices=[]
            for track,label in describe() or []:
                if isinstance(label,bytes):label=label.decode('utf-8','replace')
                if track>=0 and re.search(r'\b(?:\d{3,4}p(?:\d{2})?|\d{3,4}[x×]\d{3,4})\b',str(label),re.I):
                    choices.append({'id':str(track),'label':label})
            if len(choices)>1:return {'qualities':choices,'quality':str(mp.video_get_track())}
        except (TypeError,ValueError,AttributeError):pass
        return {}

    def snapshot(self):
        from windows_setup import startup_enabled
        return {'startup':startup_enabled(),'apk_available':(Path(__file__).with_name('runtime_assets')/'TelaDrop-Android.apk').exists(),**(self.pairing.snapshot() if hasattr(self,'pairing') else {'paired':True,'phone_online':False}),'version':VERSION,'android_version_code':ANDROID_VERSION_CODE,'presentation':getattr(self,'presentation',False),'jobs':self.jobs.snapshot() if hasattr(self,'jobs') else [],'notice':getattr(self,'notice',None),'main_area':self.get_main_area(),'auto_takeover':cfg['auto_takeover'],'preview_color':cfg['preview_color'],'display_profile':display_profile(self.ms),'detected_monitors':[monitor_layout(m) for m in self.ms],'monitors':[monitor_layout(m) for m in active_displays(self.ms)],'default':self.default,'selected':self.selected,'players':[dict(id=p['id'],is_live=is_live(p),thumbnail=p.get('thumbnail'),**self.quality_state(p),backend=p.get('backend','vlc'),platform=p.get('platform','dlna'),title=p.get('title','Video'),error=self.player_error(p),independent=p.get('independent',False),source_slot=p.get('source_slot'),monitor=p['monitor'],area=p['area'],volume=p['volume'],audio_active=not self.audio_target(p)[1],audio_status=p.get('audio_status'),rate=p['rate'],time=max(0,p['mp'].get_time())//1000,duration=max(0,p['mp'].get_length())//1000,playing=p['mp'].is_playing()==1,seekable=bool(p['mp'].is_seekable())) for p in self.players.values()]}
    def set_grid(self,mid,value,var):
        m=next(m for m in self.ms if m['id']==mid); old=grid_for(m)
        if value not in allowed_grids(m):raise SourceError('Grade inválida para este monitor.')
        if any(p['monitor']==mid for p in self.players.values()):
            if var is not None:var.set(old)
            return
        cfg['screens'].setdefault(mid,{}).update(grid=value)
        if self.main_area and self.main_area[0]==mid: self.main_area=None; cfg['main_area']=None
        if self.default and self.default[0]==mid: self.default=None
        save()
    def show_desktop(self):
        import multiprocessing
        self.presentation=False
        if self.desktop_process is not None and self.desktop_process.is_alive():
            self.desktop_focus.set()
            return
        url=f'http://localhost:{dlna.PORT}/desktop?token={cfg["token"]}'
        ctx=multiprocessing.get_context('spawn')
        self.desktop_focus=ctx.Event();self.desktop_watch=ctx.Event()
        self.desktop_process=ctx.Process(target=desktop_worker,args=(url,self.desktop_focus,self.desktop_watch),daemon=True)
        self.desktop_process.start()
    def pair_phone(self,d):
        previous=dict(self.pairing.devices)
        result=self.pairing.ping(d.get('device_id')) if d.get('action')=='ping' else self.pairing.register(d.get('device_id'),d.get('name','Android'))
        if previous!=self.pairing.devices:cfg['devices']=dict(self.pairing.devices);save()
        return result
    def show_pairing_qr(self):
        try:
            import qrcode
            from PIL import ImageTk
        except ImportError:
            self.notice='Execute Instalar.bat para instalar o suporte a QR Code.'
            from tkinter import messagebox
            messagebox.showinfo('TelaDrop','Execute Instalar.bat para instalar o suporte a QR Code.',parent=self.root);return
        window=tk.Toplevel(self.root);window.title('TelaDrop — conectar celular');window.resizable(False,False)
        frame=ttk.Frame(window,padding=18);frame.pack()
        ttk.Label(frame,text='No APK, toque QR Code',font=('Segoe UI',16)).pack(pady=(0,10))
        url=f'http://{dlna.ip_for()}:{dlna.PORT}/control-ui?token={cfg["token"]}'
        image=qrcode.make(url,box_size=6,border=4).convert('RGB')
        window.qr_image=ImageTk.PhotoImage(image)
        ttk.Label(frame,image=window.qr_image).pack()
        ttk.Label(frame,text='Use o mesmo Wi-Fi do PC. O código contem sua chave de conexão.').pack(pady=10)
    def settings(self):
        for c in self.root.winfo_children():
            if not isinstance(c,tk.Toplevel): c.destroy()
        self.root.deiconify(); self.root.geometry('640x700'); self.root.configure(bg='#17232d'); frame=ttk.Frame(self.root,padding=15); frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='TelaDrop '+VERSION,font=('Segoe UI',20)).pack(anchor='w'); ttk.Label(frame,text='Pronto para receber · em apps com Transmitir, escolha TelaDrop').pack(anchor='w')
        ttk.Button(frame,text='Mostrar QR Code para conectar o celular',command=self.show_pairing_qr).pack(anchor='w',pady=8)
        for i,m in enumerate(self.ms):
            line=ttk.Frame(frame); line.pack(fill='x',pady=8); ttk.Label(line,text=f'Monitor {i+1}: {m["rect"][2]} x {m["rect"][3]}').pack(side='left'); v=tk.StringVar(value=grid_for(m)); combo=ttk.Combobox(line,textvariable=v,values=allowed_grids(m),state='readonly',width=8); combo.pack(side='right'); combo.bind('<<ComboboxSelected>>',lambda e,m=m,v=v:self.set_grid(m['id'],v.get(),v))
        import webbrowser
        ttk.Button(frame,text='Abrir arquivos do PC',command=self.choose_files).pack(anchor='w',pady=6)
        color_button=ttk.Button(frame,text='Cor do destaque: '+cfg['preview_color']); color_button.configure(command=lambda:self.choose_preview_color(color_button)); color_button.pack(anchor='w',pady=8)
        auto=tk.BooleanVar(value=cfg['auto_takeover']); ttk.Checkbutton(frame,text='Assumir controle automaticamente',variable=auto,command=lambda:self.set_auto_takeover(auto.get())).pack(anchor='w',pady=6)
        from windows_setup import startup_enabled,set_startup
        startup=tk.BooleanVar(value=startup_enabled())
        def startup_changed():
            try:set_startup(startup.get())
            except Exception:startup.set(startup_enabled());self.notice='Não foi possível alterar a inicialização automática.'
        ttk.Checkbutton(frame,text='Iniciar com o Windows (esta pasta)',variable=startup,command=startup_changed).pack(anchor='w',pady=6)
        ttk.Label(frame,text='full: inteira | h: colunas | v: linhas | 4: quadrantes (sem vídeo ativo)').pack(anchor='w'); ttk.Button(frame,text='Ocultar na bandeja',command=self.root.withdraw).pack(pady=12); ttk.Button(frame,text='Encerrar todos os vídeos',command=lambda:[self.remove(p) for p in list(self.players)]).pack()
    def close(self):
        self.closing=True; self.bubble.close(); self.jobs.close()
        for p in list(self.players): self.remove(p)
        if self.desktop_process is not None and self.desktop_process.is_alive():self.desktop_process.terminate()
        self.tray.stop(); self.root.destroy()

def slot_uid(slot):
    return dlna.UID if slot==1 else dlna.UID[:-1]+str(slot)
def slot_prefix(slot): return '' if slot==1 else f'/slot{slot}'
def slot_descriptor(slot):
    prefix=slot_prefix(slot)
    return dlna.descriptor().replace(dlna.UID,slot_uid(slot)).replace('<friendlyName>TelaDrop</friendlyName>',f'<friendlyName>TelaDrop{ "" if slot==1 else " "+str(slot)}</friendlyName>').replace('URL>/','URL>'+prefix+'/')
def discover_slots():
    group='239.255.255.250'
    try:
        sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM,socket.IPPROTO_UDP)
        sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); sock.bind(('',1900))
        sock.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,socket.inet_aton(group)+socket.inet_aton(dlna.ip_for()))
        while True:
            data,addr=sock.recvfrom(8192); msg=data.decode(errors='replace')
            headers=dict((k.strip().lower(),v.strip()) for k,v in (line.split(':',1) for line in msg.splitlines()[1:] if ':' in line))
            if not msg.startswith('M-SEARCH') or 'ssdp:discover' not in headers.get('man',''): continue
            for slot in (1,):
                uid=slot_uid(slot)
                for t in [uid if t==dlna.UID else t for t in dlna.TYPES]:
                    if headers.get('st') not in (t,'ssdp:all'): continue
                    usn=uid if t==uid else uid+'::'+t
                    response=f'HTTP/1.1 200 OK\r\nCACHE-CONTROL: max-age=120\r\nEXT:\r\nLOCATION: http://{dlna.ip_for(addr[0])}:{dlna.PORT}{slot_prefix(slot)}/description.xml\r\nSERVER: Windows UPnP/1.0 TelaDrop/0.6.0-beta.4\r\nST: {t}\r\nUSN: {usn}\r\n\r\n'
                    sock.sendto(response.encode(),addr)
    except Exception: logger.exception('Falha SSDP')

class Handler(dlna.Handler):
    def setup(self):
        super().setup(); self.connection.settimeout(120)
    def reply_bytes(self,code,data,kind,attachment=None):
        self.send_response(code);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
        if attachment:self.send_header('Content-Disposition','attachment; filename="'+attachment+'"')
        self.end_headers();self.wfile.write(data)
    def reply(self,code,body,kind='text/xml; charset=utf-8'):
        data=body.encode('utf-8'); self.send_response(code)
        self.send_header('Content-Type',kind); self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','strict-origin')
        if urlsplit(self.path).path=='/web-player':self.send_header('Permissions-Policy','fullscreen=()')
        if getattr(self,'_control_cookie',False):self.send_header('Set-Cookie','TelaDrop-Control='+cfg['token']+'; Path=/; HttpOnly; SameSite=Strict')
        self.end_headers(); self.wfile.write(data)
    def slot_path(self):
        path=urlsplit(self.path).path
        for slot in (2,3):
            prefix=slot_prefix(slot)
            if path.startswith(prefix+'/'): return slot,path[len(prefix):]
        return 1,path
    def log_message(self, fmt, *args):
        # pythonw.exe has no stderr; never log query strings or tokens.
        if fmt == '"%s" %s %s' and len(args)>=2:
            logger.info('%s %s %s', self.command, urlsplit(self.path).path, args[1])

    def authorized(self,allow_cookie=False):
        from urllib.parse import parse_qs
        token=self.headers.get('X-TelaDrop-Token','') or parse_qs(urlsplit(self.path).query).get('token',[''])[0]
        if not token and allow_cookie:
            from http.cookies import SimpleCookie
            try:
                cookies=SimpleCookie(self.headers.get('Cookie','')); token=cookies['TelaDrop-Control'].value if 'TelaDrop-Control' in cookies else ''
            except Exception:token=''
        return secrets.compare_digest(token.encode('utf-8'),cfg['token'].encode('utf-8'))
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=='/web-player':
            if self.client_address[0] not in ('127.0.0.1','::1'): return self.reply(403,'Acesso local apenas','text/plain')
            ticket=parse_qs(urlsplit(self.path).query).get('t',[''])[0]
            try: source=app.call(lambda:app.web_tickets.get(ticket))
            except Exception: return self.reply(503,'Player indisponivel','text/plain')
            if source is None or source.get('platform')=='mirror':return self.reply(403,'Player invalido','text/plain')
            payload=json.dumps(source).replace('<',r'\u003c')
            page=Path(__file__).with_name('web_player.html').read_text(encoding='utf-8').replace('__TELADROP_SOURCE__',payload)
            return self.reply(200,page,'text/html; charset=utf-8')
        if path=='/api/thumbnail':
            if not self.authorized(allow_cookie=True):return self.reply(403,'','text/plain')
            pid=parse_qs(urlsplit(self.path).query).get('id',[''])[0]
            data=app.call(lambda:app.thumbnail(pid))
            return self.reply_bytes(200,data,'image/png') if data else self.reply(404,'','text/plain')
        if path=='/api/pair/qr':
            if not self.authorized():return self.reply(403,'{}','application/json')
            try:
                import qrcode,io
                ip=dlna.ip_for();url=f'http://{ip}:{dlna.PORT}/control-ui?token={cfg["token"]}'
                out=io.BytesIO();qrcode.make(url,box_size=6,border=4).save(out,format='PNG');return self.reply_bytes(200,out.getvalue(),'image/png')
            except Exception:return self.reply(503,'QR Code indisponivel. Execute Instalar.bat.','text/plain')
        if path=='/download/android':
            if not self.authorized():return self.reply(403,'','text/plain')
            apk=Path(__file__).with_name('runtime_assets')/'TelaDrop-Android.apk'
            if not apk.exists():return self.reply(404,'APK indisponivel neste PC. Consulte LEIA-ME.txt.','text/plain')
            return self.reply_bytes(200,apk.read_bytes(),'application/vnd.android.package-archive',attachment='TelaDrop-Android.apk')
        if path=='/api/job':
            if not self.authorized():return self.reply(403,'{}','application/json')
            try:
                jid=parse_qs(urlsplit(self.path).query).get('id',[''])[0]
                return self.reply(200,json.dumps(app.jobs.get(jid)),'application/json')
            except SourceError as e:return self.reply(404,json.dumps({'error':str(e)}),'application/json')
        if path=='/capture-ui':return self.reply(410,'Espelhamento removido.','text/plain')
        if path.startswith('/ui/'):
            # The desktop window's own files (new interface). Only what ships in ui/ is served.
            if not self.authorized(allow_cookie=True):return self.reply(403,'','text/plain')
            name=path[4:]
            kinds={'.css':'text/css; charset=utf-8','.js':'application/javascript; charset=utf-8'}
            target=Path(__file__).with_name('ui')/name
            if '/' in name or '\\' in name or Path(name).suffix not in kinds or not target.is_file():return self.reply(404,'','text/plain')
            return self.reply(200,target.read_text(encoding='utf-8'),kinds[Path(name).suffix])
        if path in ('/desktop-ui.css','/desktop-ui.js'):
            return self.reply(200,Path(__file__).with_name(path[1:]).read_text(encoding='utf-8'),'text/css; charset=utf-8' if path.endswith('.css') else 'application/javascript; charset=utf-8')
        if path in ('/control-ui','/desktop','/api/state'):

            document=path in ('/control-ui','/desktop')
            if not self.authorized(allow_cookie=document): return self.reply(403,'Não autorizado','text/plain')
            self._control_cookie=document
            try:
                if path=='/desktop' and (Path(__file__).with_name('ui')/'desktop.html').is_file():
                    return self.reply(200,(Path(__file__).with_name('ui')/'desktop.html').read_text(encoding='utf-8'),'text/html; charset=utf-8')
                if path in ('/control-ui','/desktop'): return self.reply(200,Path(__file__).with_name('control.html').read_text(encoding='utf-8'),'text/html; charset=utf-8')
                state=app.call(app.snapshot)
                if self.client_address[0] in ('127.0.0.1','::1') and parse_qs(urlsplit(self.path).query).get('desktop')==['1']:
                    bubble=getattr(app,'bubble',None)
                    state['detected_video']=app.call(bubble.detected) if bubble else None
                return self.reply(200,json.dumps(state),'application/json')
            except (BrokenPipeError, ConnectionResetError):
                return
            except Exception:
                logger.exception('Falha ao atender %s',path)
                return self.reply(500,'Erro interno do TelaDrop. Consulte http.log.','text/plain; charset=utf-8')
        slot,path=self.slot_path()
        if slot!=1: return self.reply(404,'Receptor desativado','text/plain')
        if path=='/description.xml': return self.reply(200,slot_descriptor(slot))
        super().do_GET()
    def do_POST(self):
        path=urlsplit(self.path).path
        if path=='/api/pair':
            if not self.authorized():return self.reply(403,'{}','application/json')
            try:
                n=int(self.headers.get('Content-Length',0))
                if not 0<n<=4096:raise SourceError('Conexao invalida.')
                d=json.loads(self.rfile.read(n));out=app.call(lambda:app.pair_phone(d));return self.reply(200,json.dumps(out),'application/json')
            except Exception:return self.reply(400,json.dumps({'error':'Não foi possível conectar o celular. Leia o QR Code novamente.'}),'application/json')
        if path=='/api/mirror':
            self.close_connection=True
            return self.reply(410,json.dumps({'error':'Espelhamento removido. Compartilhe o link do vídeo.'}),'application/json')
        if path=='/api/upload':

            if not self.authorized():return self.reply(403,'{}','application/json')
            source=None
            try:
                n=int(self.headers.get('Content-Length','0'))
                if self.headers.get('Transfer-Encoding'):raise SourceError('Envio sem tamanho definido não é suportado.')
                query=parse_qs(urlsplit(self.path).query)
                desktop=query.get('desktop')==['1']
                if desktop and self.client_address[0] not in ('127.0.0.1','::1'):raise SourceError('Disponível apenas no PC.')
                source=uploads.receive(self.rfile,n,unquote(self.headers.get('X-File-Name','')),app.upload_dir)
                pid=app.call(lambda:app.open_desktop_source(source,query.get('monitor',[None])[0],query.get('area',[None])[0]) if desktop else app.open_source(source))
                return self.reply(200,json.dumps({'id':pid}),'application/json')
            except Exception as exc:
                if source:
                    try:Path(source['uri']).unlink(missing_ok=True)
                    except OSError:pass
                self.close_connection=True
                return self.reply(400,json.dumps({'error':str(exc) if isinstance(exc,SourceError) else 'Falha ao receber arquivo. Verifique o destino e tente novamente.'}),'application/json')
        if path=='/api/command':

            if not self.authorized(): return self.reply(403,'{}','application/json')
            try:
                n=int(self.headers.get('Content-Length',0))
                if not 0<n<=65536 or self.headers.get('Transfer-Encoding'): raise SourceError('Tamanho de comando inválido.')
                d=json.loads(self.rfile.read(n))
                if not isinstance(d,dict) or not isinstance(d.get('action'),str): raise SourceError('Comando invalido.')
                if d['action']=='desktop_open' and self.client_address[0] not in ('127.0.0.1','::1'):raise SourceError('Disponível apenas no PC.')
                if d['action'] in ('cast_destination','cast_cancel'):
                    out=app.call(lambda:app.route_cast(d,self.client_address[0]))
                else:out=app.submit_link(d,prepare=d['action']=='prepare') if d['action'] in ('desktop_open','open','prepare') else app.call(lambda:app.command(d))
                return self.reply(202 if 'job_id' in out else 200,json.dumps(out),'application/json')
            except Exception as e: return self.reply(400,json.dumps({'error':str(e) if isinstance(e,(ValueError,AssertionError)) and str(e) else 'Comando não pode ser executado. Confira o vídeo e o destino.'}),'application/json')
        # Preserve the tested discovery and SOAP paths, extending playback controls.
        try:
            slot,path=self.slot_path();
            if slot!=1: return self.reply(404,'Receptor desativado','text/plain')
            s=path.split('/')[1]; assert s in dlna.SERVICES and path.endswith('/control'); n=int(self.headers.get('Content-Length',0)); assert 0<n<=65536
            root=ET.fromstring(self.rfile.read(n)); action=next(e for e in root if e.tag.endswith('}Body'))[0]; name=action.tag.split('}')[-1]; args={e.tag.split('}')[-1]:e.text or '' for e in action}
            if name in ('SetAVTransportURI','Play','Stop','Pause'):
                logger.info('DLNA slot=%s action=%s',slot,name)
            def handle():
                session=app.slots[slot]; p=app.players.get(session['pid']); mp=p['mp'] if p else None; out={}
                if name=='SetAVTransportURI': app.set_dlna_uri(session,args['CurrentURI'],self.client_address[0],args.get('CurrentURIMetaData'))
                elif name=='Play': app.dlna_play(slot)
                elif name=='Stop':
                    if p: app.remove(p['id'])
                elif name=='Pause':
                    if p: app.command({'action':'pause','id':p['id']})
                elif name=='Seek':
                    if p:
                        a=args['Target'].split(':'); app.command({'action':'seek','id':p['id'],'value':sum(float(v)*60**i for i,v in enumerate(reversed(a)))})
                elif name=='SetVolume':
                    if p: app.command({'action':'volume','id':p['id'],'value':args['DesiredVolume']})
                elif name=='GetVolume': out={'CurrentVolume':str(p['volume'] if p else DEFAULT_VOLUME)}
                elif name=='GetProtocolInfo': out={'Source':'','Sink':dlna.SINK}
                elif name=='GetCurrentConnectionIDs': out={'ConnectionIDs':'0'}
                elif name=='GetTransportInfo': out={'CurrentTransportState':'PLAYING' if mp and mp.is_playing() else 'PAUSED_PLAYBACK' if mp and mp.get_state()==app.vlc.State.Paused else 'STOPPED','CurrentTransportStatus':'OK','CurrentSpeed':'1'}
                elif name=='GetPositionInfo':
                    def fmt(ms):
                        t=max(0,ms)//1000; return f'{t//3600:02}:{t//60%60:02}:{t%60:02}'
                    t=fmt(mp.get_time() if mp else 0); out={'Track':'1','TrackDuration':fmt(mp.get_length() if mp else 0),'TrackMetaData':'','TrackURI':p['uri'] if p else session['uri'],'RelTime':t,'AbsTime':t,'RelCount':'2147483647','AbsCount':'2147483647'}
                else: raise ValueError('Ação não suportada')
                return out
            out=app.call(handle); content=''.join(f'<{k}>{escape(str(v))}</{k}>' for k,v in out.items()); self.reply(200,f'<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body><u:{name}Response xmlns:u="urn:schemas-upnp-org:service:{s}:1">{content}</u:{name}Response></s:Body></s:Envelope>')
        except Exception as e:
            logger.exception('Falha SOAP'); self.reply(500,'<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body><s:Fault><faultcode>s:Client</faultcode><faultstring>UPnPError</faultstring></s:Fault></s:Body></s:Envelope>')

def activation_event():
    # An auto-reset event both owns the per-session instance and queues a reopen
    # while the first launch is still initializing the receiver.
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateEventW.argtypes=(wt.LPVOID,wt.BOOL,wt.BOOL,wt.LPCWSTR)
    kernel.CreateEventW.restype=wt.HANDLE
    kernel.SetEvent.argtypes=(wt.HANDLE,)
    kernel.CloseHandle.argtypes=(wt.HANDLE,)
    kernel.WaitForSingleObject.argtypes=(wt.HANDLE,wt.DWORD)
    kernel.WaitForSingleObject.restype=wt.DWORD
    ctypes.set_last_error(0)
    handle=kernel.CreateEventW(None,False,False,r'Local\TelaDrop.Controller.Activate')
    if not handle:raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error()==183:
        kernel.SetEvent(handle)
        kernel.CloseHandle(handle)
        return None
    return kernel,handle

def update_loop():
    import updater
    time.sleep(30)
    while not getattr(app,'closing',False):
        try:
            path=updater.download(VERSION)
            if path:
                app.notice='Atualizando o TelaDrop… ele reabre sozinho em instantes.'
                time.sleep(3);updater.install(path);return
        except Exception:logger.info('Atualização adiada',exc_info=True)
        time.sleep(6*3600)
def main():
    global app
    if sys.platform!='win32': raise RuntimeError('Esta versao requer Windows')
    instance=activation_event()
    if instance is None:return
    kernel,handle=instance
    save()
    try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception: pass
    if not BUNDLED_VLC:
        # Running from source: use the VLC installed on Windows.
        exe=dlna.vlc_path()
        if not exe: raise RuntimeError('Instale VLC 64 bits')
        os.environ['PYTHON_VLC_LIB_PATH']=str(Path(exe).with_name('libvlc.dll')); os.environ['VLC_PLUGIN_PATH']=str(Path(exe).with_name('plugins')); dll_dir=os.add_dll_directory(str(Path(exe).parent))
    dlna.ACTIONS['AVTransport'].update({'Pause':[('InstanceID','in','A_ARG_TYPE_InstanceID')],'Seek':[('InstanceID','in','A_ARG_TYPE_InstanceID'),('Unit','in','A_ARG_TYPE_SeekMode'),('Target','in','A_ARG_TYPE_SeekTarget')]})
    dlna.ACTIONS['RenderingControl']['SetVolume']=[('InstanceID','in','A_ARG_TYPE_InstanceID'),('Channel','in','A_ARG_TYPE_Channel'),('DesiredVolume','in','Volume')]
    server=http.server.ThreadingHTTPServer(('0.0.0.0',dlna.PORT),Handler)
    import shutil
    shutil.rmtree(BASE/'uploads',ignore_errors=True)
    app=App(); threading.Thread(target=server.serve_forever,daemon=True).start(); threading.Thread(target=discover_slots,daemon=True).start()
    from windows_setup import migrate_legacy_startup
    migrate_legacy_startup()
    def check_activation():
        if kernel.WaitForSingleObject(handle,0)==0:app.show_desktop()
        if not getattr(app,'closing',False):app.root.after(200,check_activation)
    app.root.after(200,check_activation)
    app.root.after(350,app.show_desktop)
    if getattr(sys,'frozen',False):threading.Thread(target=update_loop,daemon=True).start()
    try: app.root.mainloop()
    finally: server.shutdown(); server.server_close(); kernel.CloseHandle(handle)
if __name__=='__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    if '--resolve' in sys.argv:
        from sources import resolver_main
        resolver_main(); sys.exit(0)
    try: main()
    except Exception as e:
        import traceback
        (BASE/'error.log').write_text(traceback.format_exc()); ctypes.windll.user32.MessageBoxW(None,str(e)+'\nLog: '+str(BASE/'error.log'),'TelaDrop',0x10); raise
