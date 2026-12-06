import unittest
from unittest.mock import Mock,patch
from web_backend import WebPlayer
import teste_audio as audio_fixtures
import flowlink as f
class WebAudio(unittest.TestCase):
    def test_audio_ack_needed(self):
        p=WebPlayer.__new__(WebPlayer);p.status={'volume':20,'muted':False,'audioSerial':0};p.desired_audio={'volume':20,'mute':False};p.audio_serial=0;p.sent_audio=dict(p.desired_audio);p.send=Mock();p.update=Mock();p.process=Mock();p.process.is_alive.return_value=True
        p.audio_set_volume(0);self.assertEqual(p.audio_serial,1);self.assertFalse(p.silence_confirmed())
        p.status.update(volume=0,muted=False,audioSerial=0);self.assertFalse(p.silence_confirmed())
        p.status['audioSerial']=1;self.assertTrue(p.silence_confirmed());p.audio_set_volume(0);self.assertEqual(p.audio_serial,1)
    def test_select_vlc_waits_for_web_silence(self):
        fixture=audio_fixtures.TestAudio();fixture.setUp();a=fixture.app
        web=Mock(spec=WebPlayer);web.audio_get_volume.return_value=20;web.audio_get_mute.return_value=0;web.silence_confirmed.return_value=False
        a.players['a']['mp']=web;a.selected='b';a.sync_audio(force=True)
        self.assertEqual(a.players['b']['mp'].volume,0)
        web.silence_confirmed.return_value=True;web.audio_get_volume.return_value=0;a.sync_audio();self.assertEqual(a.players['b']['mp'].volume,37)
if __name__=='__main__':unittest.main()
