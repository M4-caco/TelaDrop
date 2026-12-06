"""One isolated WebView2 process per web player; Tk never waits for JavaScript."""
import json, multiprocessing, threading, time, os, sys

class WebState:
    # Compared by App.tick just like a VLC state.
    def __init__(self,name): self.name=name

class WebPlayer:
    def __init__(self,url,rect,context=None,remember_twitch=False):
        ctx=context or multiprocessing.get_context('spawn')
        self.pipe,child=ctx.Pipe(); self.closed=False;self.events=[]
        self.status={'volume':0,'muted':True,'time':0,'duration':0,'playing':False,'ready':False,'ended':False,'error':None}
        self.process=ctx.Process(target=web_worker,args=(child,url,rect,remember_twitch),daemon=True); self.process.start(); child.close()
        self.started=time.monotonic(); self.desired_audio={'volume':0,'mute':True}; self.audio_serial=0; self.sent_audio=None
    def update(self):
        if self.closed:return
        try:
            while self.pipe.poll():
                message=self.pipe.recv()
                if 'ui_command' in message:self.events.append(message['ui_command'])
                else:self.status.update(message)
        except (EOFError,OSError): pass
        if not self.process.is_alive() and not self.status.get('ended'):
            self.status.update(error='Player web encerrado. Feche este video e envie novamente.',playing=False,ready=False)
        elif not self.status.get('ready') and time.monotonic()-self.started>45 and not self.status.get('error'):
            self.status['error']='O player web nao respondeu. Verifique internet e WebView2 no PC.'
    def send(self,action,value=None):
        if self.closed:return
        try:self.pipe.send((action,value))
        except (OSError,EOFError,BrokenPipeError): self.status['error']='Conexao com o player web encerrada.'
    def play(self): self.send('play')
    def set_pause(self,value): self.send('pause')
    def set_time(self,ms): self.send('seek',max(0,ms/1000))
    def get_time(self): self.update(); return int(self.status.get('time',0)*1000)
    def get_length(self): self.update(); return int(self.status.get('duration',0)*1000)
    def is_playing(self): self.update(); return int(self.status.get('playing',False))
    def is_seekable(self): return self.status.get('ready',False) and self.status.get('duration',0)>0 and not (self.status.get('is_live') and self.status.get('platform')=='twitch')
    def get_state(self): self.update(); return 'web-ended' if self.status.get('ended') else 'web-playing'
    def audio_get_volume(self): self.update(); return int(self.status.get('volume',0))
    def audio_get_mute(self): return int(self.status.get('muted',True))
    def set_audio(self,key,value):
        self.desired_audio[key]=value
        if self.sent_audio!=self.desired_audio:
            self.audio_serial+=1; self.sent_audio=dict(self.desired_audio)
            self.send('audio',dict(self.desired_audio,serial=self.audio_serial))
    def audio_set_volume(self,value): self.set_audio('volume',value); return 0
    def audio_set_mute(self,value): self.set_audio('mute',bool(value))
    def silence_confirmed(self):
        self.update()
        if not self.process.is_alive():return True
        return self.status.get('audioSerial')==self.audio_serial and (self.status.get('volume')==0 or self.status.get('muted') is True)

    def move_rect(self,rect): self.send('geometry',list(rect))
    def stop(self): self.send('close')
    def release(self):
        if self.closed:return
        self.send('close'); self.closed=True
        # Never block Tk waiting on a browser process.
        def reap():
            self.process.join(3)
            if self.process.is_alive(): self.process.terminate(); self.process.join(2)
            self.pipe.close()
        threading.Thread(target=reap,daemon=True).start()

class WebWindow:
    def __init__(self,mp): self.mp=mp
    def move_rect(self,rect): self.mp.move_rect(rect)
    def destroy(self): pass # App removes and releases the associated player.

class EmptyMedia:
    def release(self): pass

def position_native(window,rect):
    x,y,w,h=rect
    if sys.platform=='win32':
        import ctypes
        from ctypes import wintypes as wt
        u=ctypes.windll.user32; u.SetWindowPos.argtypes=[wt.HWND,wt.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wt.UINT]
        # Physical coordinates match the per-monitor aware Tk/VLC windows.
        hwnd=int(window.native.Handle.ToInt64())
        u.SetWindowPos(hwnd,None,x,y,w,h,0x0014)
    else: window.move(x,y); window.resize(w,h)

def twitch_popup_request(sender,args):
    """Allow the native login child to keep its opener in this Twitch player."""
    from urllib.parse import urlsplit
    def twitch_host(uri):
        try:
            parsed=urlsplit(uri)
            host=parsed.hostname or ''
            return parsed.scheme=='https' and (host=='twitch.tv' or host.endswith('.twitch.tv'))
        except ValueError:
            return False

    uri=str(args.Uri or '')
    args.Handled=True
    if not args.IsUserInitiated:return
    if twitch_host(uri):
        args.Handled=False
    elif uri in ('','about:blank'):
        frame=getattr(args,'OriginalSourceFrameInfo',None)
        args.Handled=not twitch_host(str(getattr(frame,'Source','') or ''))

