import tests  # noqa: F401  puts src/ on the path
import shutil
import tempfile
import unittest
import zlib
from pathlib import Path

from rpgrimoire.ruby_scan import scan
from rpgrimoire.script_pack import sections


@unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
class RubyScanTests(unittest.TestCase):
    def test_ast(self):
        src = '''# [].nitems
=begin
{}.index(2)
=end
"x.choice"
[2].index(2); 'x'.index('x')
[].nitems; {}.index(2)
obj.index 1
?b
"#{[].choice}"
raise 'must not execute'
'''
        result = list(scan([(13, 'Atoa', src)]))
        self.assertEqual([r[:5] for r in result], [
            [13, 'Atoa', 7, 'MISSING', 'Array#nitems'],
            [13, 'Atoa', 7, 'MISSING', 'Hash#index'],
            [13, 'Atoa', 8, 'POSSIBLE', 'index'],
            [13, 'Atoa', 9, 'WARNING', '?c'],
            [13, 'Atoa', 10, 'MISSING', 'Array#choice']])

    def test_partial_then_valid(self):
        rows = [(0, 'broken', 'def f('), (1, 'ok', 'Time.now.succ')]
        result = list(scan(rows))
        self.assertEqual(result[0][3], 'PARTIAL')
        self.assertEqual(result[-1][4], 'Time#succ')

    def test_pack_read_only(self):
        data = zlib.compress(b'[].choice')
        raw = b'\x04\x08[\x06[\x08i\x06"\x06X"' + bytes([len(data)+5]) + data
        with tempfile.TemporaryDirectory() as tmp:
            for ext in ['rxdata', 'rvdata', 'rvdata2']:
                path = Path(tmp) / ('Scripts.' + ext)
                path.write_bytes(raw)
                result = list(scan(sections(path)))
                self.assertEqual(result[0][:5], [0, 'X', 1, 'MISSING', 'Array#choice'])
                self.assertEqual(path.read_bytes(), raw)
