"""Liquid glass frames for the Windows edge bubble. Pure Pillow, so it renders and tests anywhere.

A frame is an RGBA image of SIZE pixels. The bubble hugs the left edge of the window (the screen
edge); while dragging it is a free orb in the middle of the window.
"""
import math
from PIL import Image, ImageChops, ImageDraw, ImageFilter

SIZE = (140, 120)
SS = 2  # supersampling for smooth edges


def _rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def _mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def _goo(blobs, size):
    """Metaball union of circles/rects: blur then threshold gives the liquid neck between shapes."""
    w, h = size
    m = Image.new('L', size)
    d = ImageDraw.Draw(m)
    for kind, box in blobs:
        if kind == 'o':d.ellipse(box, fill=255)
        elif kind == 'n':d.rectangle(box, fill=255)
        else:d.rounded_rectangle(box, fill=255, radius=(box[2] - box[0]) / 2)
    r = 7 * SS
    m = m.filter(ImageFilter.GaussianBlur(r))
    return m.point(lambda v: 0 if v < 96 else 255 if v > 132 else (v - 96) * 255 // 36)


def _shape(phase, dragging, cx, cy):
    w, h = SIZE[0] * SS, SIZE[1] * SS
    if dragging:
        r = 27 * SS
        return [('o', (cx - r, cy - r, cx + r, cy + r))], (cx, cy, r)
    mid = h // 2
    sliver = ('r', (-6 * SS, mid - 24 * SS, 7 * SS, mid + 24 * SS))
    if phase < .02:
        return [sliver], None
    r = (6 + 17 * phase) * SS
    x = (6 + 34 * phase) * SS
    neck = ('n', (0, mid - r * .42, x, mid + r * .42))
    return [sliver, neck, ('o', (x - r, mid - r, x + r, mid + r))], (x, mid, r)


_cache = {}


def frame(color='#FF5C4D', phase=0.0, mark=None, progress=1.0, t=0.0, dragging=False):
    key = (color, round(phase * 20), mark, round(progress * 10), round(t * 12) % 12 if mark == 'dots' else 0, dragging)
    if key not in _cache:
        if len(_cache) > 600:_cache.clear()
        _cache[key] = render(color, key[1] / 20, mark, key[3] / 10, key[4] / 12, dragging)
    return _cache[key]


def render(color='#FF5C4D', phase=0.0, mark=None, progress=1.0, t=0.0, dragging=False, center=None):
    """phase 0..1 grows the drop out of the edge; mark is None, 'dots', 'check' or 'cross'."""
    w, h = SIZE[0] * SS, SIZE[1] * SS
    cx, cy = center or (w // 2, h // 2)
    blobs, orb = _shape(phase, dragging, cx, cy)
    mask = _goo(blobs, (w, h))
    base = _rgb(color)
    top, bottom = _mix(base, (255, 255, 255), .28), _mix(base, (40, 0, 10), .18)

    # Body: theme gradient, slightly translucent like tinted glass.
    body = Image.new('RGBA', (w, h))
    bd = ImageDraw.Draw(body)
    for y in range(h):
        bd.line((0, y, w, y), fill=_mix(top, bottom, y / h) + (236,))
    out = Image.new('RGBA', (w, h))
    shadow = Image.new('RGBA', (w, h), (20, 0, 8, 0))
    shadow.putalpha(mask.filter(ImageFilter.GaussianBlur(6 * SS)).point(lambda v: v * 95 // 255))
    out.alpha_composite(shadow, (0, 3 * SS))
    glow = Image.new('RGBA', (w, h), base + (0,))
    glow.putalpha(mask.filter(ImageFilter.GaussianBlur(12 * SS)).point(lambda v: v * 70 // 255))
    out.alpha_composite(glow)
    body.putalpha(ImageChops.multiply(body.getchannel('A'), mask))
    out.alpha_composite(body)

    # Glass: bright rim on the upper-left, darker inner edge below, and a soft specular highlight.
    inner = mask.filter(ImageFilter.MinFilter(5))
    rim = ImageChops.subtract(mask, inner)
    light = Image.new('L', (w, h))
    ImageDraw.Draw(light).ellipse((-w * .2, -h * .5, w * .9, h * .62), fill=255)
    light = light.filter(ImageFilter.GaussianBlur(10 * SS))
    rim_layer = Image.new('RGBA', (w, h), (255, 255, 255, 0))
    rim_layer.putalpha(ImageChops.multiply(rim, light.point(lambda v: 60 + v * 195 // 255)))
    out.alpha_composite(rim_layer)
    shade = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    shade.putalpha(ImageChops.multiply(ImageChops.subtract(mask, mask.filter(ImageFilter.MinFilter(9))),
                                       ImageChops.invert(light)).point(lambda v: v * 70 // 255))
    out.alpha_composite(shade)
    if orb:
        ox, oy, r = orb
        spec = Image.new('L', (w, h))
        ImageDraw.Draw(spec).ellipse((ox - r * .62, oy - r * .78, ox + r * .18, oy - r * .22), fill=255)
        spec = ImageChops.multiply(spec.filter(ImageFilter.GaussianBlur(3 * SS)), mask).point(lambda v: v * 150 // 255)
        hi = Image.new('RGBA', (w, h), (255, 255, 255, 0))
        hi.putalpha(spec)
        out.alpha_composite(hi)
        _mark(out, mark, progress, t, ox, oy, r)
    return out.resize(SIZE, Image.LANCZOS)


def _mark(img, mark, progress, t, ox, oy, r):
    if not mark:
        return
    d = ImageDraw.Draw(img)
    ink = (255, 255, 255, 255)
    width = max(2, round(r * .16))
    if mark == 'dots':
        for i in range(3):
            wave = math.sin(t * 6.2 - i * .9)
            rr = r * (.11 + .02 * wave)
            x, y = ox + (i - 1) * r * .36, oy - r * .1 * wave
            d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=(255, 255, 255, round(225 + 30 * wave)))
    elif mark == 'check':
        pts = [(ox - r * .38, oy + r * .02), (ox - r * .1, oy + r * .3), (ox + r * .42, oy - r * .28)]
        first = min(1, progress / .35)
        second = max(0, (progress - .35) / .65)
        a = pts[0]
        b = (a[0] + (pts[1][0] - a[0]) * first, a[1] + (pts[1][1] - a[1]) * first)
        d.line((a, b), fill=ink, width=width, joint='curve')
        if second:
            c = (pts[1][0] + (pts[2][0] - pts[1][0]) * second, pts[1][1] + (pts[2][1] - pts[1][1]) * second)
            d.line((pts[1], c), fill=ink, width=width, joint='curve')
        for p in (a, b):
            d.ellipse((p[0] - width / 2, p[1] - width / 2, p[0] + width / 2, p[1] + width / 2), fill=ink)
    elif mark == 'cross':
        k = r * .3
        d.line((ox - k, oy - k, ox + k, oy + k), fill=ink, width=width)
        d.line((ox - k, oy + k, ox + k, oy - k), fill=ink, width=width)


def premultiplied_bgra(img):
    """Bytes for UpdateLayeredWindow: BGRA with color premultiplied by alpha."""
    r, g, b, a = img.split()
    r, g, b = (ImageChops.multiply(c, a) for c in (r, g, b))
    return Image.merge('RGBA', (b, g, r, a)).tobytes()
