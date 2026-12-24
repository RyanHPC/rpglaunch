"""Check desktop defaults and local scene dependencies without a display."""
import re
import unittest
from pathlib import Path

from rpglaunch import config
from rpglaunch.ui.strings import translate


class DesktopResources(unittest.TestCase):
    def test_default_language(self):
        cfg = config.validate({})
        self.assertEqual(cfg['ui']['language'], 'en')
        for label in ('Play', 'Settings', 'Search games…', 'Commands', 'Remove'):
            with self.subTest(label=label):
                self.assertEqual(translate(cfg, label), label)

    def test_scene_dependencies(self):
        root = Path(config.__file__).parent / 'ui'
        fonts = sorted((root / 'fonts').glob('*.ttf'))
        self.assertTrue(fonts)
        for font in fonts:
            with self.subTest(font=font.name):
                family = font.stem.split('-')[0]
                self.assertIn('SIL OPEN FONT LICENSE', (font.parent / (family + '-OFL.txt')).read_text(
                    encoding='utf-8').upper())
        source = (root / 'widgets.py').read_text(encoding='utf-8')
        for asset in re.findall(r'''/((?:check|up|down)-)''', source):
            for tone in ('light', 'dark'):
                with self.subTest(asset=asset + tone):
                    self.assertTrue((root / 'art' / (asset + tone + '.svg')).is_file())
