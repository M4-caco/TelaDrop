import unittest,threading,time
from unittest.mock import Mock,patch
from prepared import Prepared
from sources import SourceError
import flowlink as f
from jobs import Jobs
class PreparedCache(unittest.TestCase):
    def setUp(self):self.now=0;self.cache=Prepared(ttl=10,limit=2,clock=lambda:self.now)
    def test_expiration(self):
        token=self.cache.add({'uri':'https://media/a','title':'A'})['prepared_id'];self.now=9;self.assertEqual(self.cache.get(token)['title'],'A');self.now=10
        with self.assertRaises(SourceError):self.cache.get(token)
    def test_bound_and_consume(self):
        a=self.cache.add({'uri':'https://a'})['prepared_id'];b=self.cache.add({'uri':'https://b'})['prepared_id'];c=self.cache.add({'uri':'https://c'})['prepared_id']
        with self.assertRaises(SourceError):self.cache.get(a)
        self.cache.consume(b)
        with self.assertRaises(SourceError):self.cache.get(b)
        self.assertEqual(self.cache.get(c)['uri'],'https://c')
    def test_public_result_omits_media_url(self):
        result=self.cache.add({'uri':'https://media/a?token=private','headers':{'referer':'private'},'title':'A'})
        self.assertEqual(set(result),{'prepared_id','title','expires_in'});self.assertNotIn('private',str(result))
    def test_background_preparation_creates_no_player(self):
        a=f.App.__new__(f.App);a.jobs=Jobs();self.addCleanup(a.jobs.close);a.prepared=self.cache;a.call=lambda fn:fn();a.open_source=Mock()
        with patch('flowlink.resolve_isolated',return_value={'backend':'web','uri':'https://youtu.be/M7lc1UVf-VE','title':'A'}):
            result=a.submit_link({'uri':'https://youtu.be/M7lc1UVf-VE'},prepare=True);deadline=time.monotonic()+2
            while time.monotonic()<deadline:
                job=a.jobs.get(result['job_id'])
                if job['status']=='done':break
                time.sleep(.01)
        a.open_source.assert_not_called();self.assertEqual(job['message'],'Pronto para arrastar');self.assertIn('prepared_id',job);self.assertNotIn('player_id',job)
    def app(self):
        a=f.App.__new__(f.App);a.prepared=self.cache;a.last=None;a.open_source=Mock(return_value='player');return a
    def test_release_opens_once_in_explicit_region(self):
        a=self.app();token=self.cache.add({'backend':'web','uri':'https://a','title':'A'})['prepared_id'];self.assertEqual(a.command({'action':'play_prepared','prepared_id':token,'monitor':'display2','area':'1'}),{'id':'player'});a.open_source.assert_called_once_with({'backend':'web','uri':'https://a','title':'A'},'display2','1')
        with self.assertRaises(SourceError):a.command({'action':'play_prepared','prepared_id':token})
    def test_failed_destination_does_not_consume_source(self):
        a=self.app();token=self.cache.add({'uri':'https://a'})['prepared_id'];a.open_source.side_effect=SourceError('Area ocupada')
        with self.assertRaises(SourceError):a.command({'action':'play_prepared','prepared_id':token,'monitor':'display','area':'0'})
        self.assertEqual(self.cache.get(token)['uri'],'https://a')
    def test_explicit_replace_passes_new_source(self):
        a=self.app();token=self.cache.add({'backend':'web','uri':'https://youtu.be/abcdefghijk','media_id':'abcdefghijk'})['prepared_id']
        a.command({'action':'play_prepared','prepared_id':token,'monitor':'display2','area':'1','replace_id':'old'})
        self.assertEqual(a.open_source.call_args.kwargs,{'replace_id':'old'})
        self.assertEqual(a.open_source.call_args.args[0]['media_id'],'abcdefghijk')
if __name__=='__main__':unittest.main()
