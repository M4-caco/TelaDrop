"""Browser integration checks; Windows devices and WebView2 need a Windows run.
Install playwright and its Chromium browser, then run python test_browser.py.
MULTICLEAN_CHROMIUM can point to an existing compatible browser executable.
"""
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock
from playwright.sync_api import sync_playwright
from player_state import seek_player
import flowlink as f
from jobs import Jobs
from prepared import Prepared
from teste_audio import Player


class Media(Player):
    def __init__(self):
        super().__init__();self.position=50000;self.duration=120000;self.playing=True
        self.targets=[];self.speed=1
    def is_playing(self):return self.playing
    def get_time(self):return self.position
    def get_length(self):return self.duration
    def is_seekable(self):return self.duration>0
    def set_time(self,value):self.targets.append(value);self.position=value
    def set_pause(self,value):self.playing=False
    def play(self):self.playing=True;return 0
    def get_state(self):return 'Playing' if self.playing else 'Paused'
    def set_rate(self,value):self.speed=value;return 0
    def stop(self):self.playing=False
    def release(self):pass
    def video_get_track_description(self):return []
    def video_take_snapshot(self,*args):return -1


YT_ADAPTER="""window.YT={Player:function(id,o){
 const element=document.createElement('video');element.src='/teste-1.mp4';element.autoplay=true;element.muted=true;element.loop=true;element.style.cssText='width:100%;height:100%;object-fit:cover';document.getElementById(id).append(element);
 this.v=0;this.m=true;this.t=o.playerVars.start||0;this.playing=2;
 this.setVolume=v=>this.v=v;this.getVolume=()=>this.v;this.mute=()=>this.m=true;this.unMute=()=>this.m=false;this.isMuted=()=>this.m;
 this.playVideo=()=>{this.playing=1;element.play()};this.pauseVideo=()=>{this.playing=2;element.pause()};this.getPlayerState=()=>this.playing;this.getCurrentTime=()=>this.t;this.getDuration=()=>120;this.seekTo=t=>this.t=t;
 this.getAvailablePlaybackRates=()=>[.5,1,1.5,2];this.setPlaybackRate=r=>{};this.getVideoData=()=>({isLive:false});setTimeout(()=>o.events.onReady(),0)
}};onYouTubeIframeAPIReady();"""
TWITCH_ADAPTER="""window.Twitch={Player:function(id,o){this.v=0;this.m=true;this.paused=false;this.t=50;this.events={};window.testTwitch=this;
this.setVolume=v=>this.v=v;this.getVolume=()=>this.v;this.setMuted=v=>this.m=v;this.getMuted=()=>this.m;
this.play=()=>this.paused=false;this.pause=()=>this.paused=true;this.isPaused=()=>this.paused;this.getCurrentTime=()=>this.t;this.getDuration=()=>o.channel?0:120;this.seek=t=>this.t=t;
this.quality='auto';this.getQualities=()=>['auto',{group:'720p60',name:'720p60'}];this.getQuality=()=>this.quality;this.setQuality=q=>this.quality=q;
this.addEventListener=(type,fn)=>{this.events[type]=fn;if(type==='ready'||type==='playing')setTimeout(fn,0)};
}};Object.assign(Twitch.Player,{READY:'ready',PLAYING:'playing',PAUSE:'pause',ENDED:'ended',PLAYBACK_BLOCKED:'blocked',OFFLINE:'offline'});"""


