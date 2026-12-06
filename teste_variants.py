import unittest
from unittest.mock import Mock
from types import SimpleNamespace
from teladrop import App
from variants import from_dlna, from_extractor

A='https://media.example/a'
B='https://media.example/b'
C='https://media.example/c'
class Variants(unittest.TestCase):
    def test_dlna_item_scope_and_mirrors(self):
        xml=f'<d xmlns="urn:test"><item><res resolution="1920x1080">{A}</res><res resolution="1920x1080">{B}</res><res>file:///bad</res></item><item><res>{C}</res></item></d>'
        rows=from_dlna(A,xml)
        self.assertEqual([r['label'] for r in rows],['1080p · Fonte 1','1080p · Fonte 2'])
        self.assertEqual([r['uri'] for r in rows],[A,B])
        self.assertEqual(from_dlna(C,xml),[])
        self.assertEqual(from_dlna(A,'<bad'),[])
    def test_extractor_filters_and_public_state(self):
        fmt=dict(url=B,height=720,vcodec='h264',acodec='aac',http_headers={'Referer':A,'Cookie':'private'})
        rows=from_extractor(dict(url=A,height=1080,formats=[fmt,dict(fmt,url=C,has_drm=True),dict(fmt,url=C,acodec='none')]))
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[1]['headers'],{'referer':A})
        app=App.__new__(App)
        public=app.quality_state(dict(variants=rows,uri=A))
        self.assertEqual(public['quality'],'source-0')
        self.assertNotIn('http',str(public))
    def test_switch_restores_position_and_pause(self):
        mp=Mock();media=Mock();app=App.__new__(App)
        app.vlc=SimpleNamespace(State=SimpleNamespace(Error=1,Ended=2,Playing=3))
        import time
        p=dict(mp=mp,switch_from=(media,A,45000,True,time.monotonic()))
        mp.get_state.return_value=3
        app.update_variant(p)
        mp.set_time.assert_called_once_with(45000)
        mp.set_pause.assert_called_once_with(1)
        media.release.assert_called_once()
    def test_broken_source_restores_old_media(self):
        mp,old,new=Mock(),Mock(),Mock();app=App.__new__(App)
        app.vlc=SimpleNamespace(State=SimpleNamespace(Error=1,Ended=2,Playing=3))
        mp.get_state.return_value=1;mp.is_playing.return_value=False
        p=dict(mp=mp,media=new,switch_from=(old,A,4000,False,0))
        app.update_variant(p)
        self.assertEqual(p['active_uri'],A)
        mp.set_media.assert_called_once_with(old)
        new.release.assert_called_once()
