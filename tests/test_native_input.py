import shutil
import subprocess
import unittest
from pathlib import Path


class NativeInput(unittest.TestCase):
    @unittest.skipUnless(shutil.which('ruby'), 'requires Ruby')
    def test_aliases_and_modal_loop(self):
        subprocess.run(['ruby', str(Path(__file__).with_name('native_input.rb'))], check=True, timeout=10)
