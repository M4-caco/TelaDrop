"""Liquid glass frames for the Windows drop. Pure Pillow, so it renders and tests anywhere.

The drop hangs from the top edge of the monitor like a drop of water about to fall:
  rest       a short lit seam on the edge
  peek       the seam swells a little under the mouse
  preparing  a drop on a thin stalk, three dots rolling inside, breathing
  ready      a bigger drop with a check that draws itself
  token      pulled off the edge: a free drop that follows the pointer (check or cross)
The inside of the drop is the screen behind it, bent by a lens (when a capture is given);
that is what makes it glass rather than a painted disc.
"""
import math
from PIL import Image, ImageChops, ImageDraw, ImageFilter

SIZE = (120, 150)      # hanging window, top edge at y=0
TOKEN = (100, 100)     # free drop window
GLOW = (440, 12)       # edge light after the drop is torn off
SS = 2                 # supersampling for smooth edges
SEAM = (26, 6)
STAGES = {             # drop radius and centre (1x pixels) while hanging
    'rest': (0, 0), 'peek': (9, 16), 'preparing': (22, 78), 'ready': (29, 86)}


def _rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def _mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def lens(src, strength=.42, power=2.3, n=16):
    """Bend a square capture like a drop of water: magnified middle, light wrapping at the rim."""
    w, h = src.size
    cx, cy, r = w / 2, h / 2, min(w, h) / 2

    def back(x, y):
        vx, vy = (x - cx) / r, (y - cy) / r
        t = min(1.0, math.hypot(vx, vy))
        m = (1 - strength) + strength * t ** power
        return cx + vx * r * m, cy + vy * r * m
    xs = [round(w * i / n) for i in range(n + 1)]
    ys = [round(h * j / n) for j in range(n + 1)]
    mesh = []
    for i in range(n):
        for j in range(n):
            x0, x1, y0, y1 = xs[i], xs[i + 1], ys[j], ys[j + 1]
            mesh.append(((x0, y0, x1, y1), (*back(x0, y0), *back(x0, y1), *back(x1, y1), *back(x1, y0))))
    return src.transform((w, h), Image.MESH, mesh, Image.BILINEAR)


