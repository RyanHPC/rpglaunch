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

    def test_icon_is_the_eye_centred_and_not_stretched(self):
        png = QImage(str(ASSETS / 'rpgrimoire.png'))
        solid = [(x, y) for y in range(256) for x in range(256) if png.pixelColor(x, y).alpha() > 127]
        xs, ys = [x for x, _ in solid], [y for _, y in solid]
        self.assertLessEqual(abs(min(xs) - (255 - max(xs))), 3)
        self.assertLessEqual(abs(min(ys) - (255 - max(ys))), 3)
        self.assertGreater(max(xs) - min(xs), 1.8 * (max(ys) - min(ys)))    # a wide eye
        self.assertEqual(png.pixelColor(128, 128).name(), '#c5a5ff')        # its pupil

    def test_built_in_mark_is_the_eye_in_the_accent_colour(self):
        for colour in ('#c5a5ff', '#89f5d5'):
            image, margin = lumen_art.mark(66, 36, colour)
            self.assertEqual(image.pixelColor(33, 18).name(), colour)      # the pupil
            self.assertEqual(image.pixelColor(0, 0).alpha(), 0)
            self.assertAlmostEqual(margin, 66 * 5 / 58)

    def test_mark_and_icon_need_no_qtsvg(self):
        code = ("import sys; sys.modules['PySide6.QtSvg'] = None; import tests\n"
                "from PySide6.QtWidgets import QApplication; app = QApplication([])\n"
                "from rpgrimoire.ui import lumen_art, widgets\n"
                "assert lumen_art.mark(66, 36, '#c5a5ff')[0].pixelColor(33, 18).alpha()\n"
                "assert not widgets.app_icon().pixmap(32, 32).isNull()\n")
        done = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True,
                              text=True, env={**os.environ, 'QT_QPA_PLATFORM': 'offscreen'})
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_tiny_box_does_not_fail(self):
        for size in ((1, 1), (8, 2), (2, 40)):
            self.assertFalse(lumen_art.mark(*size, '#c5a5ff')[0].isNull())


if __name__ == '__main__':
    unittest.main()
