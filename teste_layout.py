"""Simulacao de posicionamento, troca e reutilizacao de receptor sem Windows/VLC."""
import tempfile,os,unittest,threading,urllib.request,urllib.error
from unittest.mock import Mock,patch
_tmp=tempfile.TemporaryDirectory(); os.environ['LOCALAPPDATA']=_tmp.name
import flowlink as f
class Layout(unittest.TestCase):
    def setUp(self):
        f.cfg['screens']={}; f.cfg['auto_takeover']=True
        self.a=f.App.__new__(f.App); self.a.ms=[dict(id='h',rect=(0,0,2560,1440),primary=True),dict(id='v',rect=(2560,0,1080,1920),primary=False)]
        self.a.players={}; self.a.default=None; self.a.main_area=None; self.a.osd_pid=None; self.a.last=None; self.a.selected=None; self.a.slots={1:dict(uri='',pid=None)}
        self.a.geometry=Mock(); self.a.hide_preview=Mock(); self.a.show_audio_osd=Mock(); self.a.show_preview=Mock(); self.a.audio=Mock(side_effect=lambda pid,feedback=False:setattr(self.a,'selected',pid))
    def add(self,i,mid,area):
        p=dict(id=i,monitor=mid,area=area,win=object(),mp=Mock(),volume=20,uri='https://example.org/'+i,independent=True,source_slot=None); self.a.players[i]=p; return p
    def test_grid_order_and_full(self):
        self.assertEqual(self.a.free_destination(),('h','0'))
        for i in range(4): self.assertEqual(self.a.free_destination(),('h',str(i))); self.add(str(i),'h',str(i))
        self.assertEqual(self.a.free_destination(),('v','0')); self.add('4','v','0'); self.assertEqual(self.a.free_destination(),('v','1')); self.add('5','v','1')
        with self.assertRaisesRegex(ValueError,'ocupadas'): self.a.free_destination()
    def test_full_occupancy(self):
        self.add('a','h','full'); self.assertEqual(self.a.free_destination(),('v','0'))
    def test_explicit_once(self):
        self.a.command(dict(action='default',monitor='v',area='full')); self.assertEqual(self.a.free_destination(),('v','full')); self.a.consume_destination('v','full'); self.assertEqual(self.a.free_destination(),('h','0'))
    def test_occupied_preference_skipped(self):
        self.a.default=('h','full'); self.add('a','h','0'); self.assertEqual(self.a.free_destination(),('h','1'))
    def test_main_swap(self):
        a=self.add('a','h','0'); b=self.add('b','v','1'); a['volume']=20; b['volume']=35
        self.a.set_main_area('h','0'); self.a.select_video('b'); self.assertEqual((b['monitor'],b['area']),('h','0')); self.assertEqual((a['monitor'],a['area']),('v','1')); self.assertEqual(self.a.selected,'b'); self.assertEqual((a['volume'],b['volume']),(20,35)); a['mp'].assert_not_called(); b['mp'].assert_not_called()
        self.a.select_video('a'); self.assertEqual((a['monitor'],a['area']),('h','0'))
    def test_main_empty(self):
        p=self.add('a','v','0'); self.a.set_main_area('h','full'); self.a.select_video('a'); self.assertEqual((p['monitor'],p['area']),('h','full'))
    def test_disable(self):
        p=self.add('a','v','0'); self.a.set_main_area('h','0'); self.a.set_main_area(); self.a.select_video('a'); self.assertEqual((p['monitor'],p['area']),('v','0')); self.assertIsNone(f.cfg['main_area'])
    def test_no_overlap(self):
        self.add('a','h','0'); self.add('b','h','1'); p=self.add('c','v','0')
        with self.assertRaises(ValueError): self.a.move('c','h','full')
        self.assertEqual(p['monitor'],'v'); self.a.geometry.assert_not_called()
    def test_single_slot_reuse(self):
        def launch(uri,mid,area):
            p=self.add(str(len(self.a.players)),mid,area); p.update(uri=uri,independent=False); p['mp'].is_playing.return_value=True; return p['id']
        self.a.launch=launch
        for i in range(3):
            self.a.slots[1].update(uri='https://example.org/'+str(i),released=False); self.a.dlna_play(1); self.a.check_auto_takeover(i*3); self.a.check_auto_takeover(i*3+1.1); self.assertIsNone(self.a.slots[1]['pid']); self.a.dlna_play(1)
        self.assertEqual(len(self.a.players),3); self.assertEqual([p['area'] for p in self.a.players.values()],['0','1','2']); self.assertTrue(all(p['independent'] for p in self.a.players.values()))
    def test_http_only_one_receiver(self):
        server=f.http.server.ThreadingHTTPServer(('127.0.0.1',0),f.Handler); t=threading.Thread(target=server.serve_forever,daemon=True); t.start(); base='http://127.0.0.1:'+str(server.server_port)
        try:
            self.assertIn(b'<friendlyName>MultiClean</friendlyName>',urllib.request.urlopen(base+'/description.xml').read())
            for n in (2,3):
                with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(base+f'/slot{n}/description.xml')
                self.assertEqual(e.exception.code,404)
        finally: server.shutdown(); server.server_close(); t.join()
if __name__=='__main__':unittest.main()
