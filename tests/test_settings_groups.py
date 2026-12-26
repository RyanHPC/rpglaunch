import tests  # noqa: F401  puts src/ on the path
import os
import unittest
from unittest.mock import patch
from rpgrimoire import config, library
from rpgrimoire.ui.sections import section, GROUPS


class SettingsGroups(unittest.TestCase):
    def test_existing_format(self):
        old = {'ui': {'shortcuts': {'Search': 'Ctrl+J'}, 'accent': 'amber'},
               'cheats': {'scroll_delay': 150}, 'custom': [1]}
        result = config.validate(old)
        self.assertEqual(result['custom'], [1])
        self.assertEqual(result['ui']['shortcuts']['Search'], 'Ctrl+J')
        self.assertEqual(result['cheats']['scroll_delay'], 150)
        self.assertEqual(result, config.validate(result))

    def test_all_groups(self):
        for path, values in config.DEFAULTS.items():
            if isinstance(values, dict):
                for key in values:
                    self.assertIn(section(path, key), GROUPS.values())
        self.assertEqual(section('cheats', 'toolbar_key'), 'shortcuts')
        self.assertEqual(section('cheats', 'scroll_delay'), 'speed')
        self.assertEqual(section('casefix', 'rgss'), 'advanced')

    @unittest.skipUnless(os.getenv('QT_QPA_PLATFORM') == 'offscreen', 'offscreen only')
    def test_stage(self):
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest('no Qt')
        from rpgrimoire.gui_qt import Window
        from rpgrimoire.ui.palette import Palette
        app = QApplication.instance() or QApplication([])
        games = [library.Game('a', '', 'A', 'rmxp', favorite=True),
                 library.Game('b', '', 'B', 'rmvx')]
        with patch.object(library, 'load_index', return_value=games):
            w = Window(config.validate({}))
        w.show()
        app.processEvents()
        w.navigation['favorites'].click()
        w.engines.setCurrentIndex(w.engines.findData('rmvx'))
        self.assertTrue(w.stage.isHidden())
        w.reset_filter()
        w.grid.setCurrentRow(1)
        self.assertEqual(w.gameTitle.text(), 'B')
        p = Palette(w)
        p.groups.button(1).click()
        self.assertEqual(p.items.count(), 9)
        p.close()
        w.close()
