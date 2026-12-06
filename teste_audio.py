"""Teste de logica sem VLC/Windows. Execute: python teste_audio.py"""
import os, tempfile, unittest
_temp=tempfile.TemporaryDirectory(); os.environ['LOCALAPPDATA']=_temp.name
from teladrop import App, cfg, DEFAULT_VOLUME
class Player:
    def __init__(self,volume=20,mute=0,refuse_zero=False):
        self.volume=volume; self.mute=mute; self.refuse_zero=refuse_zero; self.events=[]
    def audio_get_volume(self): return self.volume
    def audio_get_mute(self): return self.mute
    def audio_set_volume(self,v):
        self.events.append(('volume',v))
        if v==0 and self.refuse_zero: return -1
        self.volume=v; return 0
    def audio_set_mute(self,v): self.events.append(('mute',v)); self.mute=int(v)
class TestAudio(unittest.TestCase):
    def setUp(self):
        cfg['exclusive']=True; self.app=App.__new__(App); self.app.selected='a'; self.app.last='b'; self.app.hide_preview=lambda:None; self.app.show_audio_osd=lambda pid:None
        self.app.players={i:dict(id=i,mp=Player(mute=int(i=='b')),volume=v,rate=1,audio_status=None) for i,v in [('a',20),('b',37),('c',12)]}
    def verify(self,selected):
        for i,p in self.app.players.items():
            self.assertTrue(p['audio_status']['confirmed'])
            if i==selected: self.assertEqual((p['mp'].volume,p['mp'].mute),(p['volume'],0))
            else: self.assertTrue(p['mp'].volume==0 or p['mp'].mute==1)
    def test_select(self):
        for i in ('a','b','c','a'):
            self.assertEqual(self.app.command(dict(action='select',id=i))['selected'],i); self.verify(i)
        self.assertEqual([p['volume'] for p in self.app.players.values()],[20,37,12])
    def test_volume(self):
        self.app.audio('b'); self.assertEqual(self.app.command(dict(action='volume_delta',id='b',value=1))['volume'],38); self.verify('b'); self.app.audio('a'); self.verify('a'); self.app.audio('b'); self.verify('b'); self.assertEqual(self.app.players['b']['volume'],38)
    def test_recreated_output(self):
        self.app.audio('b'); self.app.players['b']['mp'].mute=1; self.app.players['b']['mp'].volume=0; self.app.players['a']['mp'].volume=100; self.app.sync_audio(); self.verify('b')
    def test_zero_rejected(self):
        self.app.players['a']['mp'].refuse_zero=True; self.app.audio('b'); self.verify('b'); self.assertEqual(self.app.players['a']['mp'].mute,1); self.app.audio('a'); self.verify('a')
    def test_fast_muted(self):
        self.app.audio('a'); p=self.app.players['a']; p['rate']=4; self.app.sync_audio(); self.assertEqual(p['mp'].volume,0); p['rate']=1; self.app.sync_audio(); self.verify('a')
    def test_default(self): self.assertEqual(DEFAULT_VOLUME,20)
    def test_shared_backend_detected(self):
        # Same storage for multiple players reproduces the Windows session bug.
        shared=Player()
        for p in self.app.players.values(): p['mp']=shared
        self.app.audio('b')
        self.assertFalse(self.app.players['a']['audio_status']['confirmed'])
        self.assertFalse(self.app.players['c']['audio_status']['confirmed'])
        self.assertEqual([p['volume'] for p in self.app.players.values()],[20,37,12])
    def test_directsound_selected(self):
        from unittest.mock import Mock
        mp=Mock(); mp.audio_output_set.return_value=0
        self.app.configure_audio_output(mp)
        mp.audio_output_set.assert_called_once_with('directsound')
        mp.release.assert_not_called()
    def test_unavailable_backend(self):
        from unittest.mock import Mock
        mp=Mock(); mp.audio_output_set.return_value=-1
        with self.assertRaises(RuntimeError): self.app.configure_audio_output(mp)
        mp.release.assert_called_once()
if __name__=='__main__': unittest.main()
