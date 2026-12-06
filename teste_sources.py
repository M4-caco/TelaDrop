import io,json,os,tempfile,unittest,threading,time,sys
from pathlib import Path
from unittest.mock import patch,MagicMock
import sources,uploads
from jobs import Jobs

class Sources(unittest.TestCase):
    def test_youtube_variants(self):
        for uri in ('https://youtu.be/M7lc1UVf-VE?t=1m2s','https://www.youtube.com/watch?v=M7lc1UVf-VE&t=62','https://m.youtube.com/shorts/M7lc1UVf-VE','https://youtube.com/live/M7lc1UVf-VE','https://www.youtube-nocookie.com/embed/M7lc1UVf-VE'):
            with self.subTest(uri=uri):
                s=sources.classify(uri);self.assertEqual(s['backend'],'web');self.assertEqual(s['media_id'],'M7lc1UVf-VE')
        self.assertEqual(sources.classify('https://youtu.be/M7lc1UVf-VE?t=1h2m3s')['start'],3723)
    def test_no_playlist_or_invalid_video(self):
        for uri in ('https://youtube.com/playlist?list=123','https://youtu.be/nope','https://youtube.com/@canal'):
            with self.assertRaises(sources.SourceError):sources.classify(uri)
    def test_unsafe_urls(self):
        for uri in ('file:///C:/secret','javascript:alert(1)','vlc://quit','ftp://a/b','https://user:pw@example.org/a','https://a:999999/v','http://a:/v','http://a/\nfoo','http://a/ b','',None):
            with self.subTest(uri=uri),self.assertRaises(sources.SourceError):sources.classify(uri)
    def test_host_spoofing(self):
        s=sources.classify('https://youtube.com.attacker.invalid/watch?v=M7lc1UVf-VE');self.assertEqual(s['backend'],'extract')
    def test_twitch(self):
        self.assertEqual(sources.classify('https://twitch.tv/Some_Channel')['channel'],'some_channel')
        self.assertEqual(sources.classify('https://www.twitch.tv/videos/12345')['video'],'v12345')
        self.assertEqual(sources.classify('https://twitch.tv/x/clip/abc')['backend'],'extract')
    def test_direct_link_and_private_lan(self):
        self.assertEqual(sources.classify('http://192.168.1.9:123/a.m3u8?key=secret')['backend'],'vlc')
        self.assertEqual(sources.classify('http://192.168.1.9:123/play?id=x','direct')['backend'],'vlc')
    def test_resolver_no_download_or_credentials(self):
        fake=MagicMock();fake.YoutubeDL.return_value.__enter__.return_value.extract_info.return_value={'url':'https://media.invalid/live.m3u8','title':'Teste','http_headers':{'User-Agent':'Good','Authorization':'Secret','Referer':'https://kick.com/test','Bad':'x'}}
        with patch.dict(sys.modules,{'yt_dlp':fake}):result=sources.resolve('https://kick.com/test')
        self.assertEqual(result['backend'],'vlc');self.assertNotIn('Authorization',result['headers']);self.assertEqual(result['headers']['user-agent'],'Good')
        opts=fake.YoutubeDL.call_args.args[0];self.assertTrue(opts['skip_download']);self.assertTrue(opts['noplaylist']);self.assertFalse(opts['cachedir']);self.assertNotIn('cookiefile',opts)
        fake.YoutubeDL.return_value.__enter__.return_value.extract_info.assert_called_once_with('https://kick.com/test',download=False)
    def test_extractor_failure_redacted(self):
        fake=MagicMock();fake.YoutubeDL.return_value.__enter__.return_value.extract_info.side_effect=RuntimeError('secret url token')
        with patch.dict(sys.modules,{'yt_dlp':fake}),self.assertRaises(sources.SourceError) as c:sources.resolve('https://kick.com/test')
        self.assertNotIn('secret',str(c.exception))
    def test_drm_or_playlist_rejected(self):
        for info in ({'has_drm':True},{'_type':'playlist'},{'requested_formats':[{},{}]}):
            fake=MagicMock();fake.YoutubeDL.return_value.__enter__.return_value.extract_info.return_value=info
            with patch.dict(sys.modules,{'yt_dlp':fake}),self.assertRaises(sources.SourceError):sources.resolve('https://kick.com/test')
    def test_resolve_timeout(self):
        import subprocess
        with patch('subprocess.run',side_effect=subprocess.TimeoutExpired('resolver',65)),self.assertRaises(sources.SourceError):sources.resolve_isolated('https://kick.com/test')

class Uploads(unittest.TestCase):
    def setUp(self):self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
    def test_file_stream_and_name(self):
        s=uploads.receive(io.BytesIO(b'123456'),6,'../../secret/video.mp4',self.temp.name)
        p=Path(s['uri']);self.assertEqual(p.parent,Path(self.temp.name));self.assertEqual(p.read_bytes(),b'123456');self.assertEqual(s['title'],'video.mp4');self.assertTrue(s['temporary'])
    def test_interrupted_cleanup(self):
        with self.assertRaises(sources.SourceError):uploads.receive(io.BytesIO(b'12'),6,'video.mp4',self.temp.name)
        self.assertEqual(list(Path(self.temp.name).iterdir()),[])
    def test_bounds_and_types(self):
        for name,n in [('shell.exe',1),('video.mp4',0),('video.mp4',uploads.MAX_UPLOAD+1),('a.mp4\r\nX:',1)]:
            with self.assertRaises(sources.SourceError):uploads.receive(io.BytesIO(b''),n,name,self.temp.name)
    def test_low_disk(self):
        with patch('shutil.disk_usage',return_value=type('D',(),{'free':0})()),self.assertRaises(sources.SourceError):uploads.receive(io.BytesIO(b'123'),3,'a.mp4',self.temp.name)

class Background(unittest.TestCase):
    def setUp(self):self.jobs=Jobs();self.addCleanup(self.jobs.close)
    def wait_done(self,jid):
        deadline=time.monotonic()+3
        while time.monotonic()<deadline:
            j=next(j for j in self.jobs.snapshot() if j['id']==jid)
            if j['status'] in ('done','error','cancelled'):return j
            time.sleep(.01)
        self.fail('job timed out')
    def test_complete(self):
        job=self.jobs.submit(lambda:{'ok':True},lambda source,cancelled:'abc');j=self.wait_done(job['job_id']);self.assertEqual(j['player_id'],'abc')
    def test_cancel_before_commit(self):
        event=threading.Event();called=[]
        jid=self.jobs.submit(lambda:event.wait(2),lambda *args:called.append(1))['job_id'];self.jobs.cancel(jid);event.set();self.assertEqual(self.wait_done(jid)['status'],'cancelled');self.assertEqual(called,[])
    def test_limit(self):
        gate=threading.Event();self.addCleanup(gate.set)
        for _ in range(8):self.jobs.submit(lambda:gate.wait(1),lambda *args:None)
        with self.assertRaises(sources.SourceError):self.jobs.submit(lambda:None,lambda *args:None)
        gate.set()
    def test_redact_unexpected_error(self):
        def work():raise RuntimeError('private signed URL')
        jid=self.jobs.submit(work,lambda *args:None)['job_id'];self.assertNotIn('private',self.wait_done(jid)['message'])
if __name__=='__main__':unittest.main()
