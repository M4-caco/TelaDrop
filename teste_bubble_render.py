import unittest
from PIL import Image, ImageDraw
import bubble_render as br


def stripes(w, h):
    img = Image.new('RGB', (w, h))
    d = ImageDraw.Draw(img)
    for x in range(-h, w, 8):
        d.line((x, 0, x + h, h), fill=(230, 40, 90), width=4)
    return img


class BubbleRender(unittest.TestCase):
    def test_every_stage_has_soft_alpha_and_layered_bytes(self):
        for stage, mark in (('rest', None), ('peek', None), ('preparing', 'dots'), ('ready', 'check')):
            img = br.render_hang(stage, mark, 1, .3)
            a = img.getchannel('A')
            self.assertEqual(img.size, br.SIZE)
            lo, hi = a.getextrema()
            self.assertEqual(lo, 0)
            self.assertGreater(hi, 200)
            self.assertTrue(any(0 < v < 255 for v in a.getdata()), 'edges must be antialiased')
            self.assertEqual(len(br.premultiplied_bgra(img)), br.SIZE[0] * br.SIZE[1] * 4)

    def test_rest_is_only_a_seam_at_the_top_edge(self):
        a = br.render_hang('rest').getchannel('A')
        self.assertGreater(a.getpixel((br.SIZE[0] // 2, 1)), 200)
        self.assertLess(a.getpixel((br.SIZE[0] // 2, 60)), 2)
        self.assertGreaterEqual(a.getpixel((br.SIZE[0] // 2 - 30, 10)), 1, 'the edge must be easy to grab')

    def test_hanging_drop_sits_on_a_thin_stalk(self):
        a = br.render_hang('ready', 'check').getchannel('A')
        r, cy = br.STAGES['ready']
        cx = br.SIZE[0] // 2
        # without a capture the drop is a faint veil with a lit rim, clearly there but see-through
        self.assertTrue(40 < a.getpixel((cx, cy)) < 200)
        mid = (cy - r) // 2
        row = [a.getpixel((x, mid)) for x in range(br.SIZE[0])]
        self.assertLess(sum(v > 128 for v in row), 9, 'the stalk must stay thin')

    def test_lens_bends_what_is_behind(self):
        src = stripes(60, 60)
        bent = br.lens(src)
        self.assertEqual(bent.size, src.size)
        self.assertEqual(bent.getpixel((0, 0)), src.getpixel((0, 0)), 'the rim corner maps to itself')
        diff = sum(1 for x in range(20, 40) for y in range(20, 40) if bent.getpixel((x, y)) != src.getpixel((x, y)))
        self.assertGreater(diff, 120, 'the middle must be magnified')

    def test_drop_shows_the_capture_inside(self):
        r, cy = br.STAGES['ready']
        plain = br.render_hang('ready', None, 1, 0)
        glass = br.render_hang('ready', None, 1, 0, backdrop=stripes(2 * r, 2 * r))
        cx = br.SIZE[0] // 2
        reds = sum(1 for x in range(cx - 10, cx + 10) for y in range(cy - 10, cy + 10) if glass.getpixel((x, y))[0] > 150 and glass.getpixel((x, y))[1] < 120)
        self.assertGreater(reds, 40)
        self.assertNotEqual(plain.getpixel((cx, cy)), glass.getpixel((cx, cy)))

    def test_token_and_glow(self):
        for mark in ('check', 'cross', 'menu'):
            img = br.render_token(mark, backdrop=stripes(60, 60), stretch=(1.15, .9))
            self.assertEqual(img.size, br.TOKEN)
            self.assertEqual(img.getchannel('A').getpixel((br.TOKEN[0] // 2, br.TOKEN[1] // 2)), 255)
        glow = br.render_glow(strength=1)
        a = glow.getchannel('A')
        self.assertEqual(glow.size, br.GLOW)
        self.assertGreater(a.getpixel((br.GLOW[0] // 2, 1)), a.getpixel((20, 1)))

    def test_premultiplied_never_exceeds_alpha(self):
        data = br.premultiplied_bgra(br.render_hang('ready', 'check'))
        self.assertTrue(all(max(data[i:i + 3]) <= data[i + 3] for i in range(0, len(data), 4)))

    def test_cache_returns_same_frame(self):
        self.assertIs(br.frame('ready', 'check', .5), br.frame('ready', 'check', .51))


class Drawer(unittest.TestCase):
    MODEL = {'players': [{'id': 'a', 'title': 'Twitch ao vivo', 'where': 'Tela 1 · tela inteira', 'playing': True}],
             'monitors': [{'id': 'm', 'rect': [0, 0, 1920, 1080], 'cells': [{'area': '0', 'box': (0, 0, .5, 1), 'pid': 'a'}, {'area': '1', 'box': (.5, 0, .5, 1), 'pid': None}]}]}

    def test_hits_cover_rows_controls_and_free_regions(self):
        import drawer_render as dr
        img, hits = dr.render(self.MODEL, selected='a', lens=38)
        self.assertEqual(img.size, (dr.WIDTH, dr.height(self.MODEL)))
        actions = [h[4] for h in hits]
        self.assertIn(('select', 'a'), actions)
        self.assertIn(('do', 'toggle'), actions)
        self.assertIn(('do', 'close'), actions)
        self.assertIn(('move', ('m', '1')), actions)
        self.assertNotIn(('move', ('m', '0')), actions)
        for x0, y0, x1, y1, _ in hits:
            self.assertTrue(0 <= x0 < x1 <= img.width and 0 <= y0 < y1 <= img.height)

    def test_half_open_drawer_is_partly_transparent(self):
        import drawer_render as dr
        img, _ = dr.render(self.MODEL, openness=.3, selected='a', lens=38)
        self.assertEqual(img.getpixel((img.width - 20, img.height // 2))[3], 0)


if __name__ == '__main__':
    unittest.main()
