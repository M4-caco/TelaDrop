import unittest
from unittest.mock import patch, MagicMock
import teladrop as f

class PlayerMenu(unittest.TestCase):
    def app(self):
        a=f.App.__new__(f.App);a.ms=[{'id':'a','rect':[0,0,1920,1080]}];a.players={'p1':{},'p2':{}}
        return a
    def test_destinations_label_regions_and_busy(self):
        a=self.app()
        with patch('teladrop.active_displays',side_effect=lambda ms:ms),patch('teladrop.grid_for',return_value='2'),\
             patch('teladrop.regions',return_value=[(0,0,1,1),(1,0,1,1)]),patch.object(f.App,'occupants',side_effect=lambda m,area,exclude=():area=='1'):
            out=a.destinations('p1')
        self.assertEqual([o[0] for o in out],['Tela 1 · região 1','Tela 1 · região 2','Tela 1 · tela inteira'])
        self.assertEqual([o[2] for o in out],[False,True,False])
    def test_everyone_pauses_each_player_and_forwards_global(self):
        a=self.app();a.command=MagicMock()
        a.everyone('pause');a.everyone('close_all')
        self.assertEqual([c.args[0] for c in a.command.call_args_list],[{'action':'pause','id':'p1'},{'action':'pause','id':'p2'},{'action':'close_all'}])

if __name__=='__main__':unittest.main()


class DrawerModel(unittest.TestCase):
    def test_lists_players_with_location_and_cells(self):
        a=f.App.__new__(f.App)
        a.ms=[{'id':'m','rect':[0,0,1920,1080]}]
        a.players={'p1':{'monitor':'m','area':'1','title':'Live'}}
        with patch('teladrop.active_displays',side_effect=lambda ms:ms),patch('teladrop.grid_for',return_value='2'),\
             patch('teladrop.regions',return_value=[(0,0,960,1080),(960,0,960,1080)]),\
             patch.object(f.App,'player_controls_state',return_value={'title':'Live','playing':False}),\
             patch.object(f.App,'occupants',side_effect=lambda m,area,exclude=():['p1'] if area=='1' else []):
            model=a.drawer_model()
        self.assertEqual(model['players'],[{'id':'p1','title':'Live','where':'Tela 1 · região 2','playing':False}])
        self.assertEqual([(c['area'],c['box'],c['pid']) for c in model['monitors'][0]['cells']],[('0',(0,0,.5,1),None),('1',(.5,0,.5,1),'p1')])
