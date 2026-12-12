"""Windows CI: show the real layered drop windows over a busy background and screenshot them."""
import ctypes, sys, time, tkinter as tk
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PIL import Image, ImageDraw, ImageGrab, ImageTk
import bubble_render as br, drawer_render, layered

root = tk.Tk(); root.overrideredirect(True)
sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
bg = Image.new('RGB', (sw, sh)); d = ImageDraw.Draw(bg)
for x in range(-sh, sw, 10): d.line((x, 0, x + sh, sh), fill=(40 + max(0, x) * 180 // sw, 90, 200 - max(0, x) * 150 // sw), width=5)
d.rectangle((sw // 2, 0, sw, sh // 2), fill=(236, 238, 242))
photo = ImageTk.PhotoImage(bg); root.geometry(f'{sw}x{sh}+0+0'); tk.Label(root, image=photo, bd=0).pack()
windows = []


def place(img, x, y, exclude=False):
    w = tk.Toplevel(root); w.overrideredirect(True); w.attributes('-topmost', True)
    w.geometry(f'{img.width}x{img.height}+{x}+{y}'); w.update_idletasks()
    hwnd = layered.prepare(w)
    if exclude:
        print('exclude from capture:', bool(ctypes.windll.user32.SetWindowDisplayAffinity(hwnd, 0x11)))
    assert layered.show(hwnd, br.premultiplied_bgra(img), img.size, x, y), 'UpdateLayeredWindow failed'
    windows.append(w)


# hanging stages along the top edge, each bending the background under its drop
for i, (stage, mark) in enumerate((('rest', None), ('peek', None), ('preparing', 'dots'), ('ready', 'check'))):
    x = 60 + i * 170
    r, cy = br.STAGES[stage]
    back = bg.crop((x + br.SIZE[0] // 2 - r, cy - r, x + br.SIZE[0] // 2 + r, cy + r)) if r > 8 else None
    place(br.render_hang(stage, mark, 1, .3, backdrop=back), x, 0, exclude=i == 3)
# torn-off tokens and the edge light
for j, (mark, stretch) in enumerate((('check', (1, 1)), ('cross', (1.15, .9)), ('menu', (1, 1)))):
    x, y = sw // 2 + 60 + j * 130, sh * 2 // 3
    place(br.render_token(mark, backdrop=bg.crop((x + 20, y + 20, x + 80, y + 80)), stretch=stretch), x, y)
place(br.render_glow(strength=1), 60, 0)
model = {'players': [{'id': 'a', 'title': 'Twitch · ao vivo', 'where': 'Tela 1 · tela inteira', 'playing': True},
                     {'id': 'b', 'title': 'YouTube · música', 'where': 'Tela 2 · região 2', 'playing': False}],
         'monitors': [{'id': 'm1', 'rect': [0, 0, 1920, 1080], 'cells': [{'area': 'full', 'box': (0, 0, 1, 1), 'pid': 'a'}]},
                      {'id': 'm2', 'rect': [1920, 0, 1920, 1080], 'cells': [{'area': str(i), 'box': ((i % 2) / 2, (i // 2) / 2, .5, .5), 'pid': 'b' if i == 1 else None} for i in range(4)]}]}
panel, _ = drawer_render.render(model, br._rgb('#36CFE0'), 1, ('do', 'toggle'), 'a', 38)
place(panel, sw // 2 + 60, sh // 2 - panel.height // 2)
for _ in range(30): root.update(); time.sleep(.03)
out = Path(sys.argv[1] if len(sys.argv) > 1 else 'bubble-smoke.png')
ImageGrab.grab().save(out); print('saved', out)
