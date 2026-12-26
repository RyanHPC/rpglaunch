"""Check desktop defaults and local scene dependencies without a display."""
import tests  # noqa: F401  puts src/ on the path
import re
import unittest
from pathlib import Path

from rpgrimoire import config
from rpgrimoire.ui.strings import translate


class DesktopResources(unittest.TestCase):
    def test_default_language(self):
        cfg = config.validate({})
        self.assertEqual(cfg['ui']['language'], 'en')
        for label in ('Play', 'Settings', 'Search games…', 'Commands', 'Remove'):
            with self.subTest(label=label):
                self.assertEqual(translate(cfg, label), label)

    def test_scene_dependencies(self):
        root = Path(config.__file__).parent / 'ui' / 'lumen'
        for name in ('Library', 'Entries', 'Fields', 'Backdrop', 'Signal', 'Mark'):
            source = (root / (name + '.qml')).read_text(encoding='utf-8')
            if name == 'Library':
                self.assertRegex(source, r'\bBackdrop\s*\{')
            if name == 'Backdrop':
                self.assertRegex(source, r'\bSignal\s*\{')
            for asset in re.findall(r'''source:\s*['"]([^'"]+\.(?:ttf|webp|png|jpe?g))['"]''', source):
                with self.subTest(scene=name, asset=asset):
                    self.assertTrue((root / asset).is_file())
        self.assertTrue((root / 'Jersey-OFL.txt').is_file())
