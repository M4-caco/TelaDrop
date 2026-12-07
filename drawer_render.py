"""Glass drawer that slides out of the Windows bubble to manage playing videos.

render(model, openness, hover, selected, lens) -> (RGBA image, hit boxes). Hit boxes are
(x0, y0, x1, y1, action) in window pixels; actions are ('select', pid), ('do', name) or ('move', (monitor, area)).
"""
from PIL import Image, ImageDraw, ImageFilter, ImageFont

WIDTH, PAD, SS = 330, 16, 2
ROW, BTN, MAP_H = 46, 40, 92
CONTROLS = (('toggle', 'Pausar/continuar'), ('back', '−10 s'), ('ahead', '+10 s'), ('quieter', 'Baixar som'), ('louder', 'Aumentar som'), ('close', 'Fechar'))

_fonts = {}


def font(size, bold=False):
    key = (size, bold)
    if key not in _fonts:
        names = ('seguisb.ttf', 'segoeuib.ttf', 'DejaVuSans-Bold.ttf') if bold else ('segoeui.ttf', 'DejaVuSans.ttf')
        for name in names:
            try:
                _fonts[key] = ImageFont.truetype(name, size * SS); break
            except OSError:
                continue
        else:
            _fonts[key] = ImageFont.load_default(size * SS)
    return _fonts[key]


def height(model):
    rows = max(1, len(model['players'][:4]))
    return PAD + 22 + rows * ROW + 12 + BTN + 18 + 18 + MAP_H + PAD


def _fit(draw, text, f, width):
    if draw.textlength(text, font=f) <= width:
        return text
    while text and draw.textlength(text + '…', font=f) > width:
        text = text[:-1]
    return text + '…'


def _icon(d, name, cx, cy, s, ink):
    k = s * SS
    if name == 'toggle_pause':
        for dx in (-.32, .12):
            d.rounded_rectangle((cx + dx * k, cy - .38 * k, cx + (dx + .2) * k, cy + .38 * k), radius=.06 * k, fill=ink)
    elif name == 'toggle_play':
        d.polygon([(cx - .25 * k, cy - .4 * k), (cx + .4 * k, cy), (cx - .25 * k, cy + .4 * k)], fill=ink)
    elif name in ('back', 'ahead'):
        f = font(11, True)
        d.text((cx, cy), '−10' if name == 'back' else '+10', font=f, fill=ink, anchor='mm')
    elif name in ('quieter', 'louder'):
        d.polygon([(cx - .42 * k, cy - .14 * k), (cx - .22 * k, cy - .14 * k), (cx, cy - .36 * k), (cx, cy + .36 * k), (cx - .22 * k, cy + .14 * k), (cx - .42 * k, cy + .14 * k)], fill=ink)
        w = max(2, int(.08 * k))
        d.arc((cx - .1 * k, cy - .22 * k, cx + .22 * k, cy + .22 * k), -50, 50, fill=ink, width=w)
        if name == 'louder':
            d.arc((cx - .1 * k, cy - .4 * k, cx + .42 * k, cy + .4 * k), -50, 50, fill=ink, width=w)
    elif name == 'close':
        w = max(2, int(.09 * k))
        d.line((cx - .26 * k, cy - .26 * k, cx + .26 * k, cy + .26 * k), fill=ink, width=w)
        d.line((cx - .26 * k, cy + .26 * k, cx + .26 * k, cy - .26 * k), fill=ink, width=w)


def _glass(img, box, radius, fill, rim=(255, 255, 255, 60)):
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=rim, width=SS)


