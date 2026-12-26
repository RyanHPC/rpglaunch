import tests  # noqa: F401  puts src/ on the path
import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from rpgrimoire.loop_audit import audit, expectations, inspect


class Audit(unittest.TestCase):
    def test_strict(self):
        info = SimpleNamespace(sample_rate=8000, length=1, channels=1)
        a, b = ('LOOPSTART', '1'), ('LOOPLENGTH', '7999')
        for tags in ([], [a, ('LOOPEND', '8000')], [a, a, b], [('loopstart', '1'), b],
                     [('LOOPSTART', '0'), b], [a, ('LOOPLENGTH', '8000')],
                     [a, ('LOOPLENGTH', '-1')]):
            self.assertNotIn('points', inspect(tags, info))
        self.assertFalse(inspect([a, b], info, [2, 3])['matches'])
        self.assertTrue(inspect([a, b], info, [1, 7999])['matches'])

    def test_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'config.json'
            for raw in ['{"a":[7997,-1]}', '{"a":[true,2]}', '{"a":[1,2],"a":[3,4]}']:
                p.write_text(raw)
                with self.assertRaises(ValueError):
                    expectations(p)
            p.write_text('{"song.ogg":[20,40]}')
            self.assertEqual(expectations(p), json.loads(p.read_text()))

    @unittest.skipUnless(importlib.util.find_spec('mutagen') and shutil.which('ffmpeg'),
                         'requires mutagen and ffmpeg')
    def test_real_vorbis_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = root / 'song.OGG'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=duration=1',
                            '-c:a', 'libvorbis', '-metadata', 'LOOPSTART=20',
                            '-metadata', 'LOOPLENGTH=40', str(good)], check=True)
            (root / 'bad.ogg').write_bytes(b'OggS')
            before = good.read_bytes()
            bad, song, missing = audit(root, {'song.OGG': [20, 40], 'none.ogg': [1, 2]})
            self.assertIn('error', bad)
            self.assertTrue(song['matches'])
            self.assertEqual(missing['path'], 'none.ogg')
            self.assertEqual(before, good.read_bytes())
