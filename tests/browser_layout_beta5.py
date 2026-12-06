from playwright.sync_api import sync_playwright
from pathlib import Path
import json
root=Path.cwd()
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 for width in [320,360,393,412,800,1280]:
  page=b.new_page(viewport={'width':width,'height':900},device_scale_factor=1)
  errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.route('http://multiclean.test/**',lambda route:route.fulfill(content_type='text/html',body=(root/'Previa-Visual.html').read_text()))
  page.set_content((root/'Previa-Visual.html').read_text().replace("const suppliedToken=new URLSearchParams(location.search).get('token');","const suppliedToken=null;").replace("const token=suppliedToken||sessionStorage.getItem('flowlink-token');","const token=null;"));page.wait_for_function("document.querySelectorAll('.grid-choice').length===7")
  buttons=page.locator('.transport button'); assert buttons.count()==5
  rects=[x.bounding_box() for x in buttons.all()]; assert max(r['y']+r['height']/2 for r in rects)-min(r['y']+r['height']/2 for r in rects)<1,rects
  assert all(rects[i]['x']+rects[i]['width']<=rects[i+1]['x']+.1 for i in range(4)),rects
  assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
  assert buttons.nth(2).get_attribute('id')=='play'
  buttons.nth(4).click();page.wait_for_function("demoState.players.find(x=>x.id==='two').time===88")
  buttons.nth(0).click();page.wait_for_function("demoState.players.find(x=>x.id==='two').time===78")
  buttons.nth(3).click();page.wait_for_function("demoState.players.find(x=>x.id==='two').rate===2")
  buttons.nth(2).click();page.wait_for_function("demoState.players.find(x=>x.id==='two').rate===1")
  if width in (393,1280):page.screenshot(path=f'/mnt/data/MultiClean-beta5-painel-{width}.png',full_page=True)
  page.evaluate("document.querySelector('#preferences').showModal()")
  assert page.locator('.grid-monitor').count()==2
  assert page.locator('.grid-monitor').nth(0).locator('.grid-choice').count()==4
  assert page.locator('.grid-monitor').nth(1).locator('.grid-choice').count()==3
  assert page.locator('.grid-monitor').nth(0).locator('[data-grid="2v"]').count()==0
  assert page.locator('.grid-monitor').nth(1).locator('[data-grid="4"]').count()==0
  assert page.locator('.grid-monitor').nth(0).locator('[data-grid="2h"]').is_disabled()
  g=page.locator('.grid-monitor').nth(1)
  assert g.locator('[data-grid="2v"]').get_attribute('aria-pressed')=='true'
  g.locator('[data-grid="3v"]').click();page.wait_for_function("document.querySelectorAll('.grid-monitor')[1].querySelector('[data-grid=\"3v\"]').getAttribute('aria-pressed')==='true'")
  assert g.locator('[data-grid="3v"] .grid-zone').count()==3
  g.locator('[data-grid="2v"]').click();page.wait_for_function("document.querySelectorAll('.grid-monitor')[1].querySelector('[data-grid=\"2v\"]').getAttribute('aria-pressed')==='true'")
  if width in (393,1280):page.screenshot(path=f'/mnt/data/MultiClean-beta5-grades-{width}.png',full_page=True)
  assert not errors,errors
  print(f'{width}px: cinco controles alinhados, sem sobreposição, saltos/velocidade/play, grades e bloqueio de monitor ocupado: OK')
  page.close()
 b.close()