def render(model, accent=(255, 92, 77), openness=1.0, hover=None, selected=None, lens=None):
    w, h = WIDTH * SS, height(model) * SS
    img = Image.new('RGBA', (w, h))
    hits = []
    # Panel: dark glass with a lit rim and soft shadow.
    shadow = Image.new('L', (w, h))
    ImageDraw.Draw(shadow).rounded_rectangle((6 * SS, 8 * SS, w - 6 * SS, h - 2 * SS), radius=26 * SS, fill=150)
    img.putalpha(shadow.filter(ImageFilter.GaussianBlur(8 * SS)))
    img = Image.composite(Image.new('RGBA', (w, h), (0, 0, 0, 255)), Image.new('RGBA', (w, h)), img.getchannel('A')).copy()
    img.putalpha(shadow.filter(ImageFilter.GaussianBlur(8 * SS)).point(lambda v: v * 120 // 255))
    panel = Image.new('RGBA', (w, h))
    pd = ImageDraw.Draw(panel)
    pd.rounded_rectangle((2 * SS, 2 * SS, w - 4 * SS, h - 6 * SS), radius=24 * SS, fill=(22, 24, 31, 236), outline=(255, 255, 255, 46), width=SS)
    sheen = Image.new('L', (w, h))
    ImageDraw.Draw(sheen).ellipse((-w * .3, -h * .5, w * .9, h * .25), fill=60)
    tint = Image.new('RGBA', (w, h), accent + (0,))
    tint.putalpha(Image.new('L', (w, h)).point(lambda v: 0))
    glow = Image.new('L', (w, h))
    ImageDraw.Draw(glow).ellipse((-w * .4, h * .55, w * .6, h * 1.4), fill=70)
    tint.putalpha(glow.filter(ImageFilter.GaussianBlur(30 * SS)))
    panel.alpha_composite(tint)
    white = Image.new('RGBA', (w, h), (255, 255, 255, 0))
    white.putalpha(sheen.filter(ImageFilter.GaussianBlur(20 * SS)))
    panel.alpha_composite(white)
    clip = Image.new('L', (w, h))
    ImageDraw.Draw(clip).rounded_rectangle((2 * SS, 2 * SS, w - 4 * SS, h - 6 * SS), radius=24 * SS, fill=255)
    panel.putalpha(Image.composite(panel.getchannel('A'), Image.new('L', (w, h)), clip))
    img.alpha_composite(panel)
    base = img
    img = Image.new('RGBA', (w, h))
    d = ImageDraw.Draw(img)
    muted, ink = (246, 243, 241, 150), (246, 243, 241, 255)
    x0, y = PAD * SS, PAD * SS
    d.text((x0, y), 'TOCANDO AGORA', font=font(11, True), fill=muted)
    y += 22 * SS
    players = model['players'][:4]
    if not players:
        d.text((x0, y + 12 * SS), 'Nenhum vídeo tocando.', font=font(13), fill=muted)
    # Selection lens slides between rows (lens is the animated y of the selected row).
    if players and lens is not None:
        ly = int(lens * SS)
        _glass(img, (x0 - 6 * SS, ly, w - (PAD - 2) * SS, ly + (ROW - 4) * SS), 16 * SS, accent + (60,), (255, 255, 255, 90))
    for i, p in enumerate(players):
        top = y + i * ROW * SS
        box = (x0 - 6 * SS, top, w - (PAD - 2) * SS, top + (ROW - 4) * SS)
        if hover == ('select', p['id']) and p['id'] != selected:
            d.rounded_rectangle(box, radius=16 * SS, fill=(255, 255, 255, 18))
        dot = accent + (255,) if p.get('playing') else (150, 150, 158, 255)
        d.ellipse((x0 + 2 * SS, top + 17 * SS, x0 + 10 * SS, top + 25 * SS), fill=dot)
        tw = w - x0 - 30 * SS - PAD * SS
        d.text((x0 + 20 * SS, top + 5 * SS), _fit(d, p.get('title') or 'Vídeo', font(14, True), tw), font=font(14, True), fill=ink)
        d.text((x0 + 20 * SS, top + 24 * SS), _fit(d, p.get('where') or '', font(12), tw), font=font(12), fill=muted)
        hits.append((box[0] // SS, box[1] // SS, box[2] // SS, box[3] // SS, ('select', p['id'])))
    y += max(1, len(players)) * ROW * SS + 12 * SS
    chosen = next((p for p in players if p['id'] == selected), players[0] if players else None)
    gap = (w - 2 * PAD * SS - len(CONTROLS) * BTN * SS) / (len(CONTROLS) - 1)
    for i, (name, _label) in enumerate(CONTROLS):
        bx = x0 + i * (BTN * SS + gap)
        box = (bx, y, bx + BTN * SS, y + BTN * SS)
        active = hover == ('do', name) and chosen
        fill = (255, 255, 255, 40 if active else 16)
        if name == 'toggle':
            fill = accent + (255 if active else 225,)
        d.ellipse(box, fill=fill, outline=(255, 255, 255, 70), width=SS)
        glyph = name if name != 'toggle' else ('toggle_pause' if chosen and chosen.get('playing') else 'toggle_play')
        _icon(d, glyph, bx + BTN * SS / 2, y + BTN * SS / 2, 18, (20, 12, 14, 255) if name == 'toggle' else ink)
        if chosen:
            hits.append((int(box[0]) // SS, box[1] // SS, int(box[2]) // SS, box[3] // SS, ('do', name)))
    y += (BTN + 18) * SS
    d.text((x0, y), 'MOVER PARA', font=font(11, True), fill=muted)
    y += 18 * SS
    _map(d, model['monitors'], chosen, hover, accent, (x0, y, w - PAD * SS, y + MAP_H * SS), hits)
    base.alpha_composite(img)
    out = base.resize((WIDTH, height(model)), Image.LANCZOS)
    if openness < 1:
        # Slide out of the bubble: reveal from the left edge with the panel fading in.
        visible = max(1, int(WIDTH * openness))
        mask = Image.new('L', out.size)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, visible, out.size[1]), radius=24, fill=int(255 * min(1, openness * 1.6)))
        out.putalpha(Image.composite(out.getchannel('A'), Image.new('L', out.size), mask))
    return out, hits


def _map(d, monitors, chosen, hover, accent, box, hits):
    if not monitors:
        return
    x0, y0, x1, y1 = box
    left = min(m['rect'][0] for m in monitors); top = min(m['rect'][1] for m in monitors)
    right = max(m['rect'][0] + m['rect'][2] for m in monitors); bottom = max(m['rect'][1] + m['rect'][3] for m in monitors)
    scale = min((x1 - x0) / (right - left), (y1 - y0) / (bottom - top))
    ox = x0 + ((x1 - x0) - (right - left) * scale) / 2
    for m in monitors:
        mx, my, mw, mh = m['rect']
        sx, sy = ox + (mx - left) * scale, y0 + (my - top) * scale
        sw, sh = mw * scale, mh * scale
        d.rounded_rectangle((sx + SS, sy + SS, sx + sw - SS, sy + sh - SS), radius=6 * SS, outline=(255, 255, 255, 60), width=SS)
        for c in m['cells']:
            cx, cy, cw, ch = c['box']
            r = (sx + cx * sw + 3 * SS, sy + cy * sh + 3 * SS, sx + (cx + cw) * sw - 3 * SS, sy + (cy + ch) * sh - 3 * SS)
            mine = chosen and c.get('pid') == chosen['id']
            busy = c.get('pid') and not mine
            action = ('move', (m['id'], c['area']))
            if mine:
                fill = accent + (230,)
            elif busy:
                fill = (255, 255, 255, 14)
            elif hover == action:
                fill = accent + (110,)
            else:
                fill = (255, 255, 255, 34)
            d.rounded_rectangle(r, radius=4 * SS, fill=fill, outline=(255, 255, 255, 120 if mine or hover == action else 40), width=SS)
            if chosen and not busy and not mine:
                hits.append((int(r[0]) // SS, int(r[1]) // SS, int(r[2]) // SS, int(r[3]) // SS, action))
