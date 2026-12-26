"""The built-in symbol, the window icon and the desktop entry."""
import configparser
import os
import subprocess
import sys
import unittest
from pathlib import Path

import tests

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'src' / 'rpgrimoire' / 'ui' / 'assets'

try:
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication
    from rpgrimoire.ui import lumen_art, widgets
except ImportError as exc:      # pragma: no cover
    lumen_art, missing = None, str(exc)
else:
    missing = ''


class DesktopEntry(unittest.TestCase):
    def test_entry(self):
        parser = configparser.ConfigParser(interpolation=None)
        parser.optionxform = str
        parser.read(ROOT / 'assets' / 'rpgrimoire.desktop', encoding='utf-8')
        entry = parser['Desktop Entry']
        self.assertEqual((entry['Name'], entry['Exec'], entry['Icon'], entry['StartupWMClass']),
                         ('RPGrimoire', 'rpgrimoire', 'rpgrimoire', 'rpgrimoire'))


@unittest.skipIf(lumen_art is None, missing)
class Symbol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_files(self):
        png = QImage(str(ASSETS / 'rpgrimoire.png'))
        self.assertEqual((png.width(), png.height(), png.pixelColor(0, 0).alpha()), (256, 256, 0))
        self.assertFalse(widgets.app_icon().pixmap(32, 32).isNull())

    def test_built_in_mark_is_the_grimoire_at_the_left_edge(self):
        image, margin = lumen_art.mark(64, 58)
        columns = [x for x in range(64) if any(image.pixelColor(x, y).alpha() for y in range(58))]
        self.assertGreaterEqual(columns[0], margin - 1)
        self.assertLessEqual(columns[0], margin + 3)        # no empty band before it
        self.assertGreater(len(columns), 40)
        purple = image.pixelColor(margin + 22, 14)
        self.assertGreater(purple.blue(), purple.red())
        self.assertGreater(purple.red(), purple.green())

    def test_mark_and_icon_need_no_qtsvg(self):
        code = ("import sys; sys.modules['PySide6.QtSvg'] = None; import tests\n"
                "from PySide6.QtWidgets import QApplication; app = QApplication([])\n"
                "from rpgrimoire.ui import lumen_art, widgets\n"
                "assert lumen_art.mark(64, 58)[0].pixelColor(28, 14).alpha()\n"
                "assert not widgets.app_icon().pixmap(32, 32).isNull()\n")
        done = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True,
                              text=True, env={**os.environ, 'QT_QPA_PLATFORM': 'offscreen'})
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_tiny_box_does_not_fail(self):
        for size in ((1, 1), (8, 2), (2, 40)):
            self.assertFalse(lumen_art.mark(*size)[0].isNull())


if __name__ == '__main__':
    unittest.main()
