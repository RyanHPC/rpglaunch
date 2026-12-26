import tests  # noqa: F401  puts src/ on the path
import unittest
from rpgrimoire import cheats, config, profiles


class Contract(unittest.TestCase):
    def test_language_and_mode(self):
        cfg = config.validate({'ui': {'language': 'pt-BR'}, 'cheats': {'enable_cheats': True},
                               'profiles': {'a': {'cheats': {'floating_menu': True, 'future': 2}}}})
        self.assertEqual(cheats.contract(cfg), 'v1:F7:F8:4x:1:F6:F10:0:toolbar:2:0:pt-BR')
        self.assertTrue(cheats.contract(profiles.apply(cfg, 'a')).endswith(':1:pt-BR'))
        self.assertIsNone(cheats.contract({'cheats': {'floating_menu': True}}))
        with self.assertRaises(ValueError):
            config.validate({'cheats': {'floating_menu': 'yes'}})

    def test_scroll_options(self):
        cfg = config.validate({'cheats': {'enable_cheats': True, 'auto_scroll': 'single',
                                          'scroll_delay': 65, 'keep_menu': True}})
        self.assertTrue(cheats.contract(cfg).endswith(':0:en:single:65:1'))
        for bad in ({'auto_scroll':'always'}, {'scroll_delay':0}, {'keep_menu':1}):
            with self.assertRaises(ValueError):
                config.validate({'cheats': bad})
