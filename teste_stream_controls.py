import unittest
from unittest.mock import Mock,patch
import flowlink as f
class StreamControls(unittest.TestCase):
    def setUp(self):
        self.app=f.App.__new__(f.App)
        self.mp=Mock()
        self.mp.status={'qualities':[{'id':'720p','label':'720p'}],'quality':'720p'}
        self.app.last='v'
        self.app.players={'v':dict(mp=self.mp,backend='web',platform='twitch',uri='https://www.twitch.tv/test')}
    def command(self,action,value=None):
        return self.app.command(dict(action=action,id='v',value=value))
    def test_quality(self):
        self.command('quality','720p')
        self.mp.send.assert_called_once_with('quality','720p')
        with self.assertRaises(f.SourceError):self.command('quality','4k')
    def test_vlc_real_resolution_tracks(self):
        p=self.app.players['v'];p.update(backend='vlc',platform='dlna')
        self.mp.video_get_track_description.return_value=[(-1,b'Disable'),(1,b'720p'),(2,b'1080p')]
        self.mp.video_get_track.return_value=1
        self.mp.video_set_track.return_value=0
        self.assertEqual(self.app.quality_state(p)['quality'],'1')
        self.command('quality','2')
        self.mp.video_set_track.assert_called_once_with(2)
    def test_chrome_uses_public_canonical_url(self):
        with patch('shutil.which',return_value='chrome.exe'),patch('subprocess.Popen') as launch:
            self.command('twitch_chrome')
            launch.assert_called_once_with(['chrome.exe','https://www.twitch.tv/test'])
            self.mp.set_pause.assert_called_once_with(1)

class TwitchLogin(unittest.TestCase):
    def test_popup_dispatch(self):
        from types import SimpleNamespace
        from web_backend import twitch_popup_request
        for url,origin,gesture,allowed in [
            ('https://www.twitch.tv/login','https://player.twitch.tv',True,True),
            ('https://id.twitch.tv/oauth2/authorize','',True,True),
            ('about:blank','https://player.twitch.tv/',True,True),
            ('https://www.twitch.tv/login','',False,False),
            ('https://twitch.tv.example.org/login','',True,False),
            ('about:blank','https://example.org',True,False),
        ]:
            with self.subTest(url=url,gesture=gesture):
                args=SimpleNamespace(Uri=url,IsUserInitiated=gesture,OriginalSourceFrameInfo=SimpleNamespace(Source=origin),Handled=None)
                twitch_popup_request(None,args)
                self.assertEqual(args.Handled,not allowed)
