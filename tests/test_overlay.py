import shutil
import subprocess
import unittest
from pathlib import Path


class Overlay(unittest.TestCase):
    @unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
    def test_rgss_actions(self):
        subprocess.run(['ruby', str(Path(__file__).with_name('overlay.rb'))], check=True, timeout=10)

    @unittest.skipUnless(shutil.which('node'), 'requires node')
    def test_canvas_and_actions(self):
        subprocess.run(['node', str(Path(__file__).with_name('overlay.js'))], check=True, timeout=10)

    @unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
    def test_native_windows(self):
        import os
        for version in ('1', '2', '3'):
            subprocess.run(['ruby', str(Path(__file__).with_name('windows.rb'))],
                           env={**os.environ, 'RGSS': version}, check=True, timeout=10)
