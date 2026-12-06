from unittest import TestCase
from unittest.mock import Mock,patch
from desktop_controls import Hover
from flowlink import App,SourceError
class LocalControls(TestCase):
    def test_hover_reentry_and_hide(self):
        hover=Hover()
        self.assertTrue(hover.visible((1,2),True,False,0))
        self.assertFalse(hover.visible((1,2),True,False,3))
        self.assertTrue(hover.visible((1,2),True,True,4))
        self.assertFalse(hover.visible((1,2),False,False,5))
        self.assertTrue(hover.visible((1,2),True,False,6))
    @patch('flowlink.target_rect')
    def test_dlna_route_is_one_shot_and_peer_specific(self,_):
        app=App.__new__(App);app.ms=[];app.occupants=Mock(return_value=[])
        cmd=dict(action='youcine_destination',ticket='a'*36,monitor='v',area='1')
        app.route_youcine(cmd,'phone');other={};app.set_dlna_uri(other,'http://v/a','other')
        self.assertIsNone(other['route'])
        session={};app.set_dlna_uri(session,'http://v/b','phone')
        self.assertEqual(session['route']['area'],'1')
        app.set_dlna_uri(session,'http://v/c','phone')
        self.assertIsNone(session['route'])
        app.occupants.return_value=['taken']
        with self.assertRaises(SourceError):app.route_youcine(cmd,'phone')
    @patch('flowlink.target_rect')
    def test_automatic_receiver_plays_in_the_dropped_region(self,_):
        app=App.__new__(App);app.ms=[];app.players={}
        app.slots={1:{'pid':None,'uri':''}}
        app.occupants=Mock(return_value=[]);app.consume_destination=Mock()
        app.free_destination=Mock(side_effect=AssertionError('destination lost'))
        def launch(uri,mid,area):
            self.assertEqual((uri,mid,area),('http://media.example/movie','side','1'))
            app.players['new']={};return 'new'
        app.launch=launch
        app.route_youcine(dict(action='youcine_destination',monitor='side',area='1',ticket='b'*36),'phone')
        app.set_dlna_uri(app.slots[1],'http://media.example/movie','phone')
        app.dlna_play(1)
        self.assertEqual(app.players['new']['source_slot'],1)
        self.assertNotIn('route',app.slots[1])

class SingleController(TestCase):
    def test_second_open_signals_existing_controller(self):
        app=App.__new__(App)
        app.desktop_process=Mock()
        app.desktop_process.is_alive.return_value=True
        app.desktop_focus=Mock()
        app.show_desktop()
        app.desktop_focus.set.assert_called_once_with()
