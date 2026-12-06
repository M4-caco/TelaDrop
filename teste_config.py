import tempfile,unittest,json
from pathlib import Path
from unittest.mock import patch
import flowlink as f
class Config(unittest.TestCase):
    def setUp(self):self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.path=Path(self.temp.name)/'settings.json'
    def test_recover_previous_configuration(self):
        self.path.write_text('invalid');self.path.with_suffix('.json.bak').write_text(json.dumps({'token':'existing','main_area':['h','0']}))
        with patch.object(f,'CONFIG',self.path):self.assertEqual(f.load()['token'],'existing')
    def test_atomic_save_and_backup(self):
        self.path.write_text('{"previous": true}')
        with patch.object(f,'CONFIG',self.path):f.save()
        self.assertIn('token',json.loads(self.path.read_text()));self.assertEqual(json.loads(self.path.with_suffix('.json.bak').read_text()),{'previous':True});self.assertEqual(list(self.path.parent.glob('*.tmp')),[])
if __name__=='__main__':unittest.main()
