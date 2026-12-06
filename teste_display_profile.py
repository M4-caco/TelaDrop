import unittest
from unittest.mock import Mock,patch
import flowlink as f
class DisplayProfile(unittest.TestCase):
 def setUp(self):
  self.old=f.cfg.copy(); f.cfg['display_profile']={};f.cfg['screens']={}
  self.ms=[dict(id='h',rect=(0,0,2560,1440),primary=True),dict(id='v',rect=(2560,0,1080,1920),primary=False),dict(id='t',rect=(-1920,0,1920,1080),primary=False)]
  self.a=f.App.__new__(f.App);self.a.ms=self.ms;self.a.players={};self.a.last=None;self.a.default=None;self.a.main_area=None;self.a.hide_preview=Mock()
 def tearDown(self):f.cfg.clear();f.cfg.update(self.old)
 def test_auto(self):
  p=f.display_profile(self.ms);self.assertEqual(p['count'],0);self.assertEqual(p['screens']['h']['size'],32);self.assertEqual(p['screens']['v']['size'],23);self.assertEqual(f.active_displays(self.ms),self.ms)
 def test_manual_does_not_change_pixels(self):
  v={'count':2,'mode':'v','order':['v','h','t'],'align':'bottom','screens':{'v':{'size':35,'orientation':'h'}}}
  with patch.object(f,'save') as save:self.a.command({'action':'display_profile','value':v});save.assert_called_once()
  self.assertEqual([m['id'] for m in f.active_displays(self.ms)],['v','h']);self.assertEqual(f.target_rect(self.ms,'v','0'),(2560,0,1080,960));self.assertEqual(self.a.free_destination(),('v','0'));self.assertEqual(f.cfg['display_profile']['screens']['v']['size'],35)
 def test_reject_hide_occupied(self):
  self.a.players={'a':{'monitor':'v'}}
  with self.assertRaisesRegex(Exception,'Mova ou encerre'):self.a.command({'action':'display_profile','value':{'count':1}})
 def test_reset(self):
  with patch.object(f,'save'):self.a.command({'action':'display_profile','value':{'count':1}});self.a.command({'action':'display_profile','value':None})
  self.assertEqual(f.active_displays(self.ms),self.ms)
 def test_invalid_saved_values(self):
  p=f.display_profile(self.ms,{'count':False,'order':['v','v','invalid',{}],'mode':None,'screens':{'v':{'size':-5,'orientation':'wrong'}}});self.assertEqual(p['order'],['v','h','t']);self.assertEqual(p['count'],0);self.assertEqual(p['screens']['v'],{'size':23,'orientation':'auto'})
 def test_overlap_rejected(self):
  p={'mode':'custom','screens':{'h':{'position':[0,0]},'v':{'position':[0,0]}}}
  with self.assertRaisesRegex(Exception,'sobrepor'): self.a.command({'action':'display_profile','value':p})
 def test_disk_roundtrip(self):
  import tempfile
  from pathlib import Path
  with tempfile.TemporaryDirectory() as tmp,patch.object(f,'CONFIG',Path(tmp)/'settings.json'):
   self.a.command({'action':'display_profile','value':{'count':2,'mode':'h','order':['v','h','t'],'screens':{'h':{'size':31.5}}}})
   self.assertEqual(f.load()['display_profile']['screens']['h']['size'],31.5)
   self.assertEqual(f.load()['display_profile']['order'],['v','h','t'])