def _goo(shapes, size, merge=4):
    """Union of shapes with rounded joins (blur and threshold), so stalk, edge and drop melt together."""
    m = Image.new('L', size)
    d = ImageDraw.Draw(m)
    for kind, box in shapes:
        if kind == 'o':
            d.ellipse(box, fill=255)
        else:
            d.rounded_rectangle(box, radius=min(box[2] - box[0], box[3] - box[1]) / 2, fill=255)
    if merge:
        m = m.filter(ImageFilter.GaussianBlur(merge * SS))
        m = m.point(lambda v: 0 if v < 100 else 255 if v > 140 else (v - 100) * 255 // 40)
    return m


def _glass(out, mask, orb, accent, backdrop):
    """Fill a mask with glass: the bent capture (or a faint veil), a lit rim and a water highlight."""
    w, h = out.size
    if backdrop is not None and orb:
        ox, oy, r = orb
        box = (round(ox - r), round(oy - r), round(ox + r), round(oy + r))
        inside = lens(backdrop.convert('RGB').resize((box[2] - box[0], box[3] - box[1]), Image.BILINEAR))
        layer = Image.new('RGBA', (w, h))
        layer.paste(inside.convert('RGBA'), box[:2])
        # the bent capture only fills the drop itself; the stalk and seam stay a light veil
        disc = Image.new('L', (w, h))
        ImageDraw.Draw(disc).ellipse(box, fill=255)
        layer.putalpha(ImageChops.multiply(mask, disc))
        out.alpha_composite(layer)
        veil, rest = 22, ImageChops.subtract(mask, disc)
    else:
        veil, rest = 46, None
    # a faint veil keeps the drop readable over flat backgrounds
    body = Image.new('RGBA', (w, h), _mix(accent, (255, 255, 255), .7) + (0,))
    body.putalpha(mask.point(lambda v: v * veil // 255))
    out.alpha_composite(body)
    if rest is not None:
        stalk = Image.new('RGBA', (w, h), _mix(accent, (255, 255, 255), .8) + (0,))
        stalk.putalpha(rest.point(lambda v: v * 70 // 255))
        out.alpha_composite(stalk)
    # rim: thin bright edge, stronger on the upper left where the light comes from
    ring = ImageChops.subtract(mask, mask.filter(ImageFilter.MinFilter(3)))
    rim = Image.new('RGBA', (w, h), (255, 255, 255, 0))
    rim.putalpha(ring.point(lambda v: v * 150 // 255))
    out.alpha_composite(rim)
    inner = ImageChops.subtract(mask.filter(ImageFilter.MinFilter(5)), mask.filter(ImageFilter.MinFilter(11)))
    shade = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    shade.putalpha(inner.filter(ImageFilter.GaussianBlur(2 * SS)).point(lambda v: v * 40 // 255))
    out.alpha_composite(shade)
    if orb:
        ox, oy, r = orb
        hi = Image.new('L', (w, h))
        ImageDraw.Draw(hi).arc((ox - r * .76, oy - r * .76, ox + r * .76, oy + r * .76), 196, 262, fill=255, width=max(2, int(r * .1)))
        spec = Image.new('RGBA', (w, h), (255, 255, 255, 0))
        spec.putalpha(ImageChops.multiply(hi.filter(ImageFilter.GaussianBlur(1.4 * SS)), mask).point(lambda v: v * 210 // 255))
        out.alpha_composite(spec)
        low = Image.new('L', (w, h))
        ImageDraw.Draw(low).ellipse((ox - r * .55, oy + r * .35, ox + r * .55, oy + r * .9), fill=255)
        caustic = Image.new('RGBA', (w, h), (255, 255, 255, 0))
        caustic.putalpha(ImageChops.multiply(low.filter(ImageFilter.GaussianBlur(5 * SS)), mask).point(lambda v: v * 46 // 255))
        out.alpha_composite(caustic)


def _halo(out, mask, accent, strength):
    glow = Image.new('RGBA', out.size, accent + (0,))
    glow.putalpha(mask.filter(ImageFilter.GaussianBlur(8 * SS)).point(lambda v: v * strength // 255))
    out.alpha_composite(glow)


def _mark(img, mark, progress, t, ox, oy, r):
    if not mark:
        return
    d = ImageDraw.Draw(img)
    ink = (255, 255, 255, 255)
    width = max(2, round(r * .14))
    if mark == 'dots':
        for i in range(3):
            wave = math.sin(t * 5.8 - i * .92)
            rr = r * (.1 + .014 * wave)
            x, y = ox + (i - 1) * r * .34, oy - r * .1 * wave
            d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=(255, 255, 255, round(225 + 30 * wave)))
    elif mark == 'check':
        pts = [(ox - r * .36, oy + r * .02), (ox - r * .1, oy + r * .28), (ox + r * .4, oy - r * .26)]
        first = min(1, progress / .34)
        second = max(0, (progress - .34) / .66)
        a = pts[0]
        b = (a[0] + (pts[1][0] - a[0]) * first, a[1] + (pts[1][1] - a[1]) * first)
        d.line((a, b), fill=ink, width=width, joint='curve')
        if second:
            c = (pts[1][0] + (pts[2][0] - pts[1][0]) * second, pts[1][1] + (pts[2][1] - pts[1][1]) * second)
            d.line((pts[1], c), fill=ink, width=width, joint='curve')
        for p in (a, b):
            d.ellipse((p[0] - width / 2, p[1] - width / 2, p[0] + width / 2, p[1] + width / 2), fill=ink)
    elif mark == 'cross':
        k = r * .28
        d.line((ox - k, oy - k, ox + k, oy + k), fill=ink, width=width)
        d.line((ox - k, oy + k, ox + k, oy - k), fill=ink, width=width)
    elif mark == 'menu':
        for i in (-1, 0, 1):
            x = ox + i * r * .32
            d.ellipse((x - r * .09, oy - r * .09, x + r * .09, oy + r * .09), fill=ink)


def _seam(out, accent, lit):
    """The resting seam: a short line lit in the theme colour, hugging the top edge."""
    w, _ = out.size
    cx = w // 2
    line = Image.new('L', out.size)
    ImageDraw.Draw(line).rounded_rectangle((cx - 22 * SS, 0, cx + 22 * SS, 3 * SS), radius=SS, fill=255)
    glow = Image.new('RGBA', out.size, accent + (0,))
    glow.putalpha(line.filter(ImageFilter.GaussianBlur(5 * SS)).point(lambda v: min(255, v * 2) * lit // 255))
    core = Image.new('RGBA', out.size, _mix(accent, (255, 255, 255), .6) + (0,))
    core.putalpha(line.point(lambda v: v * lit // 255))
    out.alpha_composite(glow)
    out.alpha_composite(core)


def _grab_area(out):
    """Invisible but clickable pixels around the seam, so the edge is easy to grab."""
    w, _ = out.size
    pad = Image.new('RGBA', out.size)
    ImageDraw.Draw(pad).rectangle((w // 2 - 34 * SS, 0, w // 2 + 34 * SS, 22 * SS), fill=(0, 0, 0, 1))
    out.alpha_composite(pad)


def render_hang(stage='rest', mark=None, progress=1.0, t=0.0, accent='#36CFE0', backdrop=None):
    """Hanging frame. `backdrop` is the screen under the drop's square (any size), bent inside it."""
    base = _rgb(accent)
    w, h = SIZE[0] * SS, SIZE[1] * SS
    out = Image.new('RGBA', (w, h))
    _grab_area(out)
    r, cy = STAGES.get(stage, (0, 0))
    if stage in ('preparing', 'ready'):
        # breathing while preparing: a slow squash of the drop
        breath = math.sin(t * 2.9) * .03 if stage == 'preparing' else 0
        rx, ry = r * (1 + breath), r * (1 - breath)
    else:
        rx = ry = r
    cx = w // 2
    if r == 0:
        _seam(out, base, 255)
        return out.resize(SIZE, Image.LANCZOS)
    rx, ry, cy = rx * SS, ry * SS, cy * SS
    seam = ('r', (cx - SEAM[0] * SS / 2, -SEAM[1] * SS / 2, cx + SEAM[0] * SS / 2, SEAM[1] * SS / 2))
    stalk = ('r', (cx - 2.5 * SS, 0, cx + 2.5 * SS, cy - ry + 2 * SS))
    drop = ('o', (cx - rx, cy - ry, cx + rx, cy + ry))
    mask = _goo([seam, stalk, drop] if stage != 'peek' else [seam, drop], (w, h))
    _halo(out, mask, base, 70 if stage == 'ready' else 50)
    _glass(out, mask, (cx, cy, max(rx, ry)), base, backdrop)
    if stage == 'peek':
        _seam(out, base, 160)
    _mark(out, mark, progress, t, cx, cy, max(rx, ry))
    return out.resize(SIZE, Image.LANCZOS)


def render_token(mark='check', progress=1.0, t=0.0, accent='#36CFE0', backdrop=None, stretch=(1.0, 1.0)):
    """The drop pulled off the edge: free, a little bigger, squashing along its motion."""
    base = _rgb(accent)
    w, h = TOKEN[0] * SS, TOKEN[1] * SS
    out = Image.new('RGBA', (w, h))
    r = 30 * SS
    rx, ry = r * stretch[0], r * stretch[1]
    cx, cy = w // 2, h // 2
    mask = _goo([('o', (cx - rx, cy - ry, cx + rx, cy + ry))], (w, h), merge=0)
    _halo(out, mask, base, 80)
    _glass(out, mask, (cx, cy, max(rx, ry)), base, backdrop)
    _mark(out, mark, progress, t, cx, cy, r)
    return out.resize(TOKEN, Image.LANCZOS)


def render_glow(accent='#36CFE0', strength=1.0):
    """The top edge lighting up where the drop was torn off, fading to both sides."""
    base = _rgb(accent)
    w, h = GLOW
    out = Image.new('RGBA', (w, h))
    line = Image.new('L', (w, h))
    ImageDraw.Draw(line).rectangle((0, 0, w, 2), fill=255)
    row = [round(255 * max(0.0, 1 - abs(x - w / 2) / (w / 2)) ** 1.6) for x in range(w)]
    across = Image.new('L', (w, h))
    across.putdata(row * h)
    line = ImageChops.multiply(line.filter(ImageFilter.GaussianBlur(2)).point(lambda v: min(255, v * 3)), across)
    core = Image.new('RGBA', (w, h), _mix(base, (255, 255, 255), .45) + (0,))
    core.putalpha(line.point(lambda v: int(v * strength)))
    out.alpha_composite(core)
    return out


_cache = {}


def frame(stage='rest', mark=None, progress=1.0, t=0.0, accent='#36CFE0'):
    """Cached hanging frame without a capture (rest, peek, and the fallback when capture is unavailable)."""
    key = (stage, mark, round(progress * 10), round(t * 12) % 24 if stage == 'preparing' or mark == 'dots' else 0, accent)
    if key not in _cache:
        if len(_cache) > 400:
            _cache.clear()
        _cache[key] = render_hang(stage, mark, key[2] / 10, key[3] / 12, accent)
    return _cache[key]


def premultiplied_bgra(img):
    """Bytes for UpdateLayeredWindow: BGRA with color premultiplied by alpha."""
    r, g, b, a = img.split()
    r, g, b = (ImageChops.multiply(c, a) for c in (r, g, b))
    return Image.merge('RGBA', (b, g, r, a)).tobytes()
