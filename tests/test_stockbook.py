"""Interaction checks of the stockbook interface. Uses an in-memory library only."""
import os
import unittest
from unittest.mock import patch

from rpglaunch import config, library


def games(n):
    return [library.Game(str(i), '/missing', 'Test ' + str(i), 'rmxp', favorite=i == 2) for i in range(n)]


@unittest.skipUnless(os.getenv('QT_QPA_PLATFORM') == 'offscreen', 'offscreen only')
class StockbookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from PySide6.QtWidgets import QApplication
            from rpglaunch.gui_qt import Window
        except ImportError as exc:
            raise unittest.SkipTest(str(exc))
        cls.app = QApplication.instance() or QApplication([])
        cls.window = Window

    def setUp(self):
        with patch.object(library, 'load_index', return_value=[]):
            self.w = self.window(config.validate({}))
        self.w.show()
        self.app.processEvents()
        self.addCleanup(self.w.close)
        self.addCleanup(self.w.deleteLater)

    def fill(self, n):
        self.w.games = games(n)
        self.w.refresh()
        self.app.processEvents()

    def shown(self):
        from rpglaunch.ui.widgets import ROLE
        return [self.w.grid.item(i).data(ROLE) for i in range(self.w.grid.count())]

    def test_catalog(self):
        w = self.w
        self.assertIsNone(w.current())
        self.fill(5)
        w.grid.setCurrentRow(2)
        self.assertIs(w.current(), w.games[2])
        self.assertEqual(len(w.grid.selectedItems()), 1)
        menu = w.game_menu()
        labels = [a.text().split('\t')[0] for a in menu.actions() if not a.isSeparator()]
        self.assertEqual(labels, list(w.actions())[:9] + ['Details'])
        menu.deleteLater()
        w.actions()['Favorites']()
        self.assertEqual(self.shown(), ['2'])
        w.actions()['List']()
        self.assertFalse(w.tiles)
        w.actions()['All games']()
        w.actions()['Search']()
        w.search.setText('test 4')
        self.assertEqual(self.shown(), ['4'])
        w.reset_filter()
        w.actions()['Grid']()
        w.sort.setCurrentIndex(4)
        self.assertEqual(len(self.shown()), 5)
        self.assertTrue(w.tiles)

    def test_single_hover(self):
        from PySide6.QtTest import QTest
        w = self.w
        w.resize(1200, 760)
        self.fill(30)
        QTest.qWait(80)
        for row in (1, 0, 3, 4, 28, 29):
            item = w.grid.item(row)
            if row >= 28:
                w.grid.scrollToItem(item)
                QTest.qWait(30)
            QTest.mouseMove(w.grid.viewport(), w.grid.visualItemRect(item).center())
            QTest.qWait(w.grid.rest.interval() + 80)
            self.assertEqual(w.grid.currentRow(), row)
            self.assertEqual(len(w.grid.selectedItems()), 1)
        # Hovering never breaks up a multiple selection.
        w.grid.selectAll()
        QTest.mouseMove(w.grid.viewport(), w.grid.visualItemRect(w.grid.item(28)).center())
        QTest.qWait(w.grid.rest.interval() + 80)
        self.assertEqual(len(w.grid.selectedItems()), 30)

    def test_restore_selection(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        dialog = self.w.entry_dialog(self.w, [library.Game('x', '/missing', 'Sample', 'rmxp')], True)
        dialog.show()
        QTest.qWait(80)
        center = dialog.items.visualItemRect(dialog.items.item(0)).center()
        QTest.mouseClick(dialog.items.viewport(), Qt.LeftButton, Qt.NoModifier, center)
        self.assertEqual([ix.row() for ix in dialog.items.selectedIndexes()], [0])
        dialog.reject()

    def test_draft(self):
        from PySide6.QtWidgets import QComboBox, QKeySequenceEdit
        from rpglaunch.ui.settings import Settings, Properties, GROUPS
        w = self.w
        opened = []
        with patch.object(Settings, 'exec', lambda dialog: opened.append(dialog) or 0):
            w.settings('shortcuts')
        draft = opened[0]
        self.assertEqual(list(GROUPS.values())[draft.nav.currentRow()], 'shortcuts')
        self.assertEqual(len(draft.findChildren(QKeySequenceEdit)), len(config.shortcuts.DEFAULTS))
        draft.editors['ui', 'reduce_motion'].click()
        self.assertNotEqual(draft.draft['ui']['reduce_motion'], w.cfg['ui']['reduce_motion'])
        draft.reject()
        prop = Properties(w, library.Game('x', '/missing', 'Sample', 'rmxp'))
        check = prop.fields[0][2]
        editor = check.parentWidget().findChild(QComboBox)
        self.assertFalse(editor.isEnabled())
        check.click()
        self.assertTrue(editor.isEnabled())
        prop.reject()

    def test_escape_steps_back(self):
        w = self.w
        self.fill(5)
        w.actions()['Details']()
        w.actions()['Favorites']()
        w.search.setText('test')
        w.escape()
        self.assertFalse(w.views[2].isChecked())
        self.assertEqual(w.shelf, 'favorites')
        w.escape()
        self.assertEqual((w.shelf, w.search.text(), len(self.shown())), ('all', '', 5))

    def test_keyboard_reaches_every_control(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication
        w = self.w
        self.fill(3)
        w.activateWindow()
        w.search.setFocus()
        seen = set()
        for _ in range(40):
            focused = QApplication.focusWidget()
            seen.add(focused)
            QTest.keyClick(focused, Qt.Key_Tab)
        controls = [w.search, w.addButton, w.scan, w.commandButton, w.settingsButton,
                    w.engines, w.sort, w.grid, w.launch, w.star, w.propertiesButton,
                    w.moreButton, *w.views, *w.navigation.values()]
        missing = [c.accessibleName() for c in controls if c not in seen]
        self.assertEqual(missing, [])
        w.views[2].setFocus()
        QTest.keyClick(w.views[2], Qt.Key_Return)
        self.assertTrue(w.views[2].isChecked())

    def test_any_window_size(self):
        from PySide6.QtCore import QPoint, QRect
        from PySide6.QtTest import QTest
        w = self.w
        self.fill(12)
        for size in ((340, 420), (440, 820), (800, 600), (1920, 480), (1440, 900)):
            w.resize(*size)
            QTest.qWait(60)
            with self.subTest(size=size):
                self.assertEqual((w.width(), w.height()), size)
                frame = w.rect()
                for control in (w.search, w.settingsButton, w.commandButton, w.sort,
                                w.launch, w.moreButton):
                    box = QRect(control.mapTo(w, QPoint()), control.size())
                    self.assertTrue(frame.contains(box), (control.accessibleName(), box))

    def test_cover_states(self):
        import tempfile
        from pathlib import Path
        from rpglaunch import covers
        from rpglaunch.ui import thumbs
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(config, 'COVER_DIR', Path(tmp)), patch.object(config, 'CACHE_DIR', Path(tmp)):
            generated = Path(tmp) / 'none.png'
            generated.write_bytes(covers.placeholder('Some game'))
            for size in ((100, 120), (400, 500)):
                self.assertTrue(thumbs.decode(str(generated), *size, fit=True).isNull())
            small = Path(tmp) / 'art.png'
            art = thumbs.QImage(40, 30, thumbs.QImage.Format_RGB32)
            art.fill(0xff123456)
            self.assertTrue(art.save(str(small)))
            image = thumbs.decode(str(small), 180, 240, fit=True)
            # The whole picture, enlarged by a whole factor so pixels stay square.
            self.assertEqual((image.width(), image.height()), (160, 120))


if __name__ == '__main__':
    unittest.main()
