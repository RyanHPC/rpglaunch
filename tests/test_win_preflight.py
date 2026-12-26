import tests  # noqa: F401  puts src/ on the path
import shutil
import subprocess
import unittest
from pathlib import Path
from rpgrimoire.win_preflight import DRIVER


@unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
class Preflight(unittest.TestCase):
    def test_no_execution(self):
        import json
        code = """raise 'not executable'
# Win32API.new('x','y')
Win32API.new('user32', 'GetAsyncKeyState')
Win32API.new 'kernel32.dll', 'LoadLibrary'
Win32API.new(dll, fn)
"""
        p = subprocess.run(['ruby', '-e', DRIVER, 'src/rpgrimoire/vxace_compat.rb'],
                           cwd=Path(__file__).resolve().parents[1], text=True,
                           input=json.dumps([[0, 'Probe', code]]), capture_output=True, timeout=20)
        self.assertEqual(p.returncode, 2, p.stderr)
        for label in ('ACCEPTED', 'REJECTED', 'DYNAMIC'):
            self.assertIn(label, p.stdout)
        self.assertNotIn('"x"!"y"', p.stdout)
        for snippet, expected in (
                ("Win32API.new('kernel32.dll', 'LoadLibrary')", 2),
                ("Win32API.new('user32', 'GetAsyncKeyState')", 0)):
            q = subprocess.run(
                ['ruby', '-e', DRIVER, 'src/rpgrimoire/vxace_compat.rb'],
                cwd=Path(__file__).resolve().parents[1], text=True,
                input=json.dumps([[0, 'Probe', snippet]]),
                capture_output=True, timeout=20)
            self.assertEqual(q.returncode, expected, q.stdout + q.stderr)
