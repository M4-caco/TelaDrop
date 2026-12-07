"""Page-specific mapping of existing classes onto the liquid glass recipe (see glass_snippets.py)."""
GLASS = ('background:var(--lg-fill);-webkit-backdrop-filter:var(--lg-blur);backdrop-filter:var(--lg-blur);'
         'border:1px solid rgba(255,255,255,.13);box-shadow:var(--lg-shadow)')
RIM = ('content:"";position:absolute;inset:0;border-radius:inherit;padding:1px;pointer-events:none;'
       'background:linear-gradient(145deg,rgba(255,255,255,.6),rgba(255,255,255,0) 32%,rgba(255,255,255,0) 68%,rgba(255,255,255,.22));'
       '-webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude')
PILL = ('background:linear-gradient(135deg,rgba(255,255,255,.14),rgba(255,255,255,.05));-webkit-backdrop-filter:blur(16px) saturate(180%);'
        'backdrop-filter:blur(16px) saturate(180%);border:1px solid rgba(255,255,255,.16);box-shadow:inset 0 1px 0 rgba(255,255,255,.3),0 6px 18px rgba(0,0,0,.25)')
DROP = ('background:radial-gradient(120% 120% at 30% 18%,rgba(255,255,255,.55),rgba(255,255,255,0) 42%),radial-gradient(circle at 50% 120%,rgba(255,255,255,.25),transparent 55%),var(--accent,#FF5C4D);'
        'color:var(--lg-ink);border:1px solid rgba(255,255,255,.35);box-shadow:inset 0 1px 1px rgba(255,255,255,.7),inset 0 -6px 14px rgba(0,0,0,.18),0 10px 28px rgba(var(--rgb,255,92,77),.45)')

SURFACES = ('.glass,#controls .playback-module,#controls .player-heading,#volume-control .pillar,dialog,#theme-menu,'
            'html body.desktop #captured-videos,html body.desktop .topbar,#td-toast')
PANEL = f'''
html{{background:var(--lg-ink)}}
html body,html body.desktop{{background:transparent;color:var(--lg-text);font-family:"Segoe UI Variable Text","Segoe UI",Roboto,system-ui,sans-serif}}
{SURFACES}{{{GLASS}}}
.glass,#controls .playback-module,#controls .player-heading,#volume-control .pillar,html body.desktop #captured-videos,#theme-menu{{border-radius:24px}}
dialog{{border-radius:28px;color:var(--lg-text)}} dialog::backdrop{{background:rgba(6,8,12,.45);-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px)}}
.glass::before,#controls .playback-module::before,#controls .player-heading::before,#volume-control .pillar::before,html body.desktop #captured-videos::before{{{RIM}}}
#controls .playback-module,#controls .player-heading,#volume-control .pillar,html body.desktop #captured-videos{{position:relative}}
html body.desktop .topbar{{border:0;border-bottom:1px solid rgba(255,255,255,.1);border-radius:0;box-shadow:inset 0 -1px 0 rgba(255,255,255,.04)}}
html body.desktop #desktop-rail{{background:rgba(255,255,255,.03);border-right:1px solid rgba(255,255,255,.08)}}
.eyebrow,.pref-title{{color:var(--lg-muted);letter-spacing:.08em;font-weight:600}}
.pref-title{{font-size:12px;text-transform:uppercase;margin:4px 0 12px}}
small,.muted,.hint,.footer,#time,#audio-info,#ownership{{color:var(--lg-muted)}}
button,.button-link,html body.desktop .monitor-actions button{{{PILL};border-radius:14px;color:var(--lg-text)}}
button:hover,.button-link:hover{{background:linear-gradient(135deg,rgba(255,255,255,.22),rgba(255,255,255,.08))}}
button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible,summary:focus-visible{{outline:2px solid rgba(255,255,255,.85);outline-offset:2px}}
.top-actions .icon-button,#preferences-close,html body.desktop #desktop-rail button{{border-radius:50%}}
#controls .transport button{{background:transparent;border-color:transparent;box-shadow:none;-webkit-backdrop-filter:none;backdrop-filter:none}}
#controls .transport button:hover{{{PILL}}}
#controls .transport #play.play-toggle,html body.desktop #watch-button{{{DROP}}}
#controls .transport #play.play-toggle{{-webkit-backdrop-filter:none;backdrop-filter:url(#lg-refract) blur(6px)}}
#controls .end-button{{color:var(--lg-muted)}}#controls .end-button:hover{{color:#FFB3AB;border-color:rgba(255,92,77,.5)}}
#controls #volfill{{background:linear-gradient(0deg,var(--accent),rgba(255,255,255,.75))}}
.grid-choice{{{PILL};border-radius:18px;color:var(--lg-muted)}}
.grid-choice[aria-pressed=true]{{background:linear-gradient(135deg,rgba(var(--rgb),.38),rgba(var(--rgb),.12));border-color:rgba(255,255,255,.45);color:var(--lg-text)}}
.grid-choice .grid-frame{{fill:rgba(255,255,255,.04);stroke:rgba(255,255,255,.3)}}.grid-choice .grid-zone{{fill:rgba(255,255,255,.08);stroke:rgba(255,255,255,.28)}}
.grid-choice[aria-pressed=true] .grid-zone{{fill:var(--accent);fill-opacity:.55;stroke:#fff}}
body:not(.desktop) #map-wrap{{background:rgba(0,0,0,.18);border:1px solid rgba(255,255,255,.1);border-radius:18px}}
.capture-card{{{PILL};border-radius:16px}}.capture-card:hover{{border-color:rgba(255,255,255,.35)}}
.capture-thumb{{background:linear-gradient(145deg,rgba(var(--rgb),.45),rgba(255,255,255,.04));border-radius:11px}}
.capture-handle{{color:rgba(255,255,255,.45)}}
.status:before{{background:#43E57E;box-shadow:0 0 12px #43e57e}}
.brand svg{{color:var(--accent);filter:drop-shadow(0 0 12px rgba(var(--rgb),.55))}}
input[type=checkbox]{{accent-color:var(--accent);width:18px;height:18px}} input[type=range]{{accent-color:var(--accent)}}
.td-art{{background:linear-gradient(135deg,rgba(var(--rgb),.45),rgba(var(--rgb),.12));color:#fff;border:1px solid rgba(255,255,255,.2)}}
'''

