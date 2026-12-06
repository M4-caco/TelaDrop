import unittest
from unittest.mock import Mock,patch
import flowlink as f
class ApprovedGrids(unittest.TestCase):
 def setUp(self):
  self.old=f.cfg.copy();f.cfg['screens']={};f.cfg['display_profile']={}
  self.h=dict(id='h',rect=(0,0,2560,1440),primary=True);self.v=dict(id='v',rect=(2560,0,1080,1920),primary=False)
  self.a=f.App.__new__(f.App);self.a.ms=[self.h,self.v];self.a.players={};self.a.main_area=None;self.a.default=None;self.a.last=None
 def tearDown(self):f.cfg.clear();f.cfg.update(self.old)
 def test_choices(self):
  self.assertEqual(f.allowed_grids(self.h),('full','2h','3h','4'));self.assertEqual(f.allowed_grids(self.v),('full','2v','3v'))
 def test_old_invalid_grid_falls_back(self):
  f.cfg['screens']={'h':{'grid':'2v'},'v':{'grid':'4'}}
  self.assertEqual(f.grid_for(self.h),'4');self.assertEqual(f.grid_for(self.v),'2v')
 def test_server_rejects_wrong_orientation(self):
  for m,g in [('h','3v'),('v','4'),('v','2h')]:
   with self.assertRaises(f.SourceError):self.a.command({'action':'grid','monitor':m,'value':g})
 def test_replace_cannot_replace_different_or_overlapping_region(self):
  self.a.players={'old':dict(id='old',monitor='h',area='0')}
  with self.assertRaises(f.SourceError):self.a.open_source({'backend':'web'},'h','0',replace_id='wrong')
  with self.assertRaises(f.SourceError):self.a.open_source({'backend':'web'},'h','full',replace_id='old')
 def test_replace_keeps_old_on_launch_error(self):
  self.a.players={'old':dict(id='old',monitor='h',area='0')};self.a.launch=Mock(side_effect=RuntimeError('failed'));self.a.remove=Mock()
  with self.assertRaises(RuntimeError):self.a.open_source({'backend':'vlc','uri':'https://x/a.mp4'},'h','0',replace_id='old')
  self.a.remove.assert_not_called()
 def test_replace_success(self):
  self.a.players={'old':dict(id='old',monitor='h',area='0')};self.a.audio=Mock();self.a.remove=Mock();self.a.consume_destination=Mock()
  def launch(*args,**kwargs):self.a.players['new']={};return 'new'
  self.a.launch=Mock(side_effect=launch)
  self.assertEqual(self.a.open_source({'backend':'vlc','uri':'https://x/new.mp4'},'h','0',replace_id='old'),'new')
  self.a.remove.assert_called_once_with('old');self.a.launch.assert_called_once_with('https://x/new.mp4','h','0',local=False,headers=None)
 def test_mirror_cannot_open(self):
  with self.assertRaises(f.SourceError):self.a.open_source({'platform':'mirror'})

class MonitorFormats(unittest.TestCase):
 def test_defaults_and_saved_choices(self):
  for w,h,expected in [(1920,1080,'4'), (1920,1200,'4'), (3440,1440,'wide3'), (5120,1440,'2h')]:
   m=dict(id='m',rect=(0,0,w,h))
   with patch.dict(f.cfg,screens={}):self.assertEqual(f.grid_for(m),expected)
   with patch.dict(f.cfg,screens={'m':{'grid':'3h'}}):self.assertEqual(f.grid_for(m),'3h')
 def test_asymmetric_targets_and_shared_bounds(self):
  for grid in ('wide3','center4'):
   w,h=5119,1439
   m=dict(id='m',rect=(-w,13,w,h))
   cells=f.regions(m['rect'],grid)
   self.assertEqual(sum(cw*ch for x,y,cw,ch in cells),w*h)
   layout=f.monitor_layout(m)['layouts'][grid]
   for i,(x,y,cw,ch) in enumerate(cells):
    self.assertEqual(layout[i],[(x+w)/w,(y-13)/h,cw/w,ch/h])
    self.assertTrue(-w<=x<x+cw<=0 and 13<=y<y+ch<=13+h)
    with patch.dict(f.cfg,screens={'m':{'grid':grid}}):self.assertEqual(f.target_rect([m],'m',str(i)),cells[i])
    for xx,yy,ww,hh in cells[:i]:
     self.assertTrue(x+cw<=xx or xx+ww<=x or y+ch<=yy or yy+hh<=y)
