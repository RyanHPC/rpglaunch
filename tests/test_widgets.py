import tests  # noqa: F401  puts src/ on the path
import os
import unittest
from unittest.mock import patch
from rpgrimoire import config, library


@unittest.skipUnless(os.getenv("QT_QPA_PLATFORM") == "offscreen", "offscreen only")
class WidgetTest(unittest.TestCase):
    def test_widgets(self):
        try:
            from PySide6.QtWidgets import QApplication, QKeySequenceEdit
        except ImportError:
            self.skipTest("PySide6 unavailable")
        from rpgrimoire.gui_qt import Window
        from rpgrimoire.ui.settings import Settings, Properties
        from rpgrimoire.ui.palette import Palette

        app = QApplication.instance() or QApplication([])
        with patch.object(library, "load_index", return_value=[]):
            w = Window(config.validate({}))
        w.show()
        app.processEvents()
        self.assertTrue(w.empty.parentWidget().isVisible())
        w.games = [library.Game("x", "/tmp/test", "Test", "rmxp")]
        w.refresh()
        self.assertEqual(w.grid.count(), 1)
        w.views[1].click()
        self.assertFalse(w.tiles)
        w.views[2].click()
        self.assertTrue(w.info.parentWidget().isVisible())
        prop = Properties(w, w.current())
        self.assertEqual(len(prop.fields), 6)
        s = Settings(w)
        s.show()
        app.processEvents()
        self.assertEqual(len(s.findChildren(QKeySequenceEdit)), len(config.shortcuts.DEFAULTS))
        s.search.setText("win32_compat")
        self.assertTrue(any(not widget.isHidden() for _, _, widget, _ in s.rows))
        s.reject()
        p = Palette(w)
        p.search.setText("remove")
        self.assertEqual(p.items.count(), 1)
        w.close()

    def test_catalog_only(self):
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest("PySide6 unavailable")
        import tempfile
        from pathlib import Path
        from rpgrimoire.gui_qt import Window
        from rpgrimoire.ui.dialogs import Entries

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            config, "ensure_dirs"
        ), patch.object(config, "LIBRARY_FILE", Path(tmp) / "library.json"):
            root = Path(tmp) / "game"
            root.mkdir()
            save = root / "Save01"
            save.write_text("safe")
            w = Window(config.validate({}))
            w.games = [
                library.Game("a", str(root), "One", "rmxp"),
                library.Game("b", str(root / "other"), "Two", "rmvx"),
            ]
            w.refresh()
            w.grid.selectAll()
            with patch.object(Entries, "exec", return_value=1):
                w.remove()
            self.assertEqual(len(library.ignored()), 2)
            self.assertEqual(library.load_index(), [])
            with patch.object(
                Entries, "exec", lambda dialog: dialog.items.selectAll() or 1
            ):
                w.restore()
            self.assertEqual(len(library.load_index()), 2)
            self.assertEqual(save.read_text(), "safe")
            w.close()
            app.processEvents()

    def test_settings_roundtrip(self):
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox
            from PySide6.QtGui import QKeySequence
        except ImportError:
            self.skipTest("PySide6 unavailable")
        from rpgrimoire.gui_qt import Window
        from rpgrimoire.ui.settings import Settings, Properties, GROUPS
        import tempfile
        from pathlib import Path

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            config, "ensure_dirs"
        ), patch.object(config, "CONFIG_FILE", Path(tmp) / "config.json"), patch.object(
            config, "LIBRARY_FILE", Path(tmp) / "index.json"
        ):
            w = Window(config.validate({}))
            s = Settings(w)
            for name in [
                "runner_paths",
                "preferred",
                "audio",
                "movies",
                "casefix",
                "mkxp",
                "wine",
                "easyrpg",
            ]:
                for k in config.DEFAULTS[name]:
                    self.assertIn((name, k), s.editors)
            s.editors["ui", "theme"].setCurrentIndex(1)
            self.assertEqual(s.draft["ui"]["theme"], "light")
            s.reset()
            self.assertEqual(s.draft["ui"]["theme"], "dark")
            s.editors["ui", "language"].setCurrentIndex(1)
            s.nav.setCurrentRow(list(GROUPS).index("Shortcuts"))
            editor = s.editors["shortcuts", "Search"]
            editor.setKeySequence(QKeySequence("Ctrl+K"))
            with patch.object(QMessageBox, "warning") as warn:
                s.save()
                warn.assert_called_once()
            s.reset()
            self.assertEqual(editor.keySequence().toString(), "Ctrl+F")
            editor.setKeySequence(QKeySequence("Ctrl+J"))
            s.save()
            self.assertEqual(config.load()["ui"]["shortcuts"]["Search"], "Ctrl+J")
            self.assertEqual(config.load()["ui"]["language"], "pt-BR")
            w.games = [library.Game("abc", "/demo", "Demo", "rmxp")]
            w.refresh()
            d = Properties(w, w.current())
            for group, key, check, get in d.fields:
                if key == "fix_asset_names":
                    check.setChecked(True)
            d.save()
            profile = config.load()["profiles"]["abc"]
            self.assertTrue(profile["easyrpg"]["fix_asset_names"])
            self.assertNotIn("runner", profile)
            w.close()
            app.processEvents()

    def test_keys_and_missing(self):
        try:
            from PySide6.QtWidgets import QApplication
            from PySide6.QtCore import Qt
            from PySide6.QtTest import QTest
        except ImportError:
            self.skipTest("PySide6 unavailable")
        import tempfile
        from pathlib import Path
        from rpgrimoire.gui_qt import Window
        from rpgrimoire.ui.dialogs import Entries

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            config, "ensure_dirs"
        ), patch.object(config, "LIBRARY_FILE", Path(tmp) / "index.json"):
            w = Window(config.validate({}))
            w.games = [
                library.Game("a", tmp, "Alpha", "rmxp"),
                library.Game("b", tmp + "/missing", "Beta", "rmvx"),
            ]
            w.refresh()
            w.show()
            w.grid.setFocus()
            app.processEvents()
            QTest.keyClick(w.grid, Qt.Key_D, Qt.ControlModifier)
            self.assertTrue(w.games[0].favorite)
            with patch.object(Entries, "exec", return_value=0) as dialog:
                w.clean()
                dialog.assert_called_once()
            self.assertEqual(len(w.games), 2)
            with patch.object(Entries, "exec", return_value=1):
                w.clean()
            self.assertEqual(len(w.games), 1)
            self.assertEqual(library.ignored(), [])
            w.grid.setFocus()
            app.processEvents()
            with patch.object(Entries, "exec", return_value=1):
                QTest.keyClick(w.grid, Qt.Key_Delete)
            self.assertEqual(len(w.games), 0)
            self.assertEqual(len(library.ignored()), 1)
            w.close()
            app.processEvents()

    def test_background_cancel(self):
        try:
            from PySide6.QtWidgets import QApplication
            from PySide6.QtTest import QTest
        except ImportError:
            self.skipTest("PySide6 unavailable")
        import threading
        from rpgrimoire.gui_qt import Window

        app = QApplication.instance() or QApplication([])
        ident = threading.get_ident()

        def scan(cfg, visit):
            self.assertNotEqual(ident, threading.get_ident())
            visit("demo")
            return []

        with patch.object(library, "load_index", return_value=[]), patch.object(
            library, "scan", side_effect=scan
        ), patch.object(library, "save_index") as save:
            w = Window(config.validate({}))
            with patch.object(w, "error") as error:
                w.rescan()
                w.rescan()
                for i in range(100):
                    if not w.task:
                        break
                    QTest.qWait(10)
                self.assertFalse(w.task)
                error.assert_not_called()
                save.assert_not_called()
            w.close()
            app.processEvents()

    def test_covers_and_alias(self):
        try:
            from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog
            from PySide6.QtGui import QImage
        except ImportError:
            self.skipTest("PySide6 unavailable")
        from pathlib import Path
        import tempfile
        from rpgrimoire.gui_qt import Window

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            config, "ensure_dirs"
        ), patch.object(
            config, "LIBRARY_FILE", Path(tmp) / "library.json"
        ), patch.object(
            config, "COVER_DIR", Path(tmp)
        ):
            path = Path(tmp) / "art.png"
            art = QImage(12, 14, QImage.Format_RGB32)
            art.fill(0)
            art.save(str(path))
            w = Window(config.validate({}))
            g = library.Game("game", tmp, "data", "rmxp")
            w.games = [g]
            w.refresh()
            with patch.object(
                QInputDialog, "getText", return_value=("New alias", True)
            ):
                w.rename()
            self.assertEqual(library.load_index()[0].title, "New alias")
            self.assertEqual(g.name, "data")
            with patch.object(
                QFileDialog, "getOpenFileName", return_value=(str(path), "")
            ):
                w.cover("new")
            self.assertEqual(g.cover, str(path))
            w.cover("clear")
            self.assertEqual(g.cover, "-")
            self.assertTrue(path.exists())
            w.cover("regen")
            self.assertTrue(Path(g.cover).exists())
            self.assertNotEqual(g.cover, str(path))
            w.close()
            app.processEvents()

    def test_session_guard(self):
        try:
            from PySide6.QtWidgets import QApplication
            from PySide6.QtTest import QTest
        except ImportError:
            self.skipTest("PySide6 unavailable")
        from rpgrimoire.gui_qt import Window
        import threading

        released = threading.Event()
        app = QApplication.instance() or QApplication([])
        game = library.Game("a", "/sample", "Demo", "rmxp")

        def run(g, cfg):
            released.wait(1)
            g.play_count += 1
            return 0

        with patch.object(library, "load_index", return_value=[game]), patch(
            "rpgrimoire.launcher.run", side_effect=run
        ) as launch, patch.object(library, "save_index"):
            w = Window(config.validate({}))
            w.show()
            app.processEvents()
            with patch.object(w, "error") as error:
                w.play()
                w.play()
                self.assertFalse(w.close())
                error.assert_called_once()
                released.set()
                for i in range(150):
                    if not w.task:
                        break
                    QTest.qWait(10)
                launch.assert_called_once()
                self.assertEqual(game.play_count, 1)
            w.close()
            app.processEvents()
