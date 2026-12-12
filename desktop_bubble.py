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
TW, TH = bubble_render.TOKEN
# Keeps the drop out of screen captures, so it can capture what is behind it and bend it.
EXCLUDE_FROM_CAPTURE = 0x11
HOLD_SECONDS = .5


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
    """A drop that hangs from the top edge of the main monitor.

    rest: a lit seam; peek: the seam swells under the mouse; ready: a video was found on the PC
    (browser or copied link) and the drop hangs with a check; preparing: the video is being
    opened, dots roll inside. Pull the drop off the edge and it becomes a free token: drop it on
    a monitor region to play the video there. Pull it off and hold it still, and the menu opens
    beside it; it stays while the drop moves, and its monitor map takes the drop too.
    """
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
        self.job = None
        self.manual = None
        self.position = None
        self.size = (W, H)
        self.blocked = False
        self.ready_at = None
        self.done_at = None
        self.started = time.monotonic()
        self.hovering = False
        self.glow_at = None
        self.capture_ok = False
        self.backdrop = (0, None, None)
        self.last_move = (0, 0, 0)
        self.stretch = (1.0, 1.0)
        self.hold_job = None
        # menu (drawer) beside the held drop
        self.drawer_open = False
        self.drawer_at = None
        self.drawer_hits = []
        self.hover = None
        self.drawer_left = None
        self.selected = None
        self.lens = None
        self.model = {'players': [], 'monitors': []}
        self.window = self._layer(W, H)
        self.canvas = self.window.canvas
        self.menu = tk.Menu(self.window, tearoff=False)
        self.menu.add_command(label='Usar link copiado', command=self.use_clipboard)
        self.menu.add_command(label='Abrir TelaDrop', command=app.show_desktop)
        self.menu.add_command(label='Ocultar bolha', command=self.hide)
        self.canvas.bind('<ButtonPress-1>', self.press)
        self.canvas.bind('<B1-Motion>', self.move)
        self.canvas.bind('<ButtonRelease-1>', self.release)
        self.canvas.bind('<Double-Button-1>', self.open_panel)
        self.canvas.bind('<Button-3>', lambda e: self.menu.tk_popup(e.x_root, e.y_root))
        self.canvas.bind('<Enter>', lambda e: setattr(self, 'hovering', True))
        self.canvas.bind('<Leave>', lambda e: setattr(self, 'hovering', False))
        self.glow = self._layer(*bubble_render.GLOW)
        self.drawer = self._layer(drawer_render.WIDTH, 200)
        self.drawer.canvas.bind('<Motion>', self.drawer_motion)
        self.drawer.canvas.bind('<ButtonPress-1>', self.drawer_press)
        self.drawer.canvas.bind('<Leave>', lambda e: setattr(self, 'drawer_left', time.monotonic()))
        self.drawer.canvas.bind('<Enter>', lambda e: setattr(self, 'drawer_left', None))
        self.show()
        threading.Thread(target=self.read_browser, daemon=True).start()
        self.update()

    def _layer(self, w, h):
        """A borderless, topmost, non-activating window drawn with per-pixel alpha."""
        win = tk.Toplevel(self.app.root)
        win.withdraw()
        win.overrideredirect(True)
        win.attributes('-topmost', True)
        win.attributes('-toolwindow', True)
        # pixels come from UpdateLayeredWindow; the canvas only receives the mouse
        win.canvas = tk.Canvas(win, width=w, height=h, highlightthickness=0, bg='black')
        win.canvas.pack()
        win.hwnd = None
        win.at = None
        return win

    def _show_layer(self, win, image, x, y):
        import layered
        if win.hwnd is None:
            win.deiconify()
            win.update_idletasks()
            win.hwnd = layered.prepare(win)
        size = image.size
        if win.at != (int(x), int(y), size):
            self.app.geometry(win, (int(x), int(y), *size))
            win.canvas.configure(width=size[0], height=size[1])
            win.at = (int(x), int(y), size)
        layered.show(win.hwnd, bubble_render.premultiplied_bgra(image), size, x, y)

    def _hide_layer(self, win):
        if win.hwnd is not None:
            win.withdraw()
            win.hwnd = None
            win.at = None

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

    def primary(self):
        monitors = self.displays()
        if not monitors:
            return None
        return next((m for m in monitors if m.get('primary')), monitors[0])

    def dock(self):
        """Hang from the middle of the top edge of the main monitor."""
        m = self.primary()
        if not m:
            return
        x, y, w, _ = m['rect']
        self.position = (x + w // 2 - W // 2, y)
        self.size = (W, H)

    def show(self):
        self.hidden = False
        self.dock()
        self.window.deiconify()
        self.window.update_idletasks()
        import layered
        self.window.hwnd = layered.prepare(self.window)
        try:
            self.capture_ok = bool(ctypes.windll.user32.SetWindowDisplayAffinity(self.window.hwnd, EXCLUDE_FROM_CAPTURE))
        except (AttributeError, OSError):
            self.capture_ok = False
        self.window.lift()

    def hide(self):
        self.hidden = True
        self.window.withdraw()
        self.window.hwnd = None
        self.window.at = None
        self._hide_layer(self.glow)
        self.close_drawer()

    def open_panel(self, event):
        self.pressed = None
        self.app.show_desktop()
        return 'break'

    # ---- what the drop shows ----------------------------------------------------------
    def stage(self):
        if self.dragging:
            return 'token'
        if self.job:
            return 'preparing'
        if self.done_at and time.monotonic() - self.done_at < 1.2:
            return 'ready'
        if self.current():
            return 'ready'
        return 'peek' if self.hovering else 'rest'

    def capture(self, box, fresh):
        """The screen under the drop, for the lens. Refreshed often while moving, slowly at rest."""
        if not self.capture_ok:
            return None
        now = time.monotonic()
        at, last_box, img = self.backdrop
        if img is not None and last_box == box and now - at < (.03 if fresh else .12):
            return img
        try:
            from PIL import ImageGrab
            img = ImageGrab.grab(bbox=box, all_screens=True)
        except (OSError, ValueError):
            return None
        self.backdrop = (now, box, img)
        return img

    def frame(self):
        """Current frame and whether it is still animating."""
        accent = self.theme()
        now = time.monotonic()
        t = now - self.started
        stage = self.stage()
        if stage == 'token':
            uri = self.pressed[2] if self.pressed else None
            mark = 'menu' if not uri else 'cross' if self.blocked else 'check'
            x, y = self.position
            back = self.capture((x + TW // 2 - 30, y + TH // 2 - 30, x + TW // 2 + 30, y + TH // 2 + 30), True)
            return bubble_render.render_token(mark, 1, t, accent, back, self.stretch), True
        if stage in ('preparing', 'ready'):
            if stage == 'ready':
                self.ready_at = self.ready_at or now
                progress, mark = min(1.0, (now - self.ready_at) / .45), 'check'
            else:
                self.ready_at, progress, mark = None, 1.0, 'dots'
            r, cy = bubble_render.STAGES[stage]
            x, y = self.position
            back = self.capture((x + W // 2 - r, y + cy - r, x + W // 2 + r, y + cy + r), False)
            if back is None:
                return bubble_render.frame(stage, mark, progress, t, accent), True
            return bubble_render.render_hang(stage, mark, progress, t, accent, back), True
        self.ready_at = None
        return bubble_render.frame(stage, None, 1, t, accent), False

    def paint(self):
        if self.hidden or not self.position:
            return False
        image, moving = self.frame()
        if self.window.hwnd:
            import layered
            if self.window.at != (*self.position, image.size):
                self.app.geometry(self.window, (*self.position, *image.size))
                self.canvas.configure(width=image.size[0], height=image.size[1])
                self.window.at = (*self.position, image.size)
            layered.show(self.window.hwnd, bubble_render.premultiplied_bgra(image), image.size, *self.position)
        return moving

    # ---- pulling the drop ---------------------------------------------------------------
    def press(self, event):
        if not self.job:
            self.pressed = (event.x_root, event.y_root, self.current())
            self.last_move = (event.x_root, event.y_root, time.monotonic())

    def target(self, event):
        return destination(event.x_root, event.y_root, self.displays(), self.regions, self.grid_for)

    def move(self, event):
        if not self.pressed:
            return
        x, y, uri = self.pressed
        if not self.dragging and math.hypot(event.x_root - x, event.y_root - y) < 6:
            return
        if not self.dragging:
            self.dragging = True
            self.tear()
        self.position = (event.x_root - TW // 2, event.y_root - TH // 2)
        self.size = (TW, TH)
        # squash and stretch along the motion, like the phone's drop
        lx, ly, lt = self.last_move
        now = time.monotonic()
        vx, vy = (event.x_root - lx) / max(.008, now - lt), (event.y_root - ly) / max(.008, now - lt)
        k = min(.2, math.hypot(vx, vy) / 9000)
        self.stretch = (1 + k, 1 - k * .65) if abs(vx) >= abs(vy) else (1 - k * .65, 1 + k)
        if math.hypot(vx, vy) > 60:
            self.schedule_hold()
        self.last_move = (event.x_root, event.y_root, now)
        if self.drawer_open:
            self.hover = self.drawer_hit(event.x_root, event.y_root)
        over_drawer = self.drawer_open and self.over_drawer(event.x_root, event.y_root)
        target = None if over_drawer else self.target(event)
        if uri and target:
            self.blocked = bool(self.app.occupants(*target))
            if self.blocked:
                self.app.hide_preview()
            else:
                self.app.show_preview(*target)
        else:
            self.blocked = bool(uri) and not over_drawer
            self.app.hide_preview()
        self.window.lift()
        self.paint()

    def schedule_hold(self):
        """Pulled off and held still: the menu opens beside the drop."""
        if self.hold_job:
            self.app.root.after_cancel(self.hold_job)
        def open_if_still():
            self.hold_job = None
            if not self.dragging or self.drawer_open:
                return
            _, _, uri = self.pressed or (0, 0, None)
            x, y = self.position
            m = self.primary()
            if m and y - m['rect'][1] < 60:
                return          # still at the edge: not pulled off yet
            if uri and not self.blocked and self.preview_target():
                return          # aiming at a free region: let it drop
            self.open_drawer(x + TW + 8, y + TH // 2)
        self.hold_job = self.app.root.after(int(HOLD_SECONDS * 1000), open_if_still)

    def preview_target(self):
        x, y = self.position
        return destination(x + TW // 2, y + TH // 2, self.displays(), self.regions, self.grid_for)

    def release(self, event):
        drawer_open = getattr(self, 'drawer_open', False)
        if self.dragging and self.pressed:
            uri = self.pressed[2]
            self.app.hide_preview()
            chosen = None
            if drawer_open and self.over_drawer(event.x_root, event.y_root):
                hit = self.drawer_hit(event.x_root, event.y_root)
                if hit and hit[0] == 'move':
                    chosen = hit[1]
            else:
                chosen = self.target(event)
            if uri and chosen and not self.app.occupants(*chosen):
                try:
                    self.job = self.app.submit_link(dict(action='desktop_open', uri=uri, monitor=chosen[0], area=chosen[1]))['job_id']
                    self.manual = None
                except ValueError as exc:
                    messagebox.showinfo('TelaDrop', str(exc), parent=self.window)
        self.dragging = False
        self.pressed = None
        self.stretch = (1.0, 1.0)
        if drawer_open:
            # the menu stays where it opened; it closes a moment after the mouse leaves it
            self.drawer_left = time.monotonic()
        self.dock()

    def tear(self):
        """The drop leaves the edge: the stalk is gone at once and the edge lights up."""
        self.glow_at = time.monotonic()

    # ---- the menu beside the drop -------------------------------------------------------
    def open_drawer(self, x, y):
        self.model = self.app.drawer_model()
        self.drawer_open = True
        self.drawer_at = (x, y)
        self.drawer_left = None
        self.paint_drawer()

    def close_drawer(self):
        self.drawer_open = False
        self.hover = None
        self._hide_layer(self.drawer)

    def drawer_box(self):
        m = self.primary()
        h = drawer_render.height(self.model)
        x, y = self.drawer_at
        if m:
            mx, my, mw, mh = m['rect']
            if x + drawer_render.WIDTH > mx + mw - 8:
                x = x - drawer_render.WIDTH - TW - 16
            y = max(my + 8, min(my + mh - h - 8, y - h // 2))
        else:
            y -= h // 2
        return int(x), int(y), drawer_render.WIDTH, h

    def over_drawer(self, x, y):
        if not self.drawer_open:
            return False
        bx, by, bw, bh = self.drawer_box()
        return bx <= x < bx + bw and by <= y < by + bh

    def drawer_hit(self, x, y):
        bx, by, _, _ = self.drawer_box()
        return next((a for x0, y0, x1, y1, a in self.drawer_hits if x0 <= x - bx <= x1 and y0 <= y - by <= y1), None)

    def paint_drawer(self):
        if not self.drawer_open:
            return
        ids = [p['id'] for p in self.model['players'][:4]]
        if self.selected not in ids:
            self.selected = ids[0] if ids else None
        target = drawer_render.PAD + 22 + (ids.index(self.selected) * drawer_render.ROW if self.selected in ids else 0)
        self.lens = target if self.lens is None else self.lens + (target - self.lens) * .28
        accent = bubble_render._rgb(self.theme())
        image, self.drawer_hits = drawer_render.render(self.model, accent, 1, self.hover, self.selected, self.lens)
        x, y, _, _ = self.drawer_box()
        self._show_layer(self.drawer, image, x, y)

    def drawer_motion(self, event):
        self.drawer_left = None
        self.hover = next((a for x0, y0, x1, y1, a in self.drawer_hits if x0 <= event.x <= x1 and y0 <= event.y <= y1), None)

    def drawer_press(self, event):
        action = next((a for x0, y0, x1, y1, a in self.drawer_hits if x0 <= event.x <= x1 and y0 <= event.y <= y1), None)
        if action:
            self.drawer_action(action)

    def drawer_action(self, action):
        kind, value = action
        if kind == 'select':
            self.selected = value
            return
        pid = self.selected
        if pid not in self.app.players:
            return
        player = next((p for p in self.model['players'] if p['id'] == pid), {})
        command = {'toggle': dict(action='pause' if player.get('playing') else 'play'), 'back': dict(action='jump', value=-10),
                   'ahead': dict(action='jump', value=10), 'quieter': dict(action='volume_delta', value=-10),
                   'louder': dict(action='volume_delta', value=10), 'close': dict(action='close')}.get(value) if kind == 'do' else dict(action='move', monitor=value[0], area=value[1])
        try:
            self.app.command(dict(command, id=pid))
        except (ValueError, KeyError):
            self.window.bell()

    # ---- loop ----------------------------------------------------------------------------
    def update(self):
        if self.closed.is_set():
            return
        if self.job:
            job = self.app.jobs.get(self.job)
            if job['status'] in ('done', 'error', 'cancelled'):
                self.job = None
                if job['status'] == 'done':
                    self.done_at = time.monotonic()
                if job['status'] == 'error':
                    messagebox.showinfo('TelaDrop', job['message'], parent=self.window)
        now = time.monotonic()
        moving = False
        if not self.hidden:
            if not self.dragging:
                self.dock()
            moving = self.paint() or self.dragging
            # the edge light fades out over a second after the drop leaves
            if self.glow_at is not None:
                k = 1 - (now - self.glow_at) / 1.1
                m = self.primary()
                if k <= 0 or not m:
                    self.glow_at = None
                    self._hide_layer(self.glow)
                else:
                    gx = m['rect'][0] + m['rect'][2] // 2 - bubble_render.GLOW[0] // 2
                    self._show_layer(self.glow, bubble_render.render_glow(self.theme(), k), gx, m['rect'][1])
                    moving = True
        if self.drawer_open:
            self.model = self.app.drawer_model()
            self.paint_drawer()
            # left alone, the menu closes a moment after the mouse leaves it
            if not self.dragging and self.drawer_left and now - self.drawer_left > 1.2:
                self.close_drawer()
            moving = True
        # 60 fps while something moves, a slow tick otherwise
        self.app.root.after(16 if moving else 120, self.update)

    def close(self):
        self.closed.set()
        if self.reader and self.reader.poll() is None:
            self.reader.terminate()
