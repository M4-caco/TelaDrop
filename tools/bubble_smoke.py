"""Windows CI: show the real layered bubble over a busy background and screenshot it."""
import sys, time, tkinter as tk
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PIL import Image, ImageDraw, ImageGrab, ImageTk
import bubble_render, layered

root = tk.Tk(); root.overrideredirect(True)
sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
bg = Image.new('RGB', (sw, sh)); d = ImageDraw.Draw(bg)
for x in range(0, sw, 8):d.line((x, 0, x, sh), fill=(40 + x * 180 // sw, 90, 200 - x * 150 // sw))
d.rectangle((sw // 2, 0, sw, sh // 2), fill=(236, 238, 242))
photo = ImageTk.PhotoImage(bg); root.geometry(f'{sw}x{sh}+0+0'); tk.Label(root, image=photo, bd=0).pack()
states = [dict(phase=0), dict(phase=.7, mark='dots', t=.3), dict(phase=1, mark='check'), dict(dragging=True, mark='check'), dict(dragging=True, mark='cross')]
windows = []
for i, kw in enumerate(states):
    w = tk.Toplevel(root); w.overrideredirect(True); w.attributes('-topmost', True)
    w.geometry(f'140x120+{i * 170}+{sh // 4 if i % 2 else sh * 3 // 5}'); w.update_idletasks()
    hwnd = layered.prepare(w); img = bubble_render.frame(**kw)
    ok = layered.show(hwnd, bubble_render.premultiplied_bgra(img), img.size, i * 170 + (sw // 2 if i > 2 else 0), sh // 4 if i % 2 else sh // 3)
    assert ok, 'UpdateLayeredWindow failed'
    windows.append(w)
for _ in range(30):root.update(); time.sleep(.03)
out = Path(sys.argv[1] if len(sys.argv) > 1 else 'bubble-smoke.png')
ImageGrab.grab().save(out); print('saved', out)
