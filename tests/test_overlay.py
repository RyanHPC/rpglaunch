import shutil
import subprocess
import unittest
from pathlib import Path


class Overlay(unittest.TestCase):
    @unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
    def test_bitmap_and_actions(self):
        subprocess.run(['ruby', str(Path(__file__).with_name('overlay.rb'))], check=True, timeout=10)

    @unittest.skipUnless(shutil.which('node'), 'requires node')
    def test_canvas_and_actions(self):
        subprocess.run(['node', str(Path(__file__).with_name('overlay.js'))], check=True, timeout=10)

    @unittest.skipUnless(shutil.which('node') and shutil.which('ruby'), 'requires node and ruby')
    def test_layout_parity(self):
        import json
        import os

        def capture(runtime, suffix):
            return json.loads(subprocess.check_output(
                [runtime, str(Path(__file__).with_name('overlay.' + suffix))],
                env={**os.environ, 'CAPTURE': '1'}, timeout=10))

        def normalized(op):
            if op[0] == 'b':
                return op
            _, x, y, w, h, msg, align, _, color = op
            return ['t', x + w * align / 2, y + h / 2, w, msg, color]

        self.assertEqual(list(map(normalized, capture('ruby', 'rb'))), capture('node', 'js'))
