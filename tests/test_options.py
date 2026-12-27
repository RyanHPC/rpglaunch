"""Menus, Settings and Properties: nothing lost, Automatic, saving and keys.

No activeFocusItem() and no focused QML item ever crosses into Python: the
helpers from test_lumen evaluate strings inside QML.
"""
import tests  # noqa: F401  puts src/ on the path
import ast
import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rpgrimoire import config, library, shortcuts
from rpgrimoire.ui import options
from rpgrimoire.ui.strings import PT
from tests.test_lumen import focused_text

# Never had a control on screen: they live in config.json only.
JSON_ONLY = {'.profiles', '.mkxpz_urls', '.nwjs_version', '.nwjs_mv_version', '.video', '.cheats',
             '.preferred', '.audio', '.easyrpg', '.runner_paths', '.movies', '.casefix', '.wine',
             '.mkxp', '.ui', 'ui.shortcuts'}


class Catalog(unittest.TestCase):
    def test_every_setting_has_a_place(self):
        expected = set()
        for key, value in config.DEFAULTS.items():
            expected.add('.' + key)
            if isinstance(value, dict) and key not in ('video', 'profiles'):
                expected |= {key + '.' + sub for sub in value}
        expected -= JSON_ONLY
        expected |= {'shortcuts.' + name for name in shortcuts.DEFAULTS}
        shown = [o for page in options.SETTINGS_PAGES for o in page[6] if not o.startswith('tool.')]
        self.assertEqual(len(shown), len(set(shown)), 'an option is listed twice')
        self.assertEqual(set(shown), expected)

    def test_two_languages(self):
        for option, (_, en, pt, help_en, help_pt) in options.OPTIONS.items():
            with self.subTest(option):
                self.assertTrue(en and pt and help_en and help_pt)
                self.assertLessEqual(len(help_en), 70, 'keep the sentence short')
        for page in options.SETTINGS_PAGES:
            self.assertTrue(all(page[2:6]))
            self.assertIn(page[1], ('basic', 'advanced'))
        source = Path(options.__file__).parent
        for name in ('forms.py', 'lumen_fields.py', 'lumen_window.py'):
            for node in ast.walk(ast.parse((source / name).read_text(encoding='utf-8'))):
                if (isinstance(node, ast.Call) and getattr(node.func, 'attr', getattr(node.func, 'id', '')) == 'T'
                        and node.args and isinstance(node.args[0], ast.Constant)):
                    with self.subTest(file=name, text=node.args[0].value):
                        self.assertIn(node.args[0].value, PT)


def buttons(view):
    """(label, left, top, width, height) of every visible button, read inside QML
    so that no item, focused or not, is ever handed to Python."""
    from PySide6.QtQml import QQmlExpression
    code = '''JSON.stringify((function walk(i, out) {
        if (i.visible && i.width > 0 && typeof i.label === "string") {
            var p = i.mapToItem(null, 0, 0); out.push([i.label, p.x, p.y, i.width, i.height]) }
        for (var n = 0; n < i.children.length; n++) walk(i.children[n], out);
        return out })(parent, []))'''
    value = QQmlExpression(view.rootContext(), view.rootObject(), code).evaluate()
    return json.loads(value[0] if isinstance(value, tuple) else value)


