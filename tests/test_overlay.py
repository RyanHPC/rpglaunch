import shutil
import subprocess
import unittest
from pathlib import Path


class Overlay(unittest.TestCase):
    @unittest.skipUnless(shutil.which('ruby'), 'requires ruby')
    def test_bitmap_and_actions(self):
        subprocess.run(['ruby', str(Path(__file__).with_name('overlay.rb'))], check=True, timeout=10)
