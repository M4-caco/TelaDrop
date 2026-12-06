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
