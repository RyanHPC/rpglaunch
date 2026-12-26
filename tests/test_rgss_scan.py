import tests  # noqa: F401  puts src/ on the path
import shutil
import unittest
from rpgrimoire.ruby_scan import scan


@unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
class RGSSScan(unittest.TestCase):
    def test_calls(self):
        src = '''# Audio.update
"Movie.play"
obj.id; obj.index(1); Input::A; Input::L; Input::Z
::Win32API.new('winmm', 'mciSendStringA', 'p', 'i')
Win32API.new dll, "#{func}"
Movie.play('intro'); Audio.update(); Kernel.load_module 'test'
Input.press?(Input::D)
raise 'never execute'
'''
        rows = [(1, 'example', src)]
        found = list(scan(rows, rgss_only=True))
        self.assertEqual([(r[2], r[4]) for r in found], [
            (4, 'winmm!mciSendStringA'), (5, '?!?'), (6, 'Movie.play'),
            (6, 'Audio.update'), (6, 'Kernel.load_module'), (7, 'Input::D')])
        self.assertNotIn('DLL', [r[3] for r in scan(rows)])

    def test_partial(self):
        rows = [(0, 'broken', 'def f('), (1, 'ok', 'Audio.update')]
        self.assertEqual([r[3] for r in scan(rows, rgss_only=True)], ['PARTIAL', 'WARNING'])