def bind_twitch_popup(window):
    from System import Action
    form=window.native
    def bind():
        renderer=form.browser
        core=renderer.webview.CoreWebView2
        core.NewWindowRequested-=renderer.on_new_window_request
        core.NewWindowRequested+=twitch_popup_request
    if form.InvokeRequired:form.Invoke(Action(bind))
    else:bind()

def web_worker(pipe,url,rect,remember_twitch=False):
    rect=list(rect)
    try:
        if sys.platform=='win32':
            import ctypes
            try:ctypes.windll.shcore.SetProcessDpiAwareness(2)
            except Exception:pass
        os.environ['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS']=(os.environ.get('WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS','')+' --autoplay-policy=no-user-gesture-required').strip()
        import webview
        x,y,w,h=rect
        import queue
        local_commands=queue.SimpleQueue()
        class PlayerActions:
            def command(self,action,value=None):
                if action not in ('play','pause','seek','jump','volume','rate','quality','close','toggle_presentation'):
                    raise ValueError('Controle inválido.')
                if action=='volume':local_commands.put({'action':'select'})
                local_commands.put({'action':action,'value':value})
                return {'queued':True}
        window=webview.create_window('MultiClean · vídeo',url,js_api=PlayerActions(),width=w,height=h,x=x,y=y,frameless=True,easy_drag=False,background_color='#000000',min_size=(1,1))
        loaded=threading.Event(); stopped=threading.Event()
        def page_loaded():
            if remember_twitch and sys.platform=='win32' and not loaded.is_set():
                try:bind_twitch_popup(window)
                except Exception:
                    import logging
                    logging.getLogger(__name__).exception('Falha ao registrar janela de login da Twitch')
            loaded.set()
        window.events.loaded+=page_loaded
        window.events.closed+=lambda:stopped.set()
        def loop():
            pending={}
            last_pointer=None
            try:
                while not stopped.is_set():
                    while pipe.poll():
                        action,value=pipe.recv()
                        if action=='close': window.destroy(); return
                        if action=='raise':window.show();window.restore();continue
                        if action=='geometry': rect[:]=value; position_native(window,rect)
                        elif action in ('audio','play','pause','seek','quality','rate','theme','ui_state'):
                            pending['transport' if action in ('play','pause') else action]=(action,value)
                    while not local_commands.empty():pipe.send({'ui_command':local_commands.get()})
                    if loaded.is_set():
                        for action,value in pending.values():window.evaluate_js('window.flowlinkCommand('+json.dumps(action)+','+json.dumps(value)+')')
                        pending.clear()
                        if sys.platform=='win32':
                            import ctypes
                            from ctypes import wintypes as wt
                            point=wt.POINT();ctypes.windll.user32.GetCursorPos(ctypes.byref(point))
                            position=(point.x,point.y)
                            if position!=last_pointer and rect[0]<=point.x<rect[0]+rect[2] and rect[1]<=point.y<rect[1]+rect[3]:
                                window.evaluate_js('window.flowlinkHover?.('+str(point.x-rect[0])+','+str(point.y-rect[1])+')')
                            last_pointer=position
                        status=window.evaluate_js('window.flowlinkState || {}')
                        if isinstance(status,dict):
                            window._mc_playing=status.get('playing',False);pipe.send(status)
                    time.sleep(.2)
            except (EOFError,BrokenPipeError,OSError): window.destroy()
            except Exception:
                try:pipe.send({'error':'Falha no player web. Verifique o Microsoft Edge WebView2 Runtime.'})
                except OSError:pass
                window.destroy()
        window.events.shown+=lambda:position_native(window,rect)
        profile={}
        if remember_twitch:
            location=os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'),'MultiClean','TwitchPlayer')
            os.makedirs(location,exist_ok=True)
            profile['storage_path']=location
        webview.start(loop,gui='edgechromium' if sys.platform=='win32' else None,private_mode=not remember_twitch,**profile)
        try:pipe.send({'ended':True,'error':None,'playing':False})
        except OSError:pass
    except Exception:
        try:pipe.send({'error':'Nao foi possivel iniciar o player web. Execute Instalar.bat e instale o Microsoft Edge WebView2 Runtime.','playing':False})
        except OSError:pass
    finally:pipe.close()

def desktop_worker(url,focus=None,watch=None):
    """The desktop controller uses the same glass UI as the companion APK."""
    try:
        import webview
        webview.settings['ALLOW_DOWNLOADS']=True
        window=webview.create_window('MultiClean',url,width=1440,height=900,min_size=(740,540),background_color='#100e19')
        def handle_focus():
            if focus is None:return
            from System import Action
            from System.Windows.Forms import FormWindowState
            form=window.native
            def activate():
                if form.WindowState==FormWindowState.Minimized:form.WindowState=FormWindowState.Normal
                form.Show();form.BringToFront();form.Activate()
            while not form.IsDisposed:
                if watch is not None and watch.is_set():
                    watch.clear()
                    form.BeginInvoke(Action(lambda: setattr(form,'WindowState',FormWindowState.Minimized)))
                if focus.wait(.1):
                    focus.clear()
                    if form.IsHandleCreated:form.BeginInvoke(Action(activate))
        webview.start(handle_focus,gui='edgechromium' if sys.platform=='win32' else None,private_mode=False)
    except Exception:
        # A normal browser remains a working control surface if WebView2 is missing.
        import webbrowser
        webbrowser.open(url)
