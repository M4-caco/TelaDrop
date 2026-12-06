"""Teste de tomada de controle sem Windows/VLC."""
import os,tempfile,unittest
_temp=tempfile.TemporaryDirectory(); os.environ['LOCALAPPDATA']=_temp.name
from flowlink import App,cfg
class Player:
    def __init__(self): self.playing=True
    def is_playing(self): return self.playing
class TestAuto(unittest.TestCase):
    def setUp(self):
        self.app=App.__new__(App); cfg['auto_takeover']=True
        self.mp=Player(); self.p=dict(id='a',source_slot=1,independent=False,mp=self.mp,uri='https://example.org/one')
        self.app.players={'a':self.p}; self.app.slots={1:dict(pid='a',uri=self.p['uri']),2:dict(pid=None,uri='')}
    def test_wait_and_preserve(self):
        self.app.check_auto_takeover(10); self.app.check_auto_takeover(10.9); self.assertFalse(self.p['independent']); self.app.check_auto_takeover(11.1)
        self.assertTrue(self.p['independent']); self.assertIs(self.p['mp'],self.mp); self.assertEqual(self.app.slots[1]['pid'],None); self.assertEqual(self.app.slots[1]['uri'],''); self.app.dlna_play(1)
    def test_pause_resets(self):
        self.app.check_auto_takeover(10); self.mp.playing=False; self.app.check_auto_takeover(10.5); self.mp.playing=True; self.app.check_auto_takeover(11); self.assertFalse(self.p['independent']); self.app.check_auto_takeover(12.1); self.assertTrue(self.p['independent'])
    def test_manual_mode(self):
        self.app.set_auto_takeover(False); self.app.check_auto_takeover(10); self.app.check_auto_takeover(99); self.assertFalse(self.p['independent']); self.app.take_over('a'); self.assertTrue(self.p['independent'])
    def test_two_sessions(self):
        b=dict(id='b',source_slot=2,independent=False,mp=Player(),uri='https://example.org/two'); self.app.players['b']=b; self.app.slots[2].update(pid='b',uri=b['uri']); self.app.check_auto_takeover(1); self.app.check_auto_takeover(2.1); self.assertTrue(self.p['independent'] and b['independent']); self.assertEqual(len(self.app.players),2)
    def test_no_takeover_if_slot_changed(self):
        self.app.slots[1]['pid']='other'; self.app.check_auto_takeover(1); self.app.check_auto_takeover(9); self.assertFalse(self.p['independent'])
    def test_toggle(self):
        self.app.check_auto_takeover(1); self.app.set_auto_takeover(False); self.app.set_auto_takeover(True); self.app.check_auto_takeover(9); self.assertFalse(self.p['independent']); self.app.check_auto_takeover(10.1); self.assertTrue(self.p['independent'])
if __name__=='__main__': unittest.main()
