import unittest
from unittest.mock import patch,Mock
import teladrop as f

class DarkBackground(unittest.TestCase):
    def test_two_videos_leave_only_unoccupied_cells_black(self):
        app=f.App.__new__(f.App)
        app.dark_windows={};app.dark_session=True;app.root=Mock();app.geometry=Mock()
        app.ms=[dict(id='a',rect=[0,0,800,600]),dict(id='b',rect=[-800,0,800,600])]
        app.players={'a':dict(monitor='a',area='0'),'b':dict(monitor='a',area='3')}
        with patch('teladrop.tk.Toplevel'),patch('teladrop.active_displays',side_effect=lambda ms:ms),patch('teladrop.grid_for',return_value='4'):
            app.update_dark_background()
            self.assertEqual(set(app.dark_windows),{(400,0,400,300),(0,300,400,300),(-800,0,800,600)})
            app.players['a']['area']='full';del app.players['b']
            app.update_dark_background()
            self.assertEqual(set(app.dark_windows),{(-800,0,800,600)})
            app.players.clear();app.update_dark_background()
            self.assertFalse(app.dark_windows);self.assertFalse(app.dark_session)
