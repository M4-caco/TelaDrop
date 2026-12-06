from playwright.sync_api import sync_playwright
from pathlib import Path
root=Path.cwd();html=(root/'Previa-Visual.html').read_text()
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 for width in [393,1280]:
  page=b.new_page(viewport={'width':width,'height':950},device_scale_factor=1);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.set_content(html.replace("const suppliedToken=new URLSearchParams(location.search).get('token');","const suppliedToken=null;").replace("const token=suppliedToken||sessionStorage.getItem('flowlink-token');","const token=null;"));page.wait_for_selector('#display-settings input',state='attached');page.evaluate("document.querySelector('#preferences').showModal()")
  assert page.locator('.display-map g').count()==2
  assert page.locator('.display-row input').first.input_value()=='32'
  if width==393:page.screenshot(path='/mnt/data/MultiClean-editor-beta5-393.png')
  else:page.screenshot(path='/mnt/data/MultiClean-editor-beta5-1280.png')
  page.get_by_role('button',name='3 telas',exact=True).click();assert page.locator('.display-map g').count()==3
  page.locator('.display-row input').first.fill('34');page.locator('.display-row input').first.press('Tab');page.wait_for_timeout(250)
  page.get_by_label('Disposição',exact=True).select_option('v');page.get_by_label('Alinhamento',exact=True).select_option('center');page.get_by_role('button',name='Salvar disposição').click();page.wait_for_function("state.display_profile.count===3 && state.display_profile.mode==='v' && state.display_profile.screens.main.size===34");assert page.locator('.grid-monitor').count()==3
  page.get_by_label('Disposição',exact=True).select_option('custom');assert page.locator('.display-map g').count()==3
  group=page.locator('.display-map g').last;rect=group.bounding_box();page.mouse.move(rect['x']+rect['width']/2,rect['y']+rect['height']/2);page.mouse.down();page.mouse.move(rect['x']+rect['width']/2+12,rect['y']+rect['height']/2,steps=5);page.mouse.up();assert page.evaluate("displayDraft.screens.third.position[0]!==0")
  page.get_by_role('button',name='Salvar disposição').click();page.wait_for_function("state.display_profile.mode==='custom'")
  page.get_by_role('button',name='Restaurar automático').click();page.wait_for_function("state.display_profile.mode==='auto'");assert not errors,errors
  print(width,'px: 3 telas, polegadas, posição, alinhamento, arraste, salvar e restaurar OK');page.close()
 b.close()
