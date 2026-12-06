import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from desktop_bubble import DesktopBubble, destination, video_address
from flowlink import regions

class Bubble(unittest.TestCase):
    def test_identifies_video_address_and_rejects_channel_page(self):
        self.assertEqual(video_address('youtu.be/dQw4w9WgXcQ'),'https://youtu.be/dQw4w9WgXcQ')
        self.assertEqual(video_address('www.twitch.tv/example'),'https://www.twitch.tv/example')
        for value in ('youtube.com/@example','example.com','', 'chrome://settings','a search query'):
            self.assertIsNone(video_address(value))

    def test_panel_retains_recent_detection_when_browser_loses_focus(self):
        import time
        bubble=DesktopBubble.__new__(DesktopBubble)
        bubble.manual=None; bubble.latest=(time.monotonic(),None)
        bubble.last_detected=(time.monotonic(),'https://youtu.be/dQw4w9WgXcQ')
        self.assertIsNone(bubble.current())
        self.assertEqual(bubble.detected()['platform'],'youtube')
        bubble.last_detected=(time.monotonic()-91,bubble.last_detected[1])
        self.assertIsNone(bubble.detected())

    def test_real_monitor_drop_for_ultrawide(self):
        ms=[dict(id='ultra',rect=(-3440,0,3440,1440))]
        for x,y,area in [(-3100,500,'0'),(-500,100,'1'),(-500,600,'2'),(-500,1400,'3')]:
            self.assertEqual(destination(x,y,ms,regions,lambda m:'wide3'),('ultra',area))
        self.assertIsNone(destination(1,600,ms,regions,lambda m:'wide3'))

    def test_drag_keeps_source_from_mouse_down_and_checks_occupancy_at_release(self):
        for occupied in (False,True):
            bubble=DesktopBubble.__new__(DesktopBubble)
            bubble.app=Mock()
            bubble.app.occupants.return_value=occupied
            bubble.app.submit_link.return_value={'job_id':'j'}
            bubble.target=Mock(return_value=('left','2'))
            bubble.dock=Mock()
            bubble.dragging=True
            bubble.pressed=(4,42,'https://youtu.be/dQw4w9WgXcQ')
            bubble.release(SimpleNamespace())
            if occupied:
                bubble.app.submit_link.assert_not_called()
            else:
                bubble.app.submit_link.assert_called_once_with(dict(action='desktop_open',uri='https://youtu.be/dQw4w9WgXcQ',monitor='left',area='2'))
