"""Behavioral regression checks for the Windows menu and player controls."""
import os
import time
import unittest
from unittest.mock import Mock, patch

import flowlink as f
from desktop_keys import DesktopKeys
from player_state import seek_player, is_live, controls_state
from web_backend import WebPlayer


class LaggingPlayer:
    """A media engine that has not yet acknowledged earlier seeks."""
    def __init__(self):
        self.position=50000;self.targets=[];self.duration=120000
    def is_seekable(self):return True
    def get_time(self):return self.position
    def get_length(self):return self.duration
    def set_time(self,value):self.targets.append(value)
    def is_playing(self):return True


class PlayerControls(unittest.TestCase):
    def setUp(self):
        self.mp=LaggingPlayer()
        self.p=dict(id='v',mp=self.mp,rate=1,volume=20,backend='vlc')

    def test_three_quick_forward_clicks_seek_thirty_seconds_despite_stale_engine_time(self):
        for now in (1,1.1,1.2):seek_player(self.p,10,True,now)
        self.assertEqual(self.mp.targets,[60000,70000,80000])
        self.assertEqual(controls_state(self.p,{},now=1.3)['jump_total'],30)
        self.assertEqual(controls_state(self.p,{},now=3)['jump_total'],0)

    def test_direction_change_resets_feedback_but_keeps_pending_seek(self):
        seek_player(self.p,-10,True,1)
        seek_player(self.p,-10,True,1.1)
        seek_player(self.p,10,True,1.2)
        self.assertEqual(self.mp.targets,[40000,30000,40000])
        self.assertEqual(self.p['jump_total'],10)

    def test_separate_burst_uses_current_playback_position(self):
        seek_player(self.p,10,True,1)
        self.mp.position=90000
        seek_player(self.p,10,True,3)
        self.assertEqual(self.mp.targets,[60000,100000])
        self.assertEqual(self.p['jump_total'],10)

    def test_timeline_and_jumps_are_bounded(self):
        seek_player(self.p,-500,True,1)
        seek_player(self.p,500,True,1.1)
        self.assertEqual(self.mp.targets,[0,119999])
        seek_player(self.p,30,False,2)
        self.assertEqual(self.mp.targets[-1],30000)
        self.assertEqual(self.p['jump_total'],0)

    def test_unknown_duration_and_unseekable_file_are_never_called_live(self):
        self.mp.duration=0
        self.assertFalse(is_live(self.p))
        self.p['is_live']=True
        self.assertTrue(is_live(self.p))
        self.mp.status={'is_live':False}
        self.p['backend']='web'
        self.assertFalse(is_live(self.p))
        self.mp.status['is_live']=True
        self.assertTrue(is_live(self.p))

    def test_native_rate_and_saved_audio_are_preserved_across_pause(self):
        a=f.App.__new__(f.App);mp=Mock();mp.is_seekable.return_value=True;mp.set_rate.return_value=0
        p=dict(id='v',mp=mp,backend='vlc',rate=1,volume=37,last_seek=0)
        a.players={'v':p};a.last=a.selected='v';a.audio=Mock()
        a.command(dict(action='rate',id='v',value=1.5))
        self.assertTrue(p['native_rate']);self.assertEqual(p['rate'],1.5)
        a.command(dict(action='pause',id='v'));a.command(dict(action='play',id='v'))
        self.assertEqual(p['rate'],1.5);self.assertEqual(p['volume'],37)
        self.assertEqual(a.audio_target(p),(37,False))


class Presentation(unittest.TestCase):
    def setUp(self):
        self.app=f.App.__new__(f.App)
        self.app.players={'a':{'id':'a'}};self.app.presentation=False;self.app.last='a'
        self.app.desktop_process=Mock();self.app.desktop_process.is_alive.return_value=True
        self.app.desktop_focus=Mock();self.app.desktop_watch=Mock()

    def test_f11_roundtrip_does_not_restart_or_remove_players(self):
        self.assertEqual(self.app.command({'action':'toggle_presentation'}),{'presentation':True})
        self.app.desktop_watch.set.assert_called_once()
        self.assertEqual(self.app.command({'action':'toggle_presentation'}),{'presentation':False})
        self.app.desktop_focus.set.assert_called_once()
        self.assertEqual(list(self.app.players),['a'])

    def test_f11_without_video_keeps_menu_available(self):
        self.app.players={}
        self.assertEqual(self.app.toggle_presentation(),{'presentation':False})
        self.app.desktop_focus.set.assert_called_once()
        self.app.desktop_watch.set.assert_not_called()

    def test_f11_only_triggers_on_key_edge_and_for_our_process(self):
        keys=DesktopKeys();keys.user32=Mock()
        keys.user32.GetAsyncKeyState.return_value=0x8000
        foreground=[os.getpid()]
        def pid(handle,pointer):pointer._obj.value=foreground[0]
        keys.user32.GetWindowThreadProcessId.side_effect=pid
        self.assertTrue(keys.pressed([]));self.assertFalse(keys.pressed([]))
        keys.user32.GetAsyncKeyState.return_value=0;self.assertFalse(keys.pressed([]))
        foreground[0]=987654;keys.user32.GetAsyncKeyState.return_value=0x8000
        self.assertFalse(keys.pressed([]))

    def test_web_ui_events_do_not_pollute_media_state(self):
        mp=WebPlayer.__new__(WebPlayer);mp.closed=False;mp.status={'ready':True};mp.events=[]
        mp.pipe=Mock();mp.pipe.poll.side_effect=[True,True,False]
        mp.pipe.recv.side_effect=[{'ui_command':{'action':'jump','value':10}},{'playing':True}]
        mp.process=Mock();mp.process.is_alive.return_value=True
        mp.update()
        self.assertEqual(mp.events,[{'action':'jump','value':10}])
        self.assertEqual(mp.status,{'ready':True,'playing':True})


if __name__=='__main__':unittest.main()
