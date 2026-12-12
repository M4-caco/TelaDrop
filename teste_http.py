import os,tempfile,threading,unittest,json,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import Mock,patch
_tmp=tempfile.TemporaryDirectory();os.environ['LOCALAPPDATA']=_tmp.name
import teladrop as f
from jobs import Jobs

class HTTP(unittest.TestCase):
    def setUp(self):
        self.a=f.App.__new__(f.App);self.a.jobs=Jobs();self.a.call=lambda fn:fn();self.a.web_tickets={'test-ticket':{'platform':'youtube','media_id':'M7lc1UVf-VE'}};self.a.upload_dir=Path(_tmp.name)/'uploads';self.a.open_source=Mock(return_value='new-player')
        self.a.prepared=f.Prepared();self.a.pairing=f.Pairing();self.a.players={};self.a.last=None
        f.app=self.a
        self.server=f.http.server.ThreadingHTTPServer(('127.0.0.1',0),f.Handler);self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start();self.base='http://127.0.0.1:'+str(self.server.server_port)
    def tearDown(self):self.server.shutdown();self.server.server_close();self.thread.join();self.a.jobs.close()
    def request(self,path,data=None,token=True,headers=None):
        h={'X-TelaDrop-Token':f.cfg['token']} if token else {};h.update(headers or {})
        return urllib.request.urlopen(urllib.request.Request(self.base+path,data=data,headers=h),timeout=5)
    def test_auth(self):
        for path,data in [('/control-ui',None),('/api/state',None),('/api/command',b'{}'),('/api/upload',b'x')]:
            with self.assertRaises(urllib.error.HTTPError) as c:self.request(path,data,token=False)
            self.assertEqual(c.exception.code,403)
    def test_control_headers_and_token_not_in_html(self):
        r=self.request('/control-ui');page=r.read().decode();self.assertIn('TelaDrop',page);self.assertNotIn('id="media-url"',page);self.assertNotIn('id="media-file"',page);self.assertEqual(r.headers['Cache-Control'],'no-store');self.assertEqual(r.headers['Referrer-Policy'],'strict-origin');self.assertNotIn(f.cfg['token'],page)
    def test_bad_command(self):
        for body in (b'null',b'[]',b'{}',b'{'):
            with self.assertRaises(urllib.error.HTTPError) as c:self.request('/api/command',body)
            self.assertEqual(c.exception.code,400)
    def test_open_async(self):
        self.a.call=lambda fn:fn()
        with patch('teladrop.resolve_isolated',return_value={'backend':'web'}):
            r=self.request('/api/command',json.dumps({'action':'open','uri':'https://youtu.be/M7lc1UVf-VE'}).encode());self.assertEqual(r.status,202);self.assertIn('job_id',json.load(r))
    def test_invalid_open(self):
        with self.assertRaises(urllib.error.HTTPError):self.request('/api/command',b'{"action":"open","uri":"file:///secret"}')
        self.a.open_source.assert_not_called()
    def test_upload_streams_to_safe_location(self):
        result=json.load(self.request('/api/upload',b'media-bytes',headers={'X-File-Name':'..%2Fmovie.mp4'}));self.assertEqual(result['id'],'new-player')
        s=self.a.open_source.call_args.args[0];self.assertEqual(Path(s['uri']).read_bytes(),b'media-bytes');self.assertEqual(Path(s['uri']).parent,self.a.upload_dir)
    def test_failed_open_upload_removed(self):
        self.a.open_source.side_effect=ValueError('no space')
        before=set(self.a.upload_dir.glob('*'))
        with self.assertRaises(urllib.error.HTTPError):self.request('/api/upload',b'x',headers={'X-File-Name':'a.mp4'})
        self.assertEqual(set(self.a.upload_dir.glob('*')),before)
    def test_web_ticket(self):
        with self.assertRaises(urllib.error.HTTPError):self.request('/web-player?t=bad',token=False)
        text=self.request('/web-player?t=test-ticket',token=False).read().decode();self.assertIn('M7lc1UVf-VE',text);self.assertNotIn(f.cfg['token'],text)
    def test_web_payload_escaped(self):
        self.a.web_tickets['unsafe']={'platform':'youtube','media_id':'</script><img onerror=alert(1)>'}
        text=self.request('/web-player?t=unsafe',token=False).read().decode();self.assertNotIn('</script><img',text)

    def test_reload_cookie_does_not_authorize_api(self):
        r=self.request('/control-ui');cookie=r.headers['Set-Cookie'].split(';')[0]
        self.assertEqual(self.request('/control-ui',token=False,headers={'Cookie':cookie}).status,200)
        with self.assertRaises(urllib.error.HTTPError) as c:self.request('/api/command',b'{}',token=False,headers={'Cookie':cookie})
        self.assertEqual(c.exception.code,403)
    def test_non_ascii_token_is_rejected(self):
        with self.assertRaises(urllib.error.HTTPError) as c:self.request('/api/state',token=False,headers={'X-TelaDrop-Token':'\xe9'})
        self.assertEqual(c.exception.code,403)

    def test_mirroring_removed(self):
        for token in (True,False):
            for path,body in [('/capture-ui',None),('/api/mirror',b'{"action":"start"}')]:
                with self.assertRaises(urllib.error.HTTPError) as c:self.request(path,body,token=token)
                self.assertEqual(c.exception.code,410)
        self.a.open_source.assert_not_called()
    def test_old_mirror_ticket_refused(self):
        self.a.web_tickets['old']={'platform':'mirror','session':'old'}
        with self.assertRaises(urllib.error.HTTPError) as c:self.request('/web-player?t=old',token=False)
        self.assertEqual(c.exception.code,403)

    def test_prepare_http_never_opens_player(self):
        import time
        with patch('teladrop.resolve_isolated',return_value={'backend':'web','uri':'https://youtu.be/M7lc1UVf-VE','title':'Video'}):
            response=self.request('/api/command',b'{"action":"prepare","uri":"https://youtu.be/M7lc1UVf-VE"}');self.assertEqual(response.status,202);jid=json.load(response)['job_id'];deadline=time.monotonic()+3
            while time.monotonic()<deadline:
                job=json.load(self.request('/api/job?id='+jid))
                if job['status']=='done':break
                time.sleep(.01)
        self.a.open_source.assert_not_called();self.assertIn('prepared_id',job)
        result=json.load(self.request('/api/command',json.dumps({'action':'play_prepared','prepared_id':job['prepared_id'],'monitor':'h','area':'0'}).encode()));self.assertEqual(result,{'id':'new-player'});self.a.open_source.assert_called_once()
    def test_job_status_requires_auth(self):
        with self.assertRaises(urllib.error.HTTPError) as c:self.request('/api/job?id=anything',token=False)
        self.assertEqual(c.exception.code,403)

    def test_pairing_requires_token_and_persists(self):
        payload=b'{"device_id":"phone_device_1234567","name":"Redmi"}'
        with self.assertRaises(urllib.error.HTTPError) as c:self.request('/api/pair',payload,token=False)
        self.assertEqual(c.exception.code,403);self.assertFalse(self.a.pairing.snapshot()['paired'])
        self.assertTrue(json.load(self.request('/api/pair',payload))['paired']);self.assertTrue(self.a.pairing.snapshot()['phone_online'])
    def test_desktop_first_run_page(self):
        page=self.request('/desktop').read().decode();self.assertIn('id="screens"',page);self.assertIn('pair-qr',page);self.assertIn('Baixar o app Android',page)
        phone=self.request('/control-ui').read().decode();self.assertIn('id="onboarding"',phone)
    def test_desktop_files_are_protected_and_confined(self):
        self.assertIn('LiquidGlass',self.request('/ui/liquid-glass.js').read().decode())
        for bad in ('/ui/desktop.html','/ui/..%2Fteladrop.py','/ui/missing.js'):
            with self.assertRaises(urllib.error.HTTPError) as c:self.request(bad)
            self.assertEqual(c.exception.code,404)
        with self.assertRaises(urllib.error.HTTPError) as c:self.request('/ui/desktop.js',token=False)
        self.assertEqual(c.exception.code,403)
    def test_qr_is_protected_and_contains_png(self):
        with self.assertRaises(urllib.error.HTTPError):self.request('/api/pair/qr',token=False)
        with patch('teladrop.dlna.ip_for',return_value='192.168.1.10'):
            r=self.request('/api/pair/qr');self.assertEqual(r.headers['Content-Type'],'image/png');self.assertTrue(r.read().startswith(b'\x89PNG'))
    def test_apk_download_is_protected(self):
        with self.assertRaises(urllib.error.HTTPError) as c:self.request('/download/android',token=False)
        self.assertEqual(c.exception.code,403)

if __name__=='__main__':unittest.main()
