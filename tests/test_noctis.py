import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from rpglaunch import config


class Noctis(unittest.TestCase):
    def test_disk_hit(self):
        try:
            from rpglaunch.ui import thumbs
        except ImportError:
            self.skipTest('no Qt')
        with tempfile.TemporaryDirectory() as tmp, patch.object(config,'CACHE_DIR',Path(tmp)):
            path = str(Path(tmp)/'source.png')
            img = thumbs.QImage(100,200,thumbs.QImage.Format_RGB32)
            img.fill(0xff8899aa)
            self.assertTrue(img.save(path))
            self.assertEqual(thumbs.decode(path,30,40).height(),40)
            with patch.object(thumbs,'QImageReader',side_effect=AssertionError):
                self.assertEqual(thumbs.decode(path,30,40).width(),30)
