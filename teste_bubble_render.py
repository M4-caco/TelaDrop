import unittest
import bubble_render as br

class BubbleRender(unittest.TestCase):
    def test_frames_have_soft_alpha_and_layered_bytes(self):
        for kw in (dict(phase=0),dict(phase=1,mark='check'),dict(dragging=True,mark='cross'),dict(phase=.7,mark='dots',t=.4)):
            img=br.frame(**kw);a=img.getchannel('A')
            self.assertEqual(img.size,br.SIZE)
            lo,hi=a.getextrema();self.assertEqual(lo,0);self.assertGreater(hi,230)
            self.assertTrue(any(0<v<255 for v in a.getdata()),'edges must be antialiased')
            self.assertEqual(len(br.premultiplied_bgra(img)),br.SIZE[0]*br.SIZE[1]*4)
    def test_premultiplied_never_exceeds_alpha(self):
        data=br.premultiplied_bgra(br.frame(phase=1,mark='check'))
        self.assertTrue(all(max(data[i:i+3])<=data[i+3] for i in range(0,len(data),4)))
    def test_cache_returns_same_frame(self):
        self.assertIs(br.frame(phase=.5),br.frame(phase=.51))

if __name__=='__main__':unittest.main()


class Drawer(unittest.TestCase):
    MODEL={'players':[{'id':'a','title':'Twitch ao vivo','where':'Tela 1 · tela inteira','playing':True}],
           'monitors':[{'id':'m','rect':[0,0,1920,1080],'cells':[{'area':'0','box':(0,0,.5,1),'pid':'a'},{'area':'1','box':(.5,0,.5,1),'pid':None}]}]}
    def test_hits_cover_rows_controls_and_free_regions(self):
        import drawer_render as dr
        img,hits=dr.render(self.MODEL,selected='a',lens=38)
        self.assertEqual(img.size,(dr.WIDTH,dr.height(self.MODEL)))
        actions=[h[4] for h in hits]
        self.assertIn(('select','a'),actions);self.assertIn(('do','toggle'),actions);self.assertIn(('do','close'),actions)
        self.assertIn(('move',('m','1')),actions);self.assertNotIn(('move',('m','0')),actions)
        for x0,y0,x1,y1,_ in hits:self.assertTrue(0<=x0<x1<=img.width and 0<=y0<y1<=img.height)
    def test_half_open_drawer_is_partly_transparent(self):
        import drawer_render as dr
        img,_=dr.render(self.MODEL,openness=.3,selected='a',lens=38)
        self.assertEqual(img.getpixel((img.width-20,img.height//2))[3],0)
