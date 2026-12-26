import tests  # noqa: F401  puts src/ on the path
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from rpgrimoire import catalog, config, library
from rpgrimoire.ui.strings import translate


class LibraryPolicy(unittest.TestCase):
    def setUp(self):
        self.a = library.Game(
            "a", "/here", "Alpha", "rmxp", favorite=True, alias="Z", play_count=3
        )
        self.b = library.Game("b", "/else", "Beta", "rmmz")

    def test_sort(self):
        rows = [self.a, self.b]
        self.assertEqual(catalog.visible(rows), rows[::-1])
        self.assertEqual(catalog.visible(rows, order="plays"), rows)
        self.assertEqual(catalog.visible(rows, "XP", shelf="favorites"), [self.a])
        self.assertEqual(catalog.visible(rows, "/els", engine="rmmz"), [self.b])

    def test_ignored(self):
        with tempfile.TemporaryDirectory() as t, patch.object(
            config, "LIBRARY_FILE", Path(t) / "index"
        ), patch.object(config, "ensure_dirs"):
            library.save_ignored([self.a])
            g = library.Game("c", "/here", "Different", "rmxp")
            self.assertEqual(library.merge([self.a], [g, self.b]), [self.b])
            library.save_index([self.a, self.b])
            self.assertEqual(library.load_index(), [self.b])
            library.save_ignored([])
            self.assertEqual(library.merge([self.b], [g]), [g, self.b])

    def test_config(self):
        for invalid in [
            {"ui": {"cover_w": -20}},
            {"movies": {"normalize": []}},
            {"library_paths": [4]},
        ]:
            with self.assertRaises(ValueError):
                config.validate(invalid)
        cfg = config.validate({"ui": {"language": "pt-BR"}, "future": 5})
        self.assertEqual(translate(cfg, "Play"), "Jogar")
        self.assertEqual(cfg["future"], 5)

    def test_cancel(self):
        with patch("rpgrimoire.detect.detect") as detect:
            self.assertFalse(library.scan_root(".", 4, 100, lambda folder: False))
            detect.assert_not_called()

    def test_profile(self):
        from rpgrimoire import profiles, runners

        cfg = config.validate(
            {
                "profiles": {
                    "a": {"env": {"TEST": "1"}, "args": '"a b"', "soundfont": "path"}
                }
            }
        )
        plan = runners.Plan("", [], {}, "", "")
        profiles.extras(plan, cfg, "a")
        self.assertEqual(plan.argv, ["a b"])
        self.assertEqual(plan.env, {"TEST": "1"})
        self.assertEqual(profiles.apply(cfg, "a")["soundfont"], "path")
        self.assertEqual(cfg["soundfont"], "")

    def test_keys(self):
        from rpgrimoire.shortcuts import DEFAULTS, conflicts

        self.assertIsNone(conflicts(DEFAULTS))
        self.assertTrue(conflicts({**DEFAULTS, "Search": "Ctrl+k"}))
        self.assertTrue(conflicts({"Test": "Up"}))
        self.assertTrue(conflicts({"A": "Enter", "B": "Return"}))

    def test_mkxp_lock_contention(self):
        import fcntl
        from rpgrimoire import launcher

        with tempfile.TemporaryDirectory() as dest, patch.object(
            config, "STATE_DIR", Path(dest)
        ), patch.object(config, "LOG_FILE", Path(dest) / "log"), patch.object(
            config, "ensure_dirs"
        ), patch.object(
            launcher, "available_runners", return_value={"mkxpz": "/tmp/mkxp-z"}
        ), patch.object(
            launcher, "prepare"
        ) as prepare:
            with (Path(dest) / "mkxp.lock").open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                self.assertEqual(launcher.run(self.a, config.DEFAULTS), -1)
                prepare.assert_not_called()
