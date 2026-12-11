import hashlib,io,json,tempfile,unittest
from pathlib import Path
import updater as u

class Updater(unittest.TestCase):
    def serve(self,files):
        def opener(request,timeout):
            # Cloudflare blocks Python's default agent; every request must name the app.
            assert request.get_header('User-agent','').startswith('TelaDrop'),request.headers
            return io.BytesIO(files[request.full_url.rsplit('/',1)[-1]])
        return opener
    def manifest(self,data,version='0.7.0-beta.9',sha=None):
        return json.dumps({'version':version,'installer':{'name':'TelaDrop-Setup.exe','size':len(data),'sha256':sha or hashlib.sha256(data).hexdigest(),'parts':['p1','p2']}}).encode()
    def test_order(self):
        self.assertLess(u.version_key('0.7.0-beta.3'),u.version_key('0.7.0-beta.10'))
        self.assertLess(u.version_key('0.7.0-beta.10'),u.version_key('0.7.0'))
        self.assertLess(u.version_key('0.7.0'),u.version_key('0.7.1-beta.1'))
    def test_joins_and_verifies_parts(self):
        data=b'MZ'+b'x'*100;files={'manifest.json':self.manifest(data),'p1':data[:50],'p2':data[50:]}
        with tempfile.TemporaryDirectory() as d:
            path=u.download('0.7.0-beta.4',base='https://h/',opener=self.serve(files),directory=d)
            self.assertEqual(Path(path).read_bytes(),data)
    def test_up_to_date_and_corrupt(self):
        data=b'MZ123';files={'manifest.json':self.manifest(data,'0.7.0-beta.4'),'p1':b'MZ1','p2':b'23'}
        self.assertIsNone(u.download('0.7.0-beta.4',base='https://h/',opener=self.serve(files)))
        files['manifest.json']=self.manifest(data,sha='0'*64)
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):u.download('0.7.0-beta.4',base='https://h/',opener=self.serve(files),directory=d)
            self.assertEqual(list(Path(d).iterdir()),[])



class VersionsInSync(unittest.TestCase):
    def test_pc_announces_the_apk_it_ships(self):
        import re,teladrop
        manifest=Path(__file__).with_name('android').joinpath('app/src/main/AndroidManifest.xml').read_text()
        self.assertEqual(int(re.search(r'versionCode="(\d+)"',manifest).group(1)),teladrop.ANDROID_VERSION_CODE)
if __name__=='__main__':unittest.main()
