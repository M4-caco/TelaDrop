"""Liquid glass design tokens shared by the panel, the web player and the phone welcome screen.
Run `python tools/glass_snippets.py` after editing to re-inject them into the pages."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
START, END = '/* <liquid-glass> */', '/* </liquid-glass> */'

CORE = START + r'''
:root{--lg-ink:#0B0D12;--lg-text:#F6F3F1;--lg-muted:rgba(246,243,241,.62);
 --lg-fill:linear-gradient(135deg,rgba(255,255,255,.12),rgba(255,255,255,.035) 60%,rgba(255,255,255,.07));
 --lg-blur:blur(26px) saturate(185%);
 --lg-shadow:inset 0 1px 0 rgba(255,255,255,.32),inset 0 -1px 0 rgba(255,255,255,.05),inset 0 0 22px rgba(255,255,255,.05),0 18px 44px rgba(0,0,0,.38)}
/* Liquid backdrop: slow coral blobs give the glass something to bend. */
.lg-liquid{position:fixed;inset:-20vmax;z-index:-1;pointer-events:none;background:
 radial-gradient(28vmax 24vmax at 18% 22%,rgba(var(--rgb,255,92,77),.55),transparent 70%),
 radial-gradient(26vmax 22vmax at 78% 30%,rgba(255,138,61,.38),transparent 70%),
 radial-gradient(30vmax 26vmax at 60% 82%,rgba(242,61,92,.42),transparent 70%),
 radial-gradient(24vmax 20vmax at 22% 78%,rgba(120,90,255,.22),transparent 70%),var(--lg-ink);
 filter:blur(30px);animation:lg-flow 26s ease-in-out infinite alternate}
@keyframes lg-flow{0%{transform:translate3d(0,0,0) rotate(0)}50%{transform:translate3d(3vmax,-2vmax,0) rotate(8deg)}100%{transform:translate3d(-2vmax,2vmax,0) rotate(-6deg)}}
.lg-glass{position:relative;background:var(--lg-fill);-webkit-backdrop-filter:var(--lg-blur);backdrop-filter:var(--lg-blur);border:1px solid rgba(255,255,255,.13);box-shadow:var(--lg-shadow)}
.lg-glass::before{content:'';position:absolute;inset:0;border-radius:inherit;padding:1px;pointer-events:none;
 background:linear-gradient(145deg,rgba(255,255,255,.6),rgba(255,255,255,0) 32%,rgba(255,255,255,0) 68%,rgba(255,255,255,.22));
 -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude}
/* Lens refraction where Chromium supports SVG filters as backdrop (WebView2, Android WebView). */
.lg-lens{-webkit-backdrop-filter:blur(10px) saturate(190%);backdrop-filter:url(#lg-refract) blur(10px) saturate(190%)}
.lg-drop{background:radial-gradient(120% 120% at 30% 18%,rgba(255,255,255,.55),rgba(255,255,255,0) 42%),radial-gradient(circle at 50% 120%,rgba(255,255,255,.25),transparent 55%),var(--accent,#FF5C4D);
 color:var(--lg-ink);border:1px solid rgba(255,255,255,.35);box-shadow:inset 0 1px 1px rgba(255,255,255,.7),inset 0 -6px 14px rgba(0,0,0,.18),0 10px 28px rgba(var(--rgb,255,92,77),.45)}
@media (prefers-reduced-motion:reduce){.lg-liquid{animation:none}}
''' + END

FILTER = ('<svg width="0" height="0" style="position:absolute" aria-hidden="true"><filter id="lg-refract" x="-10%" y="-10%" width="120%" height="120%">'
          '<feTurbulence type="fractalNoise" baseFrequency="0.012 0.018" numOctaves="2" seed="7" result="n"/>'
          '<feGaussianBlur in="n" stdDeviation="2" result="s"/>'
          '<feDisplacementMap in="SourceGraphic" in2="s" scale="26" xChannelSelector="R" yChannelSelector="G"/></filter></svg>'
          '<div class="lg-liquid" aria-hidden="true"></div>')
MARK = '<!--liquid-glass-->'


def inject(path, extra_css=''):
    s = path.read_text(encoding='utf-8')
    block = CORE.replace(END, extra_css + END)
    if START in s:
        s = re.sub(re.escape(START) + '.*?' + re.escape(END), lambda m: block, s, flags=re.S)
    else:
        i = s.rindex('</style>'); s = s[:i] + block + '\n' + s[i:]
    if MARK not in s:
        i = s.index('</style>') + len('</style>'); s = s[:i] + MARK + FILTER + s[i:]
    path.write_text(s, encoding='utf-8')


if __name__ == '__main__':
    import extras
    for name, css in extras.PAGES.items():
        inject(ROOT / name, css)
        print('glass:', name)
