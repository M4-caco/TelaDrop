import unittest,sys
from unittest.mock import Mock,patch
import web_backend as web
import teladrop as f
import teste_layout as layout_fixtures
class Event:
    def __init__(self):self.handlers=[]
    def __iadd__(self,handler):self.handlers.append(handler);return self
    def emit(self):
        for h in self.handlers:h()
class Worker(unittest.TestCase):
    def test_commands_survive_page_startup(self):
        """An audio command arriving before WebView loaded must not be lost."""
        window=Mock();window.events=Mock();window.events.loaded=Event();window.events.shown=Event();window.events.closed=Event()
        calls=[]
        window.evaluate_js.side_effect=lambda code:calls.append(code) or {'ready':True}
        fake=Mock();fake.create_window.return_value=window;fake.start.side_effect=lambda fn,**kwargs:fn()
        pipe=Mock();pending=[('audio',{'volume':20,'mute':False,'serial':1}),('play',None)];pipe.poll.side_effect=lambda:bool(pending);pipe.recv.side_effect=lambda:pending.pop(0)
        ticks=[]
        def sleep(_):
            ticks.append(1)
            if len(ticks)==1:window.events.loaded.emit()
            else:window.events.closed.emit()
        with patch.dict(sys.modules,{'webview':fake}),patch.object(web.time,'sleep',side_effect=sleep):web.web_worker(pipe,'http://localhost/player',(0,0,640,360))
        self.assertEqual(sum('teladropCommand("audio"' in code for code in calls),1);self.assertTrue(any('teladropCommand("play"' in code for code in calls));pipe.close.assert_called_once()
    def test_web_source_shares_layout_and_is_independent(self):
        fixture=layout_fixtures.Layout();fixture.setUp();a=fixture.a;a.web_tickets={};a.jobs=Mock()
        source={'backend':'web','platform':'youtube','uri':'https://youtu.be/M7lc1UVf-VE','media_id':'M7lc1UVf-VE','title':'YouTube'}
        with patch('importlib.util.find_spec',return_value=object()),patch.object(f,'WebPlayer') as factory:
            pid=a.open_source(source)
            p=a.players[pid];self.assertEqual((p['monitor'],p['area'],p['volume']),('h','0',20));self.assertTrue(p['independent']);self.assertIsNone(p['source_slot'])
            ticket=p['web_ticket'];self.assertNotIn('token',a.web_tickets[ticket]);self.assertNotIn('uri',a.web_tickets[ticket]);self.assertEqual(a.web_tickets[ticket]['media_id'],'M7lc1UVf-VE')
            original=p['mp'];a.set_main_area('v','0');a.select_video(pid);self.assertIs(a.players[pid]['mp'],original);original.stop.assert_not_called();original.play.assert_not_called();self.assertEqual((p['monitor'],p['area']),('v','0'))
if __name__=='__main__':unittest.main()
