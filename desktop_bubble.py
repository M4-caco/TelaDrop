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
        key = '#010203'
        self.window.attributes('-transparentcolor', key)
        self.window.attributes('-toolwindow', True)
        self.canvas = tk.Canvas(self.window, width=54, height=56, highlightthickness=0, bg=key)
        self.canvas.pack()
        self.menu = tk.Menu(self.window, tearoff=False)
        self.menu.add_command(label='Usar link copiado', command=self.use_clipboard)
        self.menu.add_command(label='Abrir MultiClean', command=app.show_desktop)
        self.menu.add_command(label='Ocultar bolha', command=self.hide)
        self.canvas.bind('<ButtonPress-1>', self.press)
        self.canvas.bind('<B1-Motion>', self.move)
        self.canvas.bind('<ButtonRelease-1>', self.release)
        self.canvas.bind('<Double-Button-1>', self.open_panel)
        self.canvas.bind('<Button-3>', lambda e: self.menu.tk_popup(e.x_root,e.y_root))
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
            messagebox.showinfo('MultiClean','Copie o link de um vídeo e tente novamente.',parent=self.window)

    def place(self, x, y):
        xy = int(x), int(y)
        if self.position != xy:
            self.app.geometry(self.window, (*xy,54,56))
            self.position = xy

    def dock(self):
        monitors = self.displays()
        if monitors:
            m = next((m for m in monitors if m.get('primary')), monitors[0])
            x,y,w,h = m['rect']
            self.place(x,y+h*.42)

    def show(self):
        self.hidden = False
        self.window.deiconify()
        # Keep the browser active when the user picks up its current video.
        self.window.update_idletasks()
        user = ctypes.windll.user32
        user.GetAncestor.argtypes = [wt.HWND, wt.UINT]
        user.GetAncestor.restype = wt.HWND
        hwnd = user.GetAncestor(self.window.winfo_id(), 2)
        user.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
        user.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, wt.LONG]
        user.SetWindowLongW(hwnd, -20, user.GetWindowLongW(hwnd, -20) | 0x08000000)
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

    def press(self, event):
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
        self.place(event.x_root-27,event.y_root-28)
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
                    messagebox.showinfo('MultiClean',str(exc),parent=self.window)
        self.dragging = False
        self.pressed = None
        self.dock()

    def paint(self):
        uri = self.pressed[2] if self.pressed else self.current()
        self.phase += ((1 if uri or self.job else 0)-self.phase)*.25
        c = self.canvas
        c.delete('all')
        if self.dragging:
            c.create_oval(7,8,47,48,fill=self.theme(),outline='white')
            c.create_text(27,28,text='×' if self.blocked else '✓',font=('Segoe UI',16,'bold'))
        elif self.phase < .035:
            c.create_line(3,12,3,44,width=5,fill='#cccccc',capstyle='round')
        else:
            r = 3+15*self.phase
            x = 4+22*self.phase
            c.create_polygon(1,5,x*.4,22,x,28,x*.4,34,1,51,smooth=True,fill=self.theme())
            c.create_oval(x-r,28-r,x+r,28+r,fill=self.theme(),outline='#eeeeee')
            if self.phase>.65:
                mark='…' if self.job or self.phase<.94 else '✓'
                c.create_text(x,28,text=mark,font=('Segoe UI',15,'bold'),fill='#171717')

    def update(self):
        if self.closed.is_set():
            return
        if self.job:
            job = self.app.jobs.get(self.job)
            if job['status'] in ('done','error','cancelled'):
                self.job = None
                if job['status']=='error':
                    messagebox.showinfo('MultiClean',job['message'],parent=self.window)
        if not self.hidden:
            if not self.dragging:
                self.dock()
            self.paint()
        self.app.root.after(60,self.update)

    def close(self):
        self.closed.set()
        if self.reader and self.reader.poll() is None:
            self.reader.terminate()
