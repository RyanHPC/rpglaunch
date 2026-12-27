"""Qt Quick interaction smoke checks. Uses an in-memory library only."""
import tests  # noqa: F401  puts src/ on the path
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rpgrimoire import config, library


def focused(view, expression):
    """Evaluate an expression on the focused item inside QML.

    Handing the item itself to Python (activeFocusItem) aborts with a shiboken
    type assertion on some distribution builds of PySide6, so only plain
    strings and numbers cross over.
    """
    from PySide6.QtQml import QQmlExpression
    # The focused item is the deepest one with activeFocus, from the window root down.
    code = '''(function find(i) {
        for (var n = 0; n < i.children.length; n++) {
            var found = find(i.children[n]);
            if (found !== undefined) return found;
        }
        return i.activeFocus ? %s : undefined;
    })(parent)''' % expression
    value = QQmlExpression(view.rootContext(), view.rootObject(), code).evaluate()
    return value[0] if isinstance(value, tuple) else value


def focused_text(view, name):
    return str(focused(view, 'String(i.%s)' % name))


@unittest.skipUnless(os.getenv('QT_QPA_PLATFORM') == 'offscreen', 'offscreen only')
class QuickTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from PySide6.QtWidgets import QApplication
            from rpgrimoire.ui.lumen_window import LibraryWindow
            global lumen_art
            from rpgrimoire.ui import lumen_art
        except ImportError as exc:
            raise unittest.SkipTest(str(exc))
        cls.app = QApplication.instance() or QApplication([])
        cls.window = LibraryWindow

    def setUp(self):
        # A symbol.png of the person running the tests must not change them.
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        isolated = patch.object(config, 'CONFIG_DIR', Path(folder.name))
        isolated.start()
        self.addCleanup(isolated.stop)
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
        from PySide6.QtTest import QTest
        from PySide6.QtQuick import QQuickItem
        from PySide6.QtCore import QPointF
        w = self.w
        w.resize(1200,675)
        w.games = [library.Game(str(i),'/missing',str(i),'rmxp') for i in range(9)]
        # The grid waits for the pointer to rest; the list follows it at once.
        for mode, rest in (('Grid', 220), ('List', 30)):
            w.request(mode)
            w.pick(8)
            w.pick(0)
            QTest.qWait(80)
            view = w.scene.findChild(QQuickItem, 'groveList')
            view.setProperty('contentY', 0)
            columns = view.property('columns')
            for i in (0,1,3,4,7,8):
                # Covers are large: bring rows below the fold into view first.
                top = view.property('step')*(i//columns)
                if i == 7 or top+view.property('step') > view.property('contentY')+view.height():
                    view.setProperty('contentY', min(top, max(0, view.property('contentHeight')-view.height())))
                    QTest.qWait(50)
                x = view.property('cellWidth')*(i%columns+.5)
                y = view.property('step')*(i//columns+.5)-view.property('contentY')
                target = view.mapToScene(QPointF(x,y))
                QTest.mouseMove(w.windowHandle(),target.toPoint())
                QTest.qWait(rest)
                with self.subTest(mode=mode, row=i):
                    self.assertEqual(w.grid.currentRow(),i)
                    self.assertEqual(len(w.grid.selectedItems()),1)

    def test_keyboard(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        w = self.w
        w.resize(1280,820)
        w.games = [library.Game(str(i),'/missing','Game %02d' % i,'rmxp') for i in range(30)]
        w.refresh()
        w.activateWindow()
        view = w.centralWidget()
        view.setFocus()
        w.scene.forceActiveFocus()
        QTest.qWait(80)
        played, opened = [], []
        with patch.object(type(w), 'play', lambda _: played.append(w.current().gid)), \
                patch.object(type(w), 'settings', lambda _, section=None: opened.append(section)):
            def press(key, modifiers=Qt.NoModifier):
                QTest.keyClick(view, key, modifiers)
                QTest.qWait(20)
            press(Qt.Key_Right)
            self.assertEqual(w.grid.currentRow(), 1)
            press(Qt.Key_Down)
            self.assertGreater(w.grid.currentRow(), 2)
            press(Qt.Key_Home)
            press(Qt.Key_Return)
            self.assertEqual(played, ['0'])
            # Return on a focused button presses that button, not Play.
            press(Qt.Key_F, Qt.ControlModifier)
            self.assertTrue(w.scene.property('searching'))
            press(Qt.Key_Tab)
            press(Qt.Key_Return)
            self.assertEqual(played, ['0'])
            # The next control is the menu button; Settings lives inside it.
            self.assertTrue(w.channelsOpen())
            for letter in 'settings':
                press(getattr(Qt, 'Key_' + letter.upper()))
            press(Qt.Key_Return)
            self.assertEqual(played, ['0'])
            self.assertEqual(opened, [None])
            # Pressing a toolbar button leaves the focus on it.
            before = focused_text(view, 'toString()')
            self.assertNotEqual(before, 'None')
            w.request('List')
            self.assertEqual(focused_text(view, 'toString()'), before)
            # The focused grid moves with the arrows too, and a tab keeps the focus.
            from PySide6.QtQuick import QQuickItem
            grid = w.scene.findChild(QQuickItem, 'groveList')
            grid.forceActiveFocus()
            press(Qt.Key_Home)
            press(Qt.Key_Right)
            self.assertEqual(w.grid.currentRow(), 1)
            press(Qt.Key_Backtab, Qt.ShiftModifier)
            for _ in range(20):
                if focused_text(view, 'label') == 'All games':
                    break
                press(Qt.Key_Backtab, Qt.ShiftModifier)
            self.assertEqual(focused_text(view, 'label'), 'All games')
            press(Qt.Key_Return)
            # The button opens the view menu; choosing a shelf hands focus back.
            self.assertTrue(w.channelsOpen())
            press(Qt.Key_Return)
            self.assertFalse(w.channelsOpen())
            self.assertEqual(w.shelf, 'all')
            self.assertEqual(focused_text(view, 'label'), 'All games')
            self.assertEqual(played, ['0'])
            w.scene.forceActiveFocus()
            # Menus: arrows choose and Return confirms without starting a game.
            w.request('order')
            press(Qt.Key_Down)
            press(Qt.Key_Down)
            press(Qt.Key_Return)
            self.assertEqual(w.order, 2)
            self.assertFalse(w.channelsOpen())
            self.assertEqual(played, ['0'])
            press(Qt.Key_K, Qt.ControlModifier)
            for letter in 'favorites':
                press(getattr(Qt, 'Key_' + letter.upper()))
            press(Qt.Key_Return)
            self.assertEqual(w.shelf, 'favorites')
            self.assertEqual(played, ['0'])

    def rows_of(self, name):
        value = self.w.scene.property(name)
        return value.toVariant() if hasattr(value, 'toVariant') else value

    def test_nothing_lost(self):
        # Controls that left the main screen stay reachable from the menus.
        w = self.w
        w.games = [library.Game('x', '/missing', 'Sample', 'rmxp', play_count=1)]
        w.refresh()

        def page(name):
            w.request(name)
            return [row['key'] for row in self.rows_of('channels') if not row['hidden']]
        app = page('palette')
        self.assertEqual(app, ['Search', 'Add folder', 'Scan', 'view', 'Settings', 'Help', 'advanced'])
        advanced = page('advanced')
        view = page('view')
        w.request('close')
        game = page('Game')
        cover = page('cover')
        w.request('close')
        everything = app + advanced + view + game + cover
        self.assertEqual(len(everything), len(set(everything)))
        # Details lives inside Properties; 'Commands' only reopens the menu.
        self.assertEqual(set(everything), set(w.actions()) - {'Commands', 'Details'}
                         | {'view', 'advanced', 'cover', 'engines', 'order'})
        self.assertEqual(game, ['Play', 'Favorite', 'cover', 'Rename', 'Open folder', 'Properties', 'Remove'])
        self.assertEqual(cover, ['Change cover', 'Clear cover', 'Regenerate cover'])
        w.request('view')
        keys = [row['key'] for row in self.rows_of('channels')]
        for name in ('All games', 'Favorites', 'Recently played', 'engines', 'order', 'Grid', 'List'):
            self.assertIn(name, keys)
        w.request('filter:rmxp')
        w.request('view')
        self.assertIn('reset', [row['key'] for row in self.rows_of('channels')])
        w.request('reset')
        self.assertEqual(w.engine, '')
        w.request('Help')
        hints = ' '.join(row['hint'] for row in self.rows_of('channels'))
        for keys in ('Tab', 'Esc', 'Shift+F10', 'Ctrl+K', 'Ctrl+F'):
            self.assertIn(keys, hints)

    def test_grid_names(self):
        from PySide6.QtCore import QPointF
        from PySide6.QtQuick import QQuickItem
        from PySide6.QtTest import QTest
        w = self.w
        long = 'A very long title that cannot possibly fit below one small cover'
        w.games = [library.Game(str(i), '/games/%d/data' % i, long if i == 0 else 'ゲーム %d' % i, 'rmxp')
                   for i in range(21)]
        w.resize(1288, 680)
        w.refresh()
        QTest.qWait(150)

        def walk(item):
            yield item
            for child in item.childItems():
                yield from walk(child)
        view = w.scene.findChild(QQuickItem, 'groveList')
        whole = []
        for name in walk(view):
            if name.objectName() != 'tileName' or not name.isVisible():
                continue
            top = name.mapToItem(view, QPointF(0, 0)).y()
            if top >= 0 and top + name.height() <= view.height():
                whole.append(name)
        # Six whole games, each with one line of text: its title and nothing else.
        self.assertEqual(len(whole), 6)
        self.assertEqual({item.property('text') for item in whole}, {g.title for g in w.rows[:6]})
        self.assertTrue(all(item.property('lineCount') == 1 for item in whole))
        cut = [item for item in whole if item.property('text') == long]
        self.assertTrue(cut and cut[0].property('truncated'))
        self.assertEqual([item.property('text') for item in whole if item.property('font').bold()],
                         [w.current().title])

    def test_symbol(self):
        from PySide6.QtCore import QObject
        from PySide6.QtQuick import QQuickItem
        from PySide6.QtTest import QTest
        w = self.w
        self.assertEqual(w.windowTitle(), 'RPGrimoire')
        mark = w.scene.findChild(QQuickItem, 'mark')
        tick = mark.findChild(QObject, 'markTick')
        w.scene.setProperty('focused', True)
        self.assertTrue(tick.property('running'))
        # The signal never rests: new frames keep coming, none of them repeated.
        seen = []
        mark.frameChanged.connect(lambda: seen.append(mark.property('frame')))
        QTest.qWait(900)
        self.assertGreaterEqual(len(seen), 4)
        self.assertEqual(len(seen), len(set(seen)))
        self.assertNotIn(0, seen)
        # Losing the focus stops it at once on the clean frame.
        w.scene.setProperty('focused', False)
        self.assertFalse(tick.property('running'))
        self.assertEqual(mark.property('frame'), 0)
        # So does "reduce motion".
        w.cfg['ui']['reduce_motion'] = True
        w.refresh()
        w.scene.setProperty('focused', True)
        self.assertFalse(tick.property('running'))
        self.assertEqual(mark.property('frame'), 0)
        # The pictures: transparent background, and the glitch really differs.
        frames = [w.art.requestImage('mark/116x64/%d-c5a5ff' % n, None, None) for n in range(4)]
        self.assertEqual(frames[0].pixelColor(0, 0).alpha(), 0)
        for frame in frames[1:]:
            self.assertNotEqual(frame, frames[0])

    def test_symbol_layer(self):
        # Animated frames are painted above the scene, which is left untouched.
        from PySide6.QtCore import QPointF
        from PySide6.QtQuick import QQuickItem
        from PySide6.QtTest import QTest
        w = self.w
        w.games = [library.Game('s', '/missing', 'Sample', 'rmxp')]
        w.refresh()
        mark = w.scene.findChild(QQuickItem, 'mark')
        picture = next(c for c in mark.childItems() if c.property('source') is not None)
        w.scene.setProperty('focused', True)
        QTest.qWait(250)
        self.assertTrue(w.layer.isVisible())
        self.assertFalse(picture.isVisible())
        source = picture.property('source')
        QTest.qWait(400)
        self.assertEqual(picture.property('source'), source)
        corner = mark.mapToScene(QPointF(0, 0))
        self.assertAlmostEqual(w.layer.x(), corner.x(), delta=1)
        self.assertAlmostEqual(w.layer.y(), corner.y(), delta=1)
        # A menu dims the whole scene, so the scene draws the frames meanwhile.
        w.request('palette')
        QTest.qWait(300)
        self.assertFalse(w.layer.isVisible())
        self.assertTrue(picture.isVisible())
        self.assertGreater(mark.property('frame'), 0)
        w.request('back')
        QTest.qWait(300)
        self.assertTrue(w.layer.isVisible())
        w.scene.setProperty('focused', False)
        self.assertFalse(w.layer.isVisible())
        self.assertTrue(picture.isVisible())

    def test_symbol_rests_while_playing(self):
        import threading
        from PySide6.QtCore import QObject
        from PySide6.QtQuick import QQuickItem
        from PySide6.QtTest import QTest
        from rpgrimoire import launcher
        w = self.w
        game = library.Game('p', '/missing', 'Sample', 'rmxp')
        w.games = [game]
        w.refresh()
        mark = w.scene.findChild(QQuickItem, 'mark')
        tick = mark.findChild(QObject, 'markTick')
        w.scene.setProperty('focused', True)
        over = threading.Event()
        self.addCleanup(over.set)

        def run(played, cfg):
            over.wait(10)
            return 0
        with patch.object(launcher, 'run', run), patch.object(type(w), 'persist', lambda _: None):
            w.play()
            QTest.qWait(150)
            # Even with the focus still here.
            self.assertTrue(w.scene.property('playing'))
            self.assertFalse(tick.property('running'))
            self.assertEqual(mark.property('frame'), 0)
            over.set()
            for _ in range(100):
                QTest.qWait(20)
                if not w.task:
                    break
        self.assertFalse(w.scene.property('playing'))
        self.assertTrue(tick.property('running'))

    def rebuilt(self, folder):
        """A window whose configuration folder is `folder`."""
        # The startup warning is a modal dialog: record it instead of showing it.
        warned = patch.object(self.window, 'error')
        warned.start()
        self.addCleanup(warned.stop)
        with patch.object(config, 'CONFIG_DIR', Path(folder)), \
                patch.object(config, 'PROBLEMS', []), \
                patch.object(library, 'load_index', return_value=[]), \
                patch('warnings.warn'):
            w = self.window(config.validate({}))
            problems = list(config.PROBLEMS)
        self.addCleanup(w.close)
        self.addCleanup(w.deleteLater)
        w.show()
        self.app.processEvents()
        return w, problems

    def test_user_symbol(self):
        from PySide6.QtQuick import QQuickItem
        from PySide6.QtTest import QTest
        from tests.test_symbol import picture, huge_header
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder, 'symbol.png')
            cases = {'absent': None, 'valid': picture(),
                     'corrupt': b'\x89PNG\r\n\x1a\nnot really', 'huge': huge_header()}
            for name, data in cases.items():
                with self.subTest(name):
                    target.unlink(missing_ok=True)
                    if data:
                        target.write_bytes(data)
                    w, problems = self.rebuilt(folder)
                    mark = w.scene.findChild(QQuickItem, 'mark')
                    used = name == 'valid'
                    self.assertEqual(w.art.symbol is not None, used)
                    self.assertEqual(w.scene.property('symbolShape') > 0, used)
                    self.assertEqual(len(problems), name in ('corrupt', 'huge'))
                    shown = w.art.requestImage('mark/%dx%d/0-c5a5ff' % (
                        mark.width(), mark.height()), None, None)
                    eye = lumen_art.mark(int(mark.width()), int(mark.height()), '#c5a5ff')[0]
                    self.assertEqual(shown != eye, used)
                    w.scene.setProperty('focused', True)
                    QTest.qWait(250)
                    self.assertGreater(mark.property('frame'), 0)

    def test_quiet_entries(self):
        w = self.w
        w.games = [library.Game('a', '/games/one/data', 'data', 'rmxp', play_count=1),
                   library.Game('b', '/games/two/data', 'data', 'rmxp', play_count=2)]
        w.refresh()
        rows = self.rows_of('games')
        # Namesakes stay distinguishable through the selected game's folder.
        self.assertEqual({row['hint'] for row in rows}, {'one/', 'two/'})
        self.assertTrue(all(row['unclear'] for row in rows))
        details = sorted(row['info'].splitlines()[0] for row in rows)
        self.assertEqual(details, ['1 play', '2 plays'])

    def test_menu_focus(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        w = self.w
        w.games = [library.Game(str(i), '/missing', 'Game %d' % i, 'rmxp') for i in range(4)]
        w.refresh()
        w.activateWindow()
        view = w.centralWidget()
        view.setFocus()
        w.scene.forceActiveFocus()
        QTest.qWait(80)
        def press(key):
            QTest.keyClick(view, key)
            QTest.qWait(20)
        for _ in range(10):
            press(Qt.Key_Tab)
            if focused_text(view, 'action') == 'view':
                break
        self.assertEqual(focused_text(view, 'action'), 'view')
        press(Qt.Key_Return)
        self.assertTrue(w.channelsOpen())
        press(Qt.Key_Escape)
        self.assertFalse(w.channelsOpen())
        self.assertEqual(focused_text(view, 'action'), 'view')

    def test_rebuild(self):
        # Saving the settings builds a new scene and a new image provider.
        from PySide6.QtTest import QTest
        w = self.w
        w.games = [library.Game(str(i),'/missing','Game %d' % i,'rmxp') for i in range(40)]
        for view in ('list', 'grid', 'list'):
            w.cfg['ui']['view'] = view
            w.build()
            QTest.qWait(80)
            self.assertEqual(w.scene.property('stateInfo').toVariant()['tiles']
                             if hasattr(w.scene.property('stateInfo'), 'toVariant')
                             else w.scene.property('stateInfo')['tiles'], view == 'grid')

    def test_dialog_keyboard(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtQuickWidgets import QQuickWidget
        from rpgrimoire.ui.lumen_fields import Fields
        def tab_to(view, name, done, limit=250):
            for _ in range(limit):
                QTest.keyClick(view, Qt.Key_Tab)
                QTest.qWait(5)
                if done(focused_text(view, name)):
                    return
            self.fail('control not reachable with Tab')
        draft = Fields(self.w, section='appearance')
        draft.show()
        draft.activateWindow()
        QTest.qWait(150)
        view = draft.findChild(QQuickWidget)
        row = "line ? i.line.rowId : ''"
        tab_to(view, row, lambda text: text == 'ui.theme')
        QTest.keyClick(view, Qt.Key_Return)      # opens the list
        QTest.qWait(60)
        QTest.keyClick(view, Qt.Key_Down)
        QTest.keyClick(view, Qt.Key_Return)
        QTest.qWait(60)
        self.assertEqual(draft.form.draft['ui']['theme'], 'light')
        # The same row still has the focus.
        self.assertEqual(focused_text(view, row), 'ui.theme')
        tab_to(view, 'label', lambda text: text == 'Cancel')
        QTest.keyClick(view, Qt.Key_Return)      # unsaved: it asks first
        QTest.qWait(150)
        self.assertTrue(draft.isVisible())
        self.assertEqual(focused_text(view, 'label'), 'Keep editing')
        QTest.keyClick(view, Qt.Key_Left)
        self.assertEqual(focused_text(view, 'label'), 'Discard')
        QTest.keyClick(view, Qt.Key_Return)
        QTest.qWait(250)
        self.assertFalse(draft.isVisible())
        dialog = self.w.entry_dialog(self.w, [library.Game('x','/missing','Sample','rmxp')], True)
        dialog.show()
        dialog.activateWindow()
        QTest.qWait(80)
        view = dialog.findChild(QQuickWidget)
        tab_to(view, 'height', lambda height: height == '61')
        QTest.keyClick(view, Qt.Key_Space)
        self.assertEqual([ix.row() for ix in dialog.items.selectedIndexes()], [0])
        dialog.reject()

    def test_art(self):
        import tempfile
        from pathlib import Path
        from PySide6.QtGui import QImage, QColor
        from rpgrimoire import covers
        from rpgrimoire.ui import lumen_art
        with tempfile.TemporaryDirectory() as tmp:
            cover, plain = Path(tmp, 'cover.png'), Path(tmp, 'plain.png')
            image = QImage(4, 2, QImage.Format_RGB32)
            image.fill(QColor('#ff0000'))
            image.setPixelColor(0, 0, QColor('#0000ff'))
            self.assertTrue(image.save(str(cover)))
            plain.write_bytes(covers.placeholder('Some Game'))
            self.assertEqual(lumen_art.probe(str(cover), 'x')[:2], (4, 2))
            # The generated gradient and unreadable files count as "no cover".
            self.assertIsNone(lumen_art.probe(str(plain), 'Some Game'))
            self.assertIsNone(lumen_art.probe(str(plain), 'Renamed folder'))
            self.assertIsNone(lumen_art.probe(str(Path(tmp, 'gone.png')), 'x'))
            art = self.w.art
            big = art.requestImage('art/16x8/' + lumen_art.key(str(cover), 1, 'T', ''), None, None)
            self.assertEqual((big.width(), big.height()), (16, 8))
            self.assertEqual(big.pixelColor(3, 3).name(), '#0000ff')
            self.assertEqual(big.pixelColor(4, 3).name(), '#ff0000')
            for kind in ('art', 'tile', 'ambient'):
                for path in ('', str(plain.with_name('gone.png'))):
                    got = art.requestImage(kind + '/120x90/' + lumen_art.key(path, 0, '夢 \udcff', 'XP'), None, None)
                    self.assertEqual((got.width(), got.height()), (120, 90))
            self.assertEqual(art.requestImage('nonsense', None, None).width(), 1)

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
        from rpgrimoire.ui.lumen_fields import Fields
        w = self.w
        draft = Fields(w, section='shortcuts')
        draft.show()
        self.app.processEvents()
        keys = next(p for p in draft.form.pages() if p['id'] == 'shortcuts')['ids']
        self.assertEqual(len(keys), len(config.shortcuts.DEFAULTS))
        self.assertTrue(all(draft.form.row(k)['kind'] == 'key' for k in keys))
        draft.act('ui.reduce_motion', 'pick', '1')
        self.assertNotEqual(draft.form.draft['ui']['reduce_motion'], w.cfg['ui']['reduce_motion'])
        draft.reject()
        prop = Fields(w, library.Game('x','/missing','Sample','rmxp'))
        self.assertFalse(prop.form.chosen('profile.runner'))
        prop.act('profile.runner', 'pick', '1')
        self.assertEqual(prop.form.profile['runner'], 'mkxpz')
        prop.reject()