PANEL += '''
/* Phone-only actions: a settings list, one full-width row each. */
html body.native .native-actions{display:grid;grid-template-columns:1fr;gap:8px;margin-top:18px}
.native-actions button{display:flex;justify-content:space-between;align-items:center;width:100%;min-height:52px;padding:14px 18px;text-align:left;font-size:15px;border-radius:16px}
.native-actions button::after{content:"›";font-size:22px;line-height:1;color:var(--lg-muted)}
#preferences > button:last-child{width:100%;min-height:52px;color:#FFB3AB;border-color:rgba(255,92,77,.35)}
'''

PANEL += '''
/* Desktop: no clipped side list, readable small text. */
html body.desktop #captured-videos{overflow-x:hidden;overflow-y:auto;padding:18px 14px}
.capture-card{min-width:0;max-width:100%}
.capture-label{display:block;min-width:0;flex:1}
.capture-meta{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.capture-title{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;line-height:1.25}
.capture-title{font-size:14px;font-weight:600}
html body .capture-meta{font-size:12px;color:var(--lg-muted);margin-top:4px}
.capture-thumb{flex:none;width:72px;height:48px;display:grid;place-items:center;overflow:hidden}
#watch-wrap small,#ownership,#status,.favorite-row,#favorite-area{font-size:12px!important;color:var(--lg-muted)!important}
html body.desktop .topbar{background:rgba(255,255,255,.04)!important}
'''

PLAYER = f'''
#dock{{{GLASS};border-radius:22px}}
#dock::before{{{RIM}}}
#close{{{PILL};border-radius:50%;color:#fff}}
#status,#jump-feedback{{{GLASS};border-radius:18px}}
#play{{{DROP};width:44px;height:44px;border-radius:50%;display:grid;place-items:center;padding:0;-webkit-backdrop-filter:none;backdrop-filter:url(#lg-refract) blur(6px)}}
#play svg{{width:18px;height:18px}}
#volume-button svg{{width:20px;height:20px;display:block}}
#row button:not(#play),#row select{{border-radius:12px;padding:5px 10px}}
#row button:not(#play):hover,#row select:hover{{{PILL}}}
'''

WELCOME = f'''
html{{background:var(--lg-ink)}} body{{background:transparent!important}}
.card{{{GLASS};border-radius:34px}} .card::before{{{RIM}}}
button{{{DROP};-webkit-backdrop-filter:none;backdrop-filter:url(#lg-refract) blur(6px)}}
button.secondary{{{PILL};color:var(--lg-text)}}
.steps span{{{PILL};color:#fff}}
.orb{{background:radial-gradient(120% 120% at 30% 15%,rgba(255,255,255,.6),rgba(255,255,255,0) 45%),linear-gradient(135deg,#FF7A45,#F23D5C);border:1px solid rgba(255,255,255,.4);box-shadow:inset 0 1px 1px rgba(255,255,255,.8),inset 0 -10px 20px rgba(0,0,0,.18),0 16px 40px rgba(242,61,92,.5)}}
'''

PAGES = {'control.html': PANEL, 'web_player.html': PLAYER, 'android/app/src/main/assets/onboarding.html': WELCOME}
