"""Windows edge handle for dropping a detected video straight onto a monitor."""
import ctypes
import ctypes.wintypes as wt
import json
import math
from pathlib import Path
import subprocess
import threading
import time
import tkinter as tk
from tkinter import messagebox
from sources import classify, SourceError
import bubble_render
import drawer_render

W, H = bubble_render.SIZE


def video_address(value):
    if not value or not isinstance(value, str):
        return None
    uri = value if '://' in value else 'https://' + value
    try:
        source = classify(uri)
    except ValueError:
        return None
    return uri if source['backend'] in ('web', 'vlc') else None


def destination(x, y, displays, regions, grid_for):
    for monitor in displays:
        left, top, width, height = monitor['rect']
        if not (left <= x < left + width and top <= y < top + height):
            continue
        grid = grid_for(monitor)
        if grid == 'full':
            return monitor['id'], 'full'
        for i, (cx, cy, w, h) in enumerate(regions(monitor['rect'], grid)):
            if cx <= x < cx + w and cy <= y < cy + h:
                return monitor['id'], str(i)
    return None


class DesktopBubble:
    def __init__(self, app, displays, regions, grid_for, theme):
        self.app = app
        self.displays = displays
        self.regions = regions
        self.grid_for = grid_for
        self.theme = theme
        self.latest = (0, None)
        self.last_detected = (0, None)
        self.pressed = None
        self.dragging = False
        self.hidden = False
        self.closed = threading.Event()
        self.reader = None
        self.phase = 0
        self.job = None
        self.manual = None
        self.position = None
        self.window = tk.Toplevel(app.root)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.attributes('-topmost', True)
        self.window.attributes('-toolwindow', True)
        self.hwnd = None
        self.blocked = False
        self.ready_at = None
        self.started = time.monotonic()
        # Drawer: glass panel that slides out of the bubble to manage playing videos.
        self.drawer = 0.0
        self.drawer_target = 0
        self.drawer_hits = []
        self.hover = None
        self.hover_since = None
        self.left_at = None
        self.selected = None
        self.lens = None
        self.size = (W, H)
        self.model = {'players': [], 'monitors': []}
        # Pixels come from UpdateLayeredWindow; the canvas only receives the mouse.
        self.canvas = tk.Canvas(self.window, width=W, height=H, highlightthickness=0, bg='black')
        self.canvas.pack()
        self.menu = tk.Menu(self.window, tearoff=False)
        self.menu.add_command(label='Usar link copiado', command=self.use_clipboard)
        self.menu.add_command(label='Abrir TelaDrop', command=app.show_desktop)
        self.menu.add_command(label='Ocultar bolha', command=self.hide)
        self.canvas.bind('<ButtonPress-1>', self.press)
        self.canvas.bind('<B1-Motion>', self.move)
        self.canvas.bind('<ButtonRelease-1>', self.release)
        self.canvas.bind('<Double-Button-1>', self.open_panel)
        self.canvas.bind('<Button-3>', lambda e: self.menu.tk_popup(e.x_root,e.y_root))
        self.canvas.bind('<Motion>', self.motion)
        self.canvas.bind('<Leave>', lambda e: setattr(self,'left_at',time.monotonic()))
        self.show()
        threading.Thread(target=self.read_browser, daemon=True).start()
        self.update()

    def read_browser(self):
        script = Path(__file__).with_name('browser_address.ps1').read_text(encoding='utf-8')
        import base64
        encoded = base64.b64encode(script.encode('utf-16le')).decode('ascii')
        while not self.closed.is_set():
            try:
                with subprocess.Popen(['powershell.exe','-NoProfile','-NonInteractive','-EncodedCommand',encoded],
                                      stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                      encoding='utf-8-sig', creationflags=subprocess.CREATE_NO_WINDOW) as process:
                    self.reader = process
                    if self.closed.is_set():
                        process.terminate()
                    for line in process.stdout:
                        self.latest = time.monotonic(), video_address(json.loads(line))
                        if self.latest[1]: self.last_detected = self.latest
                        if self.closed.is_set():
                            process.terminate()
                            break
            except (ValueError,OSError):
                pass
            self.latest = (0,None)
            if self.closed.wait(4):
                break

    def current(self):
        timestamp, uri = self.latest
        return self.manual or (uri if time.monotonic()-timestamp < 3 else None)

    def detected(self):
        timestamp, uri = self.last_detected
        uri = self.manual or (uri if time.monotonic()-timestamp < 90 else None)
        if not uri: return None
        try: source = classify(uri)
        except ValueError: return None
        return dict(uri=uri, platform=source.get('platform','link'))

    def use_clipboard(self):
        try:
            uri = self.app.root.clipboard_get().strip()
            self.manual = classify(uri)['uri']
        except (ValueError, tk.TclError):
            messagebox.showinfo('TelaDrop','Copie o link de um vídeo e tente novamente.',parent=self.window)

    def place(self, x, y, size=(W, H)):
        xy = int(x), int(y)
        if self.position != xy or self.size != size:
            self.app.geometry(self.window, (*xy,*size))
            if self.size != size:self.canvas.configure(width=size[0],height=size[1])
            self.position, self.size = xy, size

    def dock(self):
        monitors = self.displays()
        if monitors:
            m = next((m for m in monitors if m.get('primary')), monitors[0])
            x,y,w,h = m['rect']
            cy = y+h*.42+28
            if self.drawer > .01:
                dh = drawer_render.height(self.model)
                self.place(x,max(y+8,min(y+h-dh-8,cy-dh/2)),(drawer_render.WIDTH,dh))
            else:
                self.place(x,cy-H/2)

    def show(self):
        self.hidden = False
        self.window.deiconify()
        # Keep the browser active when the user picks up its current video.
        self.window.update_idletasks()
        import layered
        self.hwnd = layered.prepare(self.window)
        self.position = None
        self.dock()
        self.window.lift()

    def hide(self):
        self.hidden = True
        self.window.withdraw()

    def open_panel(self, event):
        self.pressed = None
        self.app.show_desktop()
        return 'break'

    def motion(self, event):
        self.left_at = None
        if self.drawer > .5:
            self.hover = next((a for x0,y0,x1,y1,a in self.drawer_hits if x0<=event.x<=x1 and y0<=event.y<=y1),None)
        elif not self.pressed and self.app.players and not self.current():
            self.hover_since = self.hover_since or time.monotonic()

    def drawer_action(self, action):
        kind, value = action
        if kind == 'select':
            self.selected = value; return
        pid = self.selected
        if pid not in self.app.players:return
        player = next((p for p in self.model['players'] if p['id']==pid),{})
        command = {'toggle':dict(action='pause' if player.get('playing') else 'play'),'back':dict(action='jump',value=-10),
                   'ahead':dict(action='jump',value=10),'quieter':dict(action='volume_delta',value=-10),
                   'louder':dict(action='volume_delta',value=10),'close':dict(action='close')}.get(value) if kind=='do' else dict(action='move',monitor=value[0],area=value[1])
        try:self.app.command(dict(command,id=pid))
        except (ValueError,KeyError):self.window.bell()

    def press(self, event):
        if self.drawer > .5:
            action = next((a for x0,y0,x1,y1,a in self.drawer_hits if x0<=event.x<=x1 and y0<=event.y<=y1),None)
            if action:self.drawer_action(action)
            return
        if not self.job:
            self.pressed = (event.x_root,event.y_root,self.current())

    def target(self, event):
        return destination(event.x_root,event.y_root,self.displays(),self.regions,self.grid_for)

    def move(self, event):
        if not self.pressed or not self.pressed[2]:
            return
        x,y,_ = self.pressed
        if not self.dragging and math.hypot(event.x_root-x,event.y_root-y)<6:
            return
        self.dragging = True
        self.place(event.x_root-W/2,event.y_root-H/2)
        target = self.target(event)
        self.blocked = not target or bool(self.app.occupants(*target))
        if self.blocked:
            self.app.hide_preview()
        else:
            self.app.show_preview(*target)
        self.window.lift()
        self.paint()

    def release(self, event):
        if self.dragging and self.pressed:
            target = self.target(event)
            uri = self.pressed[2]
            self.app.hide_preview()
            if target and not self.app.occupants(*target):
                try:
                    self.job = self.app.submit_link(dict(action='desktop_open',uri=uri,monitor=target[0],area=target[1]))['job_id']
                    self.manual = None
                except ValueError as exc:
                    messagebox.showinfo('TelaDrop',str(exc),parent=self.window)
        self.dragging = False
        self.pressed = None
        self.dock()

    def drawer_frame(self):
        """The open drawer, with the selection lens gliding to the chosen row."""
        ids = [p['id'] for p in self.model['players'][:4]]
        if self.selected not in ids:self.selected = ids[0] if ids else None
        target = drawer_render.PAD+22+(ids.index(self.selected)*drawer_render.ROW if self.selected in ids else 0)
        self.lens = target if self.lens is None else self.lens+(target-self.lens)*.28
        accent = bubble_render._rgb(self.theme())
        image, hits = drawer_render.render(self.model,accent,self.drawer,self.hover,self.selected,self.lens)
        self.drawer_hits = hits
        return image, abs(target-self.lens) > .5 or abs(self.drawer_target-self.drawer) > .01

    def frame(self):
        """Current liquid glass frame; returns (image, still animating)."""
        uri = self.pressed[2] if self.pressed else self.current()
        target = 1 if uri or self.job else 0
        self.phase += (target-self.phase)*.18
        now = time.monotonic()
        if self.dragging:
            return bubble_render.frame(self.theme(),mark='cross' if self.blocked else 'check',dragging=True), True
        mark, progress = None, 1.0
        if self.phase > .55:
            if self.job or self.phase < .9:
                mark = 'dots'; self.ready_at = None
            else:
                self.ready_at = self.ready_at or now
                mark, progress = 'check', min(1.0, (now-self.ready_at)/.45)
        moving = abs(target-self.phase) > .01 or mark == 'dots' or progress < 1
        return bubble_render.frame(self.theme(),self.phase,mark,progress,now-self.started), moving

    def paint(self):
        if self.drawer > .01 and not self.dragging:
            image, moving = self.drawer_frame()
        else:
            image, moving = self.frame()
        if self.hwnd and self.position:
            import layered
            layered.show(self.hwnd, bubble_render.premultiplied_bgra(image), image.size, *self.position)
        return moving

    def update(self):
        if self.closed.is_set():
            return
        if self.job:
            job = self.app.jobs.get(self.job)
            if job['status'] in ('done','error','cancelled'):
                self.job = None
                if job['status']=='error':
                    messagebox.showinfo('TelaDrop',job['message'],parent=self.window)
        now = time.monotonic()
        # Open after a short hover over the bubble; close shortly after the mouse leaves.
        if self.hover_since and now-self.hover_since > .25 and not self.pressed:
            self.drawer_target, self.hover_since = 1, None
        if self.left_at and now-self.left_at > .6:
            self.drawer_target, self.left_at, self.hover_since, self.hover = 0, None, None, None
        if self.drawer_target and not self.app.players:self.drawer_target = 0
        if self.drawer_target or self.drawer > .01:
            self.model = self.app.drawer_model()
        # Spring-like ease: quick start, soft landing.
        self.drawer += (self.drawer_target-self.drawer)*.22
        if abs(self.drawer_target-self.drawer) < .01:self.drawer = float(self.drawer_target)
        moving = self.drawer not in (0.0, 1.0)
        if not self.hidden:
            if not self.dragging:
                self.dock()
            moving = self.paint() or moving
        # 60 fps while something animates, a slow tick otherwise.
        self.app.root.after(16 if moving or self.dragging or self.drawer else 120,self.update)

    def close(self):
        self.closed.set()
        if self.reader and self.reader.poll() is None:
            self.reader.terminate()
