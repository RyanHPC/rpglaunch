"""Qt Quick interaction smoke checks. Uses an in-memory library only."""
import os
import unittest
from unittest.mock import patch

from rpglaunch import config, library


@unittest.skipUnless(os.getenv('QT_QPA_PLATFORM') == 'offscreen', 'offscreen only')
class QuickTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from PySide6.QtWidgets import QApplication
            from rpglaunch.ui.lumen_window import LibraryWindow
        except ImportError as exc:
            raise unittest.SkipTest(str(exc))
        cls.app = QApplication.instance() or QApplication([])
        cls.window = LibraryWindow

    def setUp(self):
        with patch.object(library, 'load_index', return_value=[]):
            self.w = self.window(config.validate({}))
        self.w.show()
        self.app.processEvents()
        self.addCleanup(self.w.close)
        self.addCleanup(self.w.deleteLater)

    def test_catalog(self):
        w = self.w
        self.assertIsNone(w.current())
        w.games = [library.Game(str(i), '/missing', 'Test '+str(i), 'rmxp', favorite=i==2) for i in range(5)]
        w.refresh()
        w.request('pick', 2)
        self.assertIs(w.current(), w.games[2])
        self.assertEqual(len(w.grid.selectedItems()),1)
        w.request('Game')
        self.assertTrue(w.channelsOpen())
        w.request('back')
        w.request('Favorites')
        self.assertEqual(w.rows,[w.games[2]])
        w.request('List')
        self.assertFalse(w.tiles)
        w.request('All games')
        w.request('Search')
        w.request('query:test 4')
        self.assertEqual(w.rows,[w.games[4]])
        w.request('reset')
        w.request('Grid')
        w.request('sort:4')
        self.assertEqual(len(w.rows),5)
        self.assertTrue(w.tiles)
        self.app.processEvents()

    def test_single_hover(self):
        from PySide6.QtCore import QPoint
        from PySide6.QtTest import QTest
        w = self.w
        w.resize(1200,675)
        w.games = [library.Game(str(i),'/missing',str(i),'rmxp') for i in range(9)]
        w.refresh()
        QTest.qWait(80)
        from PySide6.QtQuick import QQuickItem
        from PySide6.QtCore import QPointF
        view = w.scene.findChild(QQuickItem, 'groveList')
        for i in (0,1,3,4,7,8):
            if i == 7:
                view.setProperty('contentY',view.property('contentHeight')-view.height())
                QTest.qWait(50)
            y = view.property('step')*(i+.5)-view.property('contentY')
            target = view.mapToScene(QPointF(view.width()/2,y))
            QTest.mouseMove(w.windowHandle(),target.toPoint())
            QTest.qWait(30)
            self.assertEqual(w.grid.currentRow(),i)
            self.assertEqual(len(w.grid.selectedItems()),1)

    def test_restore_selection(self):
        from PySide6.QtCore import Qt, QPoint
        from PySide6.QtTest import QTest
        dialog = self.w.entry_dialog(self.w,[library.Game('x','/missing','Sample','rmxp')],True)
        dialog.show()
        QTest.qWait(80)
        QTest.mouseClick(dialog.windowHandle(),Qt.LeftButton,Qt.NoModifier,QPoint(122,131))
        self.assertEqual([ix.row() for ix in dialog.items.selectedIndexes()],[0])
        dialog.reject()

    def test_draft(self):
        from rpglaunch.ui.lumen_fields import Fields
        from PySide6.QtWidgets import QKeySequenceEdit
        w = self.w
        draft = Fields(w, section='shortcuts')
        draft.show()
        self.app.processEvents()
        self.assertEqual(sum(isinstance(c[0],QKeySequenceEdit) for c in draft.controls),len(config.shortcuts.DEFAULTS))
        ix = next(i for i,c in enumerate(draft.controls) if c[0] is draft.form.editors['ui','reduce_motion'])
        draft.update_value(ix,'toggle','')
        self.assertNotEqual(draft.form.draft['ui']['reduce_motion'],w.cfg['ui']['reduce_motion'])
        draft.reject()
        prop = Fields(w, library.Game('x','/missing','Sample','rmxp'))
        prop.update_value(0,'override','')
        self.assertTrue(prop.controls[0][0].isEnabled())
        prop.reject()