class Browser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw=sync_playwright().start()
        options=dict(headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required'])
        if os.environ.get('MULTICLEAN_CHROMIUM'):options['executable_path']=os.environ['MULTICLEAN_CHROMIUM']
        cls.browser=cls.pw.chromium.launch(**options)
    @classmethod
    def tearDownClass(cls):
        cls.browser.close();cls.pw.stop()
    def setUp(self):
        a=self.a=f.App.__new__(f.App);f.app=a
        a.players={};a.ms=[dict(id='h',rect=(0,0,3440,1440),primary=True),dict(id='v',rect=(3440,0,1080,1920),primary=False),dict(id='left',rect=(-1920,0,1920,1080),primary=False)]
        a.call=lambda fn:fn();a.jobs=Jobs();a.prepared=Prepared();a.web_tickets={};a.slots={1:dict(uri='',pid=None)};a.default=None;a.main_area=None;a.last=None;a.selected=None;a.notice=None;a.osd_pid=None
        a.vlc=Mock();a.hide_preview=Mock();a.show_preview=Mock();a.show_audio_osd=Mock();a.hide_audio_osd=Mock();a.geometry=Mock()
        a.presentation=False;a.desktop_process=Mock();a.desktop_process.is_alive.return_value=True;a.desktop_focus=Mock();a.desktop_watch=Mock()
        self.ip_patch=__import__('unittest.mock',fromlist=['patch']).patch('flowlink.dlna.ip_for',return_value='192.168.1.10');self.ip_patch.start()
        self.config=json.loads(json.dumps(f.cfg));f.cfg.update(screens={},display_profile={},exclusive=True,preview_color='#a879ff')
        self.server=f.http.server.ThreadingHTTPServer(('127.0.0.1',0),f.Handler);self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.base='http://localhost:'+str(self.server.server_port)
        self.context=self.browser.new_context(viewport={'width':1672,'height':941})
        self.context.set_default_timeout(8000)
        self.page=self.context.new_page();self.errors=[];self.page.on('pageerror',lambda err:self.errors.append(str(err)))
    def tearDown(self):
        self.context.close();self.server.shutdown();self.server.server_close();self.thread.join();self.a.jobs.close();self.ip_patch.stop();f.cfg.clear();f.cfg.update(self.config)
        self.assertEqual(self.errors,[])
    def add(self,pid='v1',mid='h',area='0'):
        self.a.players[pid]=dict(id=pid,monitor=mid,area=area,mp=Media(),media=Mock(),win=Mock(),uri='https://example.org/video.mp4',volume=20,rate=1,last_seek=0,source_slot=None,independent=True,backend='vlc',title='Vídeo <seguro>',platform='arquivo',audio_status=None)
        self.a.last=self.a.selected=pid
        return self.a.players[pid]
    def desktop(self):
        self.page.goto(self.base+'/desktop?token='+f.cfg['token'])
        self.page.wait_for_selector('#captured-videos')
        self.page.wait_for_function("document.querySelector('#msg').textContent.includes('PC conectado')")
    def web(self,platform='youtube',live=False):
        source=dict(platform=platform,media_id='M7lc1UVf-VE',start=50)
        if platform=='twitch':source.update(channel='test' if live else None,video=None if live else 'v123')
        self.a.web_tickets['test']=source
        self.page.route('**/teste-1.mp4',lambda r:r.fulfill(content_type='video/mp4',path=str(Path(__file__).with_name('teste-1.mp4'))))
        self.page.route('https://www.youtube.com/iframe_api',lambda r:r.fulfill(content_type='application/javascript',body=YT_ADAPTER))
        self.page.route('https://player.twitch.tv/js/embed/v1.js',lambda r:r.fulfill(content_type='application/javascript',body=TWITCH_ADAPTER))
        def bridge(payload):
            action=payload['action'];value=payload.get('value');p=self.a.players['v1']
            if action=='volume':self.a.command(dict(action='select',id='v1'))
            self.a.command(dict(action=action,id='v1',value=value))
            if action=='close':return {'queued':True}
            state=self.a.player_controls_state(p)
            return {'queued':True,'ui_state':state}
        self.page.expose_function('testBridge',bridge)
        self.page.add_init_script("window.pywebview={api:{command:(action,value)=>window.testBridge({action,value}).then(r=>{if(r.ui_state)flowlinkCommand('ui_state',r.ui_state);return r})}}")
        self.page.goto(self.base+'/web-player?t=test')
        self.page.wait_for_function('flowlinkState.ready')
    def test_responsive_menu_keeps_right_column_and_compact_centered_button(self):
        self.add();self.desktop()
        for width,height in [(1672,941),(1040,720),(740,540),(2560,1440)]:
            self.page.set_viewport_size(dict(width=width,height=height));self.page.wait_for_timeout(120)
            b=self.page.locator('#watch-button').bounding_box();m=self.page.locator('#map').bounding_box();v=self.page.locator('#captured-videos').bounding_box()
            self.assertGreaterEqual(v['x'],m['x']+m['width']-1)
            self.assertLess(b['width'],210);self.assertAlmostEqual(b['x']+b['width']/2,m['x']+m['width']/2,delta=2)
            self.assertGreaterEqual(b['y'],m['y']+m['height'])
            self.assertFalse(self.page.evaluate('document.documentElement.scrollWidth>innerWidth'))
        self.assertEqual(self.page.locator('#captured-list img').count(),0)
        self.assertEqual(self.page.locator('#captured-list .capture-title').inner_text(),'Vídeo <seguro>')
    def test_detected_video_visible_before_open_and_monitor_bases_align(self):
        self.a.bubble=Mock();self.a.bubble.detected.return_value={'uri':'https://youtu.be/dQw4w9WgXcQ','platform':'youtube'}
        self.desktop()
        self.assertEqual(self.page.locator('.detected-card .capture-title').inner_text(),'YouTube')
        self.assertEqual(self.page.locator('.detected-card').get_attribute('draggable'),'true')
        self.assertEqual(len(self.a.players),0)
        bases=self.page.evaluate('boxes.map(b=>b.y+b.h)')
        self.assertLess(max(bases)-min(bases),.01)
        remote=self.context.request.get(self.base+'/api/state',headers={'X-FlowLink-Token':f.cfg['token']}).json()
        self.assertNotIn('detected_video',remote)
    def test_player_controls_hide_after_click_and_surface_gestures(self):
        p=self.add();self.web()
        self.page.wait_for_function('flowlinkState.duration>0')
        self.page.mouse.click(1400,380)
        self.page.wait_for_function("document.querySelector('#jump-feedback span').textContent==='+10 s'")
        self.assertEqual(p['mp'].targets[-1],60000)
        self.page.mouse.click(835,380)
        self.page.wait_for_timeout(300)
        self.page.wait_for_timeout(3000)
        self.assertFalse(self.page.evaluate("document.body.classList.contains('controls')"))
    def test_f11_and_button_toggle_presentation_without_recreating_player(self):
        p=self.add();self.desktop();mp=p['mp']
        self.page.click('#watch-button');self.page.wait_for_function('state.presentation===true')
        self.page.keyboard.press('F11');self.page.wait_for_timeout(150)
        self.assertFalse(self.a.presentation);self.assertIs(self.a.players['v1']['mp'],mp)
        self.page.keyboard.press('F11');self.page.wait_for_timeout(150);self.assertTrue(self.a.presentation)
        self.assertEqual(p['volume'],20)
    def test_pair_qr_and_display_preferences_remain_usable(self):
        self.desktop();self.page.get_by_role('button',name='Conectar celular por QR Code').click()
        self.page.wait_for_function("document.querySelector('#pair-qr').naturalWidth>0")
        self.page.get_by_role('button',name='Voltar às minhas telas').click()
        self.page.get_by_role('button',name='Preferências',exact=True).click()
        self.assertTrue(self.page.locator('#preferences').is_visible())
        self.page.locator('.display-count button').nth(2).click()
        self.page.get_by_role('tab',name='Tela 3',exact=True).click()
        self.assertTrue(self.page.locator('#screen-panel').is_visible())
    def test_drag_from_captured_list_moves_existing_player_to_empty_cell(self):
        p=self.add();self.desktop()
        target=self.page.evaluate("(()=>{const b=boxes.find(b=>b.m.id==='v'),s=document.querySelector('#map'),pt=s.createSVGPoint();pt.x=b.x+b.w*.5;pt.y=b.y+b.h*.25;const p=pt.matrixTransform(s.getScreenCTM());return {x:p.x,y:p.y}})()")
        data=self.page.evaluate_handle("(()=>{const d=new DataTransfer();d.setData('application/x-multiclean-player','v1');return d})()")
        self.page.dispatch_event('#map','drop',dict(dataTransfer=data,clientX=target['x'],clientY=target['y']))
        self.page.wait_for_function("state.players[0].monitor==='v'")
        self.assertEqual(p['area'],'0')
    def test_web_video_decodes_and_controls_drive_the_central_state(self):
        p=self.add();self.web()
        self.page.wait_for_function("document.querySelector('video').videoWidth>0")
        self.assertGreater(self.page.locator('video').evaluate('(v)=>v.currentTime'),0)
        self.page.click('#jump-forward',click_count=3,delay=70)
        self.page.wait_for_function("document.querySelector('#jump-feedback span').textContent==='+30 s'")
        self.assertEqual(p['mp'].targets[-1],80000)
        self.page.select_option('#rate','1.5');self.assertEqual(p['rate'],1.5)
        self.page.click('#volume-button');self.assertTrue(self.page.locator('#volume-popover').is_visible())
        self.page.locator('#volume').evaluate("el=>{el.value=65;el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}))}")
        self.page.wait_for_function("document.querySelector('#volume-value').textContent==='65%'")
        self.assertEqual(p['volume'],65)
        self.assertTrue(self.page.locator('#live').is_hidden());self.assertTrue(self.page.locator('#quality').is_disabled())
        self.page.click('#close');self.page.wait_for_timeout(100);self.assertEqual(self.a.players,{})
    def test_live_only_for_confirmed_streams_and_quality_uses_real_available_choices(self):
        p=self.add();p.update(backend='web',platform='twitch');p['mp'].status={'is_live':True,'qualities':[dict(id='auto',label='Automática'),dict(id='720p60',label='720p60')],'quality':'auto'}
        p['mp'].send=Mock()
        self.web('twitch',True)
        self.page.evaluate('flowlinkCommand("ui_state",{is_live:true,seekable:false,qualities:[{id:"auto",label:"Automática"},{id:"720p60",label:"720p60"}],quality:"auto"})')
        self.page.wait_for_function("!document.querySelector('#live').hidden")
        self.assertTrue(self.page.locator('#jump-forward').is_disabled())
        self.page.select_option('#quality','720p60')
        p['mp'].send.assert_called_with('quality','720p60')
        self.page.evaluate("testTwitch.events.offline()")
        self.page.evaluate('flowlinkCommand("ui_state",{is_live:false,seekable:false})')
        self.assertTrue(self.page.locator('#live').is_hidden())
    def test_unknown_duration_during_loading_does_not_show_live(self):
        self.a.web_tickets['test']={'platform':'youtube','media_id':'M7lc1UVf-VE'}
        self.page.route('https://www.youtube.com/iframe_api',lambda r:r.abort())
        self.page.goto(self.base+'/web-player?t=test')
        self.assertTrue(self.page.locator('#live').is_hidden())
        self.assertFalse(self.page.evaluate('flowlinkState.is_live'))


if __name__=='__main__':unittest.main()