@unittest.skipUnless(os.getenv('QT_QPA_PLATFORM') == 'offscreen', 'offscreen only')
class Screens(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from PySide6.QtWidgets import QApplication
            from rpgrimoire.ui.lumen_window import LibraryWindow
        except ImportError as exc:
            raise unittest.SkipTest(str(exc))
        cls.app = QApplication.instance() or QApplication([])
        cls.window = LibraryWindow

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for name, value in (('CONFIG_DIR', self.folder), ('CONFIG_FILE', self.folder / 'config.json'),
                            ('LIBRARY_FILE', self.folder / 'library.json'),
                            ('LOG_FILE', self.folder / 'log')):
            isolated = patch.object(config, name, value)
            isolated.start()
            self.addCleanup(isolated.stop)
        isolated = patch.object(config, 'ensure_dirs')
        isolated.start()
        self.addCleanup(isolated.stop)
        for name, value in (('PROBLEMS', []),):      # startup warnings open a modal
            isolated = patch.object(config, name, value)
            isolated.start()
            self.addCleanup(isolated.stop)
        self.game = library.Game('g', '/missing', 'Burial Engine', 'rm2k')
        with patch.object(library, 'load_index', return_value=[]):
            self.w = self.window(config.validate({}))
        self.w.games = [self.game]
        self.w.refresh()
        self.w.show()
        self.app.processEvents()
        self.addCleanup(self.w.close)
        self.addCleanup(self.w.deleteLater)

    def open(self, game=None, section=None):
        from PySide6.QtTest import QTest
        from PySide6.QtQuickWidgets import QQuickWidget
        from rpgrimoire.ui.lumen_fields import Fields
        dialog = Fields(self.w, game=game, section=section)
        dialog.show()
        dialog.activateWindow()
        QTest.qWait(200)
        self.addCleanup(dialog.reject)
        return dialog, dialog.findChild(QQuickWidget)

    def press(self, view, key, modifiers=None, wait=40):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        QTest.keyClick(view, key, modifiers or Qt.NoModifier)
        QTest.qWait(wait)

    def scene(self, name):
        value = self.w.scene.property(name)
        return value.toVariant() if hasattr(value, 'toVariant') else value

    def test_menu_levels(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        w = self.w
        w.activateWindow()
        view = w.centralWidget()
        view.setFocus()
        w.request('Game')
        QTest.qWait(50)
        rows = self.scene('channels')
        self.assertEqual((rows[0]['key'], self.scene('menuIndex')), ('Play', 0))
        self.assertTrue(rows[-1]['key'] == 'Remove' and rows[-1]['danger'] and rows[-1]['line'])
        self.press(view, Qt.Key_Down)
        self.press(view, Qt.Key_Down)
        self.press(view, Qt.Key_Right)                 # into Cover
        self.assertEqual(self.scene('caption'), 'Cover')
        self.press(view, Qt.Key_Escape)                # one level back, same row
        self.assertEqual(self.scene('caption'), 'Burial Engine')
        self.assertEqual(self.scene('menuIndex'), 2)
        self.press(view, Qt.Key_Escape)
        self.assertFalse(w.channelsOpen())
        # Commands > View > Engine, then out one page at a time.
        for action in ('palette', 'view', 'engines'):
            w.request(action)
        for caption in ('View', 'Commands'):
            self.press(view, Qt.Key_Escape)
            self.assertEqual(self.scene('caption'), caption)
        self.press(view, Qt.Key_Escape)
        self.assertFalse(w.channelsOpen())
        # Typing finds what sits under Advanced.
        opened = []
        with patch.object(type(w), 'cheat_diagnostics', lambda _: opened.append(1)):
            w.request('palette')
            QTest.qWait(40)
            for letter in 'diag':
                self.press(view, getattr(Qt, 'Key_' + letter.upper()), wait=10)
            self.press(view, Qt.Key_Return)
        self.assertEqual(opened, [1])

    def test_first_run_folder_is_not_automatic(self):
        # Without a config file, load() must not hand out the defaults themselves.
        before = copy.deepcopy(config.DEFAULTS)
        cfg = config.load()
        cfg['library_paths'].append('/games/new')
        cfg['ui']['theme'] = 'light'
        self.assertEqual(config.DEFAULTS, before)

    def test_saving_untouched_settings_changes_nothing(self):
        saved = {'ui': {'accent': 'mint', 'cover_w': 222, 'shortcuts': {'Search': 'Ctrl+J'}},
                 'easyrpg': {'encoding': 'cp932'}, 'wine': {'locale': 'ja_JP.utf8'},
                 'library_paths': ['/a;b', '/c'], 'my_note': [1],
                 'profiles': {'g': {'runner': '', 'env': {'A': 'x y'}, 'mkxp': {'zeus': False}}}}
        config.CONFIG_FILE.write_text(json.dumps(saved))
        self.w.cfg = config.load()
        before = copy.deepcopy(dict(self.w.cfg))
        for game in (None, self.game):
            dialog, _ = self.open(game)
            self.assertFalse(dialog.form.dirty())
            dialog.save()
            self.assertEqual(dict(config.load()), before)

    def test_automatic_and_chosen(self):
        dialog, _ = self.open()
        form = dialog.form
        row = form.row('ui.theme')
        self.assertTrue(row['auto'])
        self.assertEqual(row['value'], 'Automatic · Dark')
        self.assertNotIn('Dark', row['options'][1:])
        dialog.act('ui.theme', 'pick', '1')
        self.assertEqual(form.row('ui.theme')['value'], 'Light')
        self.assertEqual([b['id'] for b in form.row('ui.theme')['buttons']], ['reset'])
        dialog.act('ui.theme', 'reset', '')
        self.assertFalse(form.dirty())
        # A list value is edited item by item, and bad input blocks saving.
        dialog.act('mkxp.font_sub', 'add', 'no arrow')
        dialog.save()
        self.assertTrue(dialog.isVisible())
        dialog.act('mkxp.font_sub', 'add', 'Arial>Open Sans')
        self.assertEqual(form.draft['mkxp']['font_sub'], ['Arial>Open Sans'])
        dialog.act('mkxp.font_sub', 'remove', '0')
        self.assertFalse(form.dirty())

    def test_properties(self):
        dialog, view = self.open(self.game)
        self.assertEqual(dialog.windowTitle(), 'Properties — Burial Engine')
        self.assertEqual(dialog.pane.property('heading'), 'Burial Engine')
        form = dialog.form
        self.assertEqual(form.row('profile.env')['value'], 'Automatic · none')
        dialog.act('profile.env', 'add', 'bad name=1')
        self.assertIn('profile.env', form.errors)
        dialog.act('profile.env', 'add', 'LANG=ja_JP.UTF-8')
        dialog.act('easyrpg.encoding', 'pick', '1')
        dialog.act('cheats.enable_cheats', 'pick', '1')
        dialog.act('info.memo', 'write', 'hello')
        dialog.save()
        profile = config.load()['profiles']['g']
        self.assertEqual(profile, {'env': {'LANG': 'ja_JP.UTF-8'}, 'easyrpg': {'encoding': '932'},
                                   'cheats': {'enable_cheats': True}})
        self.assertEqual(self.game.memo, 'hello')
        # And back to automatic: the keys leave the file.
        dialog, _ = self.open(self.game)
        for option in ('profile.env', 'easyrpg.encoding', 'cheats.enable_cheats'):
            dialog.act(option, 'reset', '')
        dialog.save()
        self.assertEqual(config.load()['profiles']['g'], {})

    def test_per_game_soundfont_can_ignore_the_general_one(self):
        self.w.cfg = config.validate({'soundfont': '/general.sf2'})
        dialog, _ = self.open(self.game)
        buttons = lambda: [b['id'] for b in dialog.form.row('.soundfont')['buttons']]
        self.assertIn('blank', buttons())
        dialog.act('.soundfont', 'blank', '')
        self.assertEqual(dialog.form.profile['soundfont'], '')
        self.assertIn('reset', buttons())
        self.assertNotIn('blank', buttons())

    def test_typing_in_fields(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        dialog, view = self.open(section='wine')
        row = '''String((function(x) { while (x) { if (x.line) return x.line.rowId;
                 if (x.rowId !== undefined) return x.rowId; x = x.parent } return "" })(i))'''
        from tests.test_lumen import focused

        def go(option):
            for _ in range(60):
                self.press(view, Qt.Key_Tab, wait=10)
                if str(focused(view, row)) == option:
                    return
            self.fail(option)

        def type_(text):
            for char in text:
                QTest.keyClick(view, char)
                QTest.qWait(3)
        # Typing through a value equal to the default must not wipe the field.
        go('wine.prefix')
        dialog.form.set('wine.prefix', '')
        default = str(config.WINEPREFIX)
        type_(default + '2')
        self.assertEqual(dialog.form.draft['wine']['prefix'], default + '2')
        self.assertEqual(focused_text(view, 'text'), default + '2')
        # A number, then back to automatic with the keyboard.
        dialog.pane.setProperty('page', 'appearance')
        QTest.qWait(60)
        dialog.pane.focusNavigation()
        go('ui.cover_w')                 # the minus button
        self.press(view, Qt.Key_Tab)     # the field
        self.press(view, Qt.Key_A, Qt.ControlModifier)
        type_('250')
        self.assertEqual(dialog.form.draft['ui']['cover_w'], 250)
        self.press(view, Qt.Key_Tab)     # plus
        self.press(view, Qt.Key_Tab)     # Use automatic
        self.assertEqual(focused_text(view, 'label'), 'Use automatic')
        self.press(view, Qt.Key_Return, wait=150)
        self.assertEqual(dialog.form.draft['ui']['cover_w'], 180)
        self.assertEqual(focused_text(view, 'text'), '180')
        # A list is filled with Enter and the box empties for the next item.
        dialog.pane.setProperty('page', 'media')
        QTest.qWait(60)
        dialog.pane.focusNavigation()
        go('audio.force')
        type_('Audio/BGM/a.ogg')
        self.press(view, Qt.Key_Return, wait=100)
        self.assertEqual(dialog.form.draft['audio']['force'], ['Audio/BGM/a.ogg'])
        self.assertEqual(focused_text(view, 'text'), '')
        # Typed but not added: Save keeps it.
        type_('b.ogg')
        self.press(view, Qt.Key_S, Qt.ControlModifier, wait=300)
        self.assertEqual(config.load()['audio']['force'], ['Audio/BGM/a.ogg', 'b.ogg'])

    def test_leaving_without_saving(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        dialog, view = self.open()
        dialog.act('ui.theme', 'pick', '1')
        self.press(view, Qt.Key_Escape, wait=150)
        self.assertTrue(dialog.isVisible())
        self.assertEqual(focused_text(view, 'label'), 'Keep editing')
        self.press(view, Qt.Key_Escape, wait=150)       # one level: only the question
        self.assertTrue(dialog.isVisible())
        dialog.close()                                  # the window's close button
        QTest.qWait(150)
        self.assertTrue(dialog.isVisible())
        dialog.act('', 'answer', 'save')
        QTest.qWait(250)
        self.assertFalse(dialog.isVisible())
        self.assertEqual(config.load()['ui']['theme'], 'light')

    def test_escape_levels_and_search(self):
        from PySide6.QtCore import Qt
        dialog, view = self.open()
        self.press(view, Qt.Key_F, Qt.ControlModifier)
        for letter in 'zeus':
            self.press(view, getattr(Qt, 'Key_' + letter.upper()), wait=10)
        shown = dialog.pane.property('shown')
        shown = shown.toVariant() if hasattr(shown, 'toVariant') else shown
        self.assertEqual(shown, ['mkxp.zeus'])
        self.press(view, Qt.Key_Escape, wait=100)       # clears the search
        self.assertTrue(dialog.isVisible())
        self.press(view, Qt.Key_Escape, wait=300)
        self.assertFalse(dialog.isVisible())

    def test_record_shortcut(self):
        from PySide6.QtCore import Qt
        dialog, view = self.open(section='shortcuts')
        # Tab from the page selector reaches the shortcuts in order.
        for _ in range(8):
            self.press(view, Qt.Key_Tab)
            if focused_text(view, 'label') == 'Automatic · Ctrl+K':
                break
        self.press(view, Qt.Key_Return)                 # record "Commands"
        self.assertEqual(dialog.pane.property('recording'), 'shortcuts.Commands')
        self.press(view, Qt.Key_F, Qt.ControlModifier, wait=150)
        self.assertEqual(focused_text(view, 'label'), 'Cancel')
        dialog.act('', 'answer', 'yes')
        keys = dialog.form.draft['ui']['shortcuts']
        self.assertEqual((keys['Commands'], keys['Search']), ('Ctrl+F', 'Ctrl+K'))

    def test_mouse_and_exec(self):
        # The closing fade must not break exec(), and a click works like a key.
        from PySide6.QtCore import Qt, QTimer, QPoint
        from PySide6.QtTest import QTest
        from PySide6.QtQuickWidgets import QQuickWidget
        from rpgrimoire.ui.lumen_fields import Fields
        dialog = Fields(self.w)

        def click(label):
            view = dialog.findChild(QQuickWidget)
            _, left, top, width, height = next(b for b in buttons(view) if b[0] == label)
            QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier,
                             QPoint(int(left + width / 2), int(top + height / 2)))

        def use():
            dialog.act('ui.accent', 'pick', '1')
            QTest.qWait(50)
            click('Save')
        QTimer.singleShot(250, use)
        QTimer.singleShot(5000, dialog, dialog.reject)    # never hang the suite
        self.assertEqual(dialog.exec(), 1)
        self.assertEqual(config.load()['ui']['accent'], 'mint')

    def test_widget_fallback_asks_too(self):
        from PySide6.QtWidgets import QMessageBox
        from rpgrimoire.gui_qt import Window
        from rpgrimoire.ui.settings import Properties, Settings
        with patch.object(library, 'load_index', return_value=[]):
            w = Window(config.validate({'profiles': {'g': {'args': '-a', 'env': {'A': '1'}}}}))
        self.addCleanup(w.close)
        for dialog in (Settings(w), Properties(w, self.game)):
            with patch.object(QMessageBox, 'question', return_value=QMessageBox.No) as ask:
                dialog.show()
                self.assertFalse(dialog.dirty())
                if isinstance(dialog, Properties):
                    dialog.memo.setText('new')
                else:
                    dialog.editors['ui', 'maximized'].click()
                dialog.request_close()
                ask.assert_called_once()
                self.assertTrue(dialog.isVisible())
            dialog.reject()

    def test_every_page_fits_a_small_window(self):
        from PySide6.QtTest import QTest
        footer = {'Save', 'Cancel', 'Reset page', 'Reset all', 'Salvar', 'Cancelar',
                  'Restaurar página', 'Restaurar tudo'}
        for language in ('en', 'pt-BR'):
            self.w.cfg['ui']['language'] = language
            for game in (None, self.game):
                dialog, view = self.open(game)
                dialog.resize(520, 420)
                for page in dialog.form.pages():
                    dialog.pane.setProperty('page', page['id'])
                    QTest.qWait(30)
                    found = buttons(view)
                    fixed = [b for b in found if b[0] in footer]
                    self.assertEqual(len(fixed), 4 if game is None else 2)
                    for label, left, top, width, height in found:
                        with self.subTest(page=page['id'], label=label):
                            self.assertGreaterEqual(left, -1)
                            self.assertLessEqual(left + width, view.width() + 1)
                    for i, (label, left, top, width, height) in enumerate(fixed):
                        with self.subTest(page=page['id'], label=label, language=language):
                            self.assertLessEqual(top + height, view.height())
                            for other, x, y, w, h in fixed[i + 1:]:
                                self.assertFalse(left < x + w and x < left + width
                                                 and top < y + h and y < top + height, other)
                dialog.reject()
                QTest.qWait(150)

    def test_tab_reaches_every_option_and_shows_it(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from tests.test_lumen import focused
        # The row that owns the focused control, and whether it is on screen.
        code = '''String((function(x) {
            var item = x, row = "", shown = x.visible && x.width > 0;
            while (x) {
                if (!row && x.line) row = x.line.rowId;
                else if (!row && x.rowId !== undefined) row = x.rowId;
                // Every scrolled area above it must have it inside.
                if (x !== item && x.contentY !== undefined && x.contentHeight !== undefined) {
                    var y = item.mapToItem(x, 0, 0).y;
                    if (y < 0 || y + item.height > x.height + 1) shown = false;
                }
                x = x.parent;
            }
            return row + "|" + (shown ? 1 : 0);
        })(i))'''
        for game in (None, self.game):
            dialog, view = self.open(game)
            dialog.resize(520, 420)
            for page in dialog.form.pages():
                dialog.pane.setProperty('page', page['id'])
                QTest.qWait(40)
                dialog.pane.focusNavigation()
                wanted = {o for o in page['ids'] if dialog.form.row(o)['kind'] != 'info'
                          or o == 'info.path'}
                reached = set()
                for _ in range(len(wanted) * 7 + 8):
                    self.press(view, Qt.Key_Tab, wait=5)
                    row, shown = str(focused(view, code)).split('|')
                    if row:
                        reached.add(row)
                        with self.subTest(page=page['id'], row=row):
                            self.assertEqual(shown, '1', 'the focused control is off screen')
                    if wanted <= reached:
                        break
                with self.subTest(page=page['id']):
                    self.assertEqual(wanted - reached, set())

    def test_tools_and_file_buttons(self):
        from PySide6.QtCore import QCoreApplication
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QFileDialog
        from rpgrimoire import provision
        config.LOG_FILE.write_text('a line')
        dialog, _ = self.open(section='tools')
        target = self.folder / 'export.json'
        dialog.act('ui.theme', 'pick', '1')
        with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(target), '')):
            dialog.act('tool.export', 'run', '')
        self.assertEqual(json.loads(target.read_text())['ui']['theme'], 'light')
        dialog.act('ui.theme', 'reset', '')
        with patch.object(QFileDialog, 'getOpenFileName', return_value=(str(target), '')):
            dialog.act('tool.import', 'run', '')
        self.assertEqual(dialog.form.draft['ui']['theme'], 'dark')   # asks first
        dialog.act('', 'answer', 'yes')
        self.assertEqual(dialog.form.draft['ui']['theme'], 'light')
        target.write_text('not json')
        with patch.object(QFileDialog, 'getOpenFileName', return_value=(str(target), '')):
            dialog.act('tool.import', 'run', '')
        dialog.act('', 'answer', 'yes')
        self.assertTrue(dialog.pane.property('problem'))
        dialog.act('tool.copylog', 'run', '')
        self.assertEqual(QCoreApplication.instance().clipboard().text(), 'a line')
        opened = []
        with patch.object(self.w, 'open', opened.append):
            dialog.act('tool.log', 'run', '')
            dialog.act('tool.config', 'run', '')
        self.assertEqual(opened, [config.LOG_FILE, config.CONFIG_DIR])
        dialog.act('tool.doctor', 'run', '')
        for _ in range(700):
            QTest.qWait(50)
            if not dialog.process:
                break
        self.assertIsNone(dialog.process)
        self.assertNotEqual(dialog.pane.property('report'), 'Checking…')
        with patch.object(QFileDialog, 'getExistingDirectory', return_value='/games/new'):
            dialog.act('.library_paths', 'browse', '')
            dialog.act('wine.prefix', 'browse', '')
        self.assertIn('/games/new', dialog.form.draft['library_paths'])
        self.assertEqual(dialog.form.draft['wine']['prefix'], '/games/new')
        with patch.object(QFileDialog, 'getOpenFileName', return_value=('/x/bank.sf2', '')):
            dialog.act('.soundfont', 'browse', '')
        self.assertEqual(dialog.form.draft['soundfont'], '/x/bank.sf2')
        with patch.object(provision, 'report', return_value={'wine': Path('/usr/bin/wine')}):
            dialog.act('runner_paths.wine', 'detect', '')
        self.assertEqual(dialog.form.draft['runner_paths']['wine'], '/usr/bin/wine')
        dialog.act('', 'reset_all', '')
        dialog.act('', 'answer', 'yes')
        self.assertEqual(dialog.form.draft, config.DEFAULTS)

    def test_properties_of_every_engine(self):
        from rpgrimoire import detect
        for engine in (*detect.ALL_ENGINES, detect.UNKNOWN):
            with self.subTest(engine):
                game = library.Game('e', '/missing', 'Sample', engine)
                dialog, _ = self.open(game)
                shown = {o for page in dialog.form.pages() for o in page['ids']}
                # What the old screen offered for this engine is still here.
                expected = {'profile.runner', 'profile.args', 'profile.env', 'info.memo',
                            'cheats.enable_cheats', 'cheats.backup_saves'}
                if engine in detect.LCF_ENGINES:
                    expected |= {'cheats.test_play', 'easyrpg.encoding', 'easyrpg.fix_asset_names',
                                 '.soundfont', 'info.guide'}
                else:
                    expected |= {'cheats.' + k for k in config.DEFAULTS['cheats']
                                 if k not in ('test_play', 'integer_scaling')}
                self.assertLessEqual(expected, shown)
                dialog.save()
                self.assertEqual(config.load()['profiles']['e'], {})
                dialog.reject()

    def test_details_shortcut_and_key_clash(self):
        from PySide6.QtCore import Qt, QTimer
        from PySide6.QtTest import QTest
        from PySide6.QtQuickWidgets import QQuickWidget
        from PySide6.QtWidgets import QApplication
        seen = []

        def again():
            dialog = QApplication.activeModalWidget()
            seen.append(dialog.pane.property('page'))
            QTimer.singleShot(4000, dialog, dialog.reject)    # never hang the suite
            QTest.keyClick(dialog.findChild(QQuickWidget), Qt.Key_3, Qt.ControlModifier)
            QTest.qWait(300)
            seen.append(dialog.isVisible())
        QTimer.singleShot(300, again)
        self.w.request('Details')                              # Ctrl+3 in the library
        self.assertEqual(seen, ['details', False])
        for game in (None, self.game):
            dialog, _ = self.open(game)
            dialog.act('cheats.cycle_speed' if game is None else 'cheats.backup_saves', 'pick', '1')
            if game is not None:
                dialog.form.profile.setdefault('cheats', {}).update(cycle_speed='F8', hold_turbo='F8')
            else:
                dialog.form.draft['cheats'].update(cycle_speed='F8', hold_turbo='F8')
            dialog.save()
            self.assertTrue(dialog.isVisible())
            self.assertIn('Two in-game keys are the same', dialog.pane.property('problem'))
            dialog.reject()
            QTest.qWait(200)

    def test_notices(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtQuickWidgets import QQuickWidget
        from rpgrimoire.ui.lumen_fields import Notice
        dialog = Notice(self.w, 'Rename', value='Old', buttons=('Save', 'Cancel'))
        dialog.show()
        dialog.activateWindow()
        QTest.qWait(200)
        view = dialog.findChild(QQuickWidget)
        self.press(view, Qt.Key_X, wait=10)             # the whole name is selected
        self.press(view, Qt.Key_Return, wait=250)
        self.assertEqual((dialog.result(), dialog.text), (1, 'x'))
        with patch.object(type(self.w), 'ask_name', return_value=('New', True)):
            self.w.rename()
        self.assertEqual(self.game.title, 'New')


if __name__ == '__main__':
    unittest.main()
