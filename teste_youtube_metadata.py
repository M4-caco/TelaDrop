import unittest
from sources import SourceError, match_youtube

class MatchYoutube(unittest.TestCase):
    metadata = {'title':'Meu vídeo', 'channel':'Canal', 'duration':90}
    entry = {'id':'M7lc1UVf-VE','title':'Meu vídeo','channel':'Canal','duration':90}

    def test_exact_match(self):
        self.assertEqual(match_youtube(self.metadata,[self.entry])['media_id'], self.entry['id'])

    def test_ambiguous_and_mismatched_results(self):
        for entries in ([dict(self.entry, duration=120)], [dict(self.entry, channel='Outro')],
                        [dict(self.entry, title='Meu vídeo 2')], [self.entry, dict(self.entry,id='abcdefghijk')]):
            with self.subTest(entries=entries), self.assertRaises(SourceError):
                match_youtube(self.metadata, entries)

    def test_portuguese_title_and_channel_handle(self):
        title='Se Você Roubar Um Carro no GTA 6, Eu Te Pago!'
        metadata=dict(title=title, channel='@MrBeastGaming',duration=300)
        entry=dict(self.entry,title=title.upper().rstrip('!'),channel='MrBeast Gaming',uploader_id='@mrbeastgaming',duration=None)
        self.assertEqual(match_youtube(metadata,[entry])['media_id'],entry['id'])
        with self.assertRaises(SourceError):
            match_youtube(metadata,[entry,dict(entry,id='abcdefghijk')])
        with self.assertRaises(SourceError):
            match_youtube(metadata,[dict(entry,uploader_id='@Outro')])
