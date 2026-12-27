"""Quick screens: Settings, Properties, removal lists and short notices."""
import subprocess
import sys
from pathlib import Path
from PySide6.QtCore import Qt, QUrl, QTimer, QKeyCombination, QProcess
from PySide6.QtGui import QKeySequence
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QListWidget, QVBoxLayout

from .. import config, provision, shortcuts
from .forms import ProfileForm, SettingsForm, clean, friendly

LUMEN = Path(__file__).with_name('lumen')
# Old section names still accepted by Window.settings().
SECTIONS = {'ui': 'appearance', '': 'library', 'toolbar': 'ingame', 'speed': 'cheats',
            'runner_paths': 'programs', 'preferred': 'runners', 'mkxp': 'screen'}


def embed(dialog, name, width, height, minimum=(520, 420)):
    """Fill `dialog` with one QML file, never larger than the window behind it."""
    view = QQuickWidget(dialog)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(view)
    view.setResizeMode(QQuickWidget.SizeRootObjectToView)
    view.setSource(QUrl.fromLocalFile(str(LUMEN / name)))
    if view.status() != QQuickWidget.Ready:
        raise RuntimeError(str(view.errors()))
    view.setFocus()
    screen = dialog.screen().availableGeometry()
    dialog.setMinimumSize(min(minimum[0], screen.width()), min(minimum[1], screen.height()))
    dialog.resize(min(width, screen.width() - 20), min(height, screen.height() - 40))
    return view.rootObject()


class Screen(QDialog):
    """A dialog whose content fades in and out."""

    def __init__(self, window):
        super().__init__(window)
        self.T = window.T
        ui = window.cfg['ui']
        self.motion = not ui['reduce_motion']
        self.style = dict(motion=self.motion, contrast=ui['theme'] == 'contrast',
                          accent='#89f5d5' if ui['accent'] == 'mint' else '#c5a5ff')
        self.leaving = False

    def dress(self, pane):
        self.pane = pane
        for name, value in self.style.items():
            pane.setProperty(name, value)

    def done(self, result):
        if self.leaving:
            return
        if not (self.motion and self.isVisible()):
            super().done(result)
            return
        self.leaving = True
        self.pane.setProperty('leaving', True)

        def finish():
            QDialog.done(self, result)
            self.leaving = False
        QTimer.singleShot(100, self, finish)


class Fields(Screen):
    def __init__(self, window, game=None, section=None):
        super().__init__(window)
        self.window_ = window
        self.global_options = game is None
        self.form = SettingsForm(window) if game is None else ProfileForm(window, game)
        T = self.T
        self.setWindowTitle(T('Settings') if game is None else f"{T('Properties')} — {clean(game.title)}")
        self.dress(embed(self, 'Fields.qml', 1060, 760))
        self.pending = None          # what the open question is about
        self.process = None
        self.serial = 0
        words = {key: T(text) for key, text in dict(
            search='Search', save='Save', cancel='Cancel', reset_page='Reset page', reset_all='Reset all',
            basic='Basic', advanced='Advanced', unsaved='Unsaved changes', none='No matches',
            press='Press a key…', add='Add', add_folder='Add folder…', remove='Remove',
            close='Close', name='NAME', value='value', typed='Type here', automatic='Automatic').items()}
        self.pane.setProperty('words', words)
        self.pane.setProperty('global', self.global_options)
        self.pane.setProperty('heading', T('Settings') if game is None else clean(game.title))
        self.pane.setProperty('caption', 'RPGrimoire' if game is None
                              else f"{T('Properties')}  ·  {game.label}")
        self.pane.act.connect(self.act)
        pages = self.form.pages()
        terms = {}
        for page in pages:
            for option in page['ids']:
                row = self.form.row(option)
                terms[option] = ' '.join((option, row['label'], row['help'], page['title'])).casefold()
        self.refresh()
        self.pane.setProperty('terms', terms)
        self.pane.setProperty('pages', pages)
        ids = [page['id'] for page in pages]
        section = SECTIONS.get(section, section)
        self.pane.setProperty('page', section if section in ids else ids[0])
        QTimer.singleShot(0, self, self.pane.appear)

    # -- state ----------------------------------------------------------------
    def refresh(self):
        rows = {option: self.form.row(option) for page in self.form.pages() for option in page['ids']}
        self.pane.setProperty('values', rows)
        self.pane.setProperty('dirty', self.form.dirty())

    def ask(self, about, title, text, buttons):
        self.pending = about
        self.pane.setProperty('question', dict(title=title, text=text, buttons=[
            dict(id=key, label=self.T(label), primary=i == 0) for i, (key, label) in enumerate(buttons)]))

    def request_close(self):
        if self.form.dirty():
            self.ask(('close',), self.T('Save your changes?'),
                     self.T('You changed something and have not saved yet.'),
                     [('save', 'Save'), ('discard', 'Discard'), ('keep', 'Keep editing')])
        else:
            self.reject()

    def closeEvent(self, event):
        if not self.leaving and self.form.dirty():
            event.ignore()
            self.request_close()
        else:
            super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.request_close()
        elif event.key() not in (Qt.Key_Return, Qt.Key_Enter):
            super().keyPressEvent(event)

    def save(self):
        if self.form.errors:
            option = next(iter(self.form.errors))
            page = next(p['id'] for p in self.form.pages() if option in p['ids'])
            self.pane.setProperty('page', page)
            self.pane.setProperty('problem', self.T('Fix the highlighted option first.'))
            return
        try:
            self.form.save()
        except (ValueError, OSError) as exc:
            self.pane.setProperty('problem', self.T('Could not save:') + ' ' + friendly(self.T, exc))
            return
        self.accept()

    # -- commands from the screen ---------------------------------------------
    def act(self, option, command, value):
        if self.leaving:
            return
        form = self.form
        try:
            if command == 'save':
                self.save()
                return
            if command == 'cancel':
                self.request_close()
                return
            if command == 'answer':
                self.answer(value)
            elif command == 'pick':
                form.pick(option, int(value))
            elif command == 'step':
                form.step(option, int(value))
            elif command == 'write':
                form.write(option, value)
            elif command == 'reset':
                form.reset(option)
            elif command == 'list':
                form.custom.discard(option)
            elif command == 'blank':
                form.blank(option)
            elif command == 'add':
                if form.add(option, value):
                    self.serial += 1
                    self.refresh()
                    self.pane.setProperty('added', f'{option}#{self.serial}')
                    return
            elif command == 'remove':
                form.remove(option, int(value))
            elif command == 'browse':
                self.browse(option)
            elif command == 'detect':
                self.detect(option)
            elif command == 'key':
                self.record(option, value)
            elif command == 'open':
                self.window_.open(form.g.path)
            elif command == 'run':
                self.run(option)
            elif command == 'reset_page':
                form.reset_page(value)
            elif command == 'reset_all':
                self.ask(('reset_all',), self.T('Reset all settings?'),
                         self.T('Every setting goes back to Automatic. Nothing is written until you save.'),
                         [('yes', 'Reset all'), ('keep', 'Cancel')])
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
            self.pane.setProperty('problem', friendly(self.T, exc))
        self.refresh()

    def answer(self, choice):
        about, self.pending = self.pending, None
        self.pane.setProperty('question', {})
        if not about or choice == 'keep':
            return
        if about[0] == 'close':
            if choice == 'save':
                self.save()
            else:
                self.reject()
        elif about[0] == 'reset_all':
            self.form.reset_all()
        elif about[0] == 'swap':
            self.form.swap(*about[1:])
        elif about[0] == 'import':
            self.form.load(about[1])

    def browse(self, option):
        kind = self.form.kind(option)
        title = self.form.label(option)
        if kind in ('folders', 'folder'):
            path = QFileDialog.getExistingDirectory(self, title)
        else:
            pattern = 'SoundFont (*.sf2);;* (*)' if option == '.soundfont' else ''
            path = QFileDialog.getOpenFileName(self, title, '', pattern)[0]
        if not path:
            return
        if kind == 'folders':
            self.form.add(option, path)
        else:
            self.form.write(option, path)

    def detect(self, option):
        key = option.partition('.')[2]
        draft = self.form.config()
        found = provision.report({**draft, 'runner_paths': {**draft['runner_paths'], key: ''}}).get(key)
        if isinstance(found, (Path, str)):
            self.form.write(option, str(found))
        else:
            self.form.notes[option] = str(found or self.T('not found'))

    def record(self, option, value):
        key, mods = map(int, value.split(':'))
        mods = Qt.KeyboardModifier(mods) & ~Qt.KeypadModifier
        self.form.notes.pop(option, None)
        if key in (Qt.Key_Backspace, Qt.Key_Delete) and mods == Qt.NoModifier:
            sequence = ''
        else:
            text = QKeySequence(QKeyCombination(mods, Qt.Key(key))).toString()
            sequence = shortcuts.normalize(text, None)
        if sequence is None:
            self.form.notes[option] = self.T('unsupported key')
            return
        other = self.form.conflict(option, sequence)
        if other:
            self.ask(('swap', option, other, sequence), self.T('This key is already in use'),
                     f'{sequence}  ·  {self.T(other)}\n' + self.T('Swap bindings?'),
                     [('yes', 'Swap'), ('keep', 'Cancel')])
        else:
            self.form.set(option, sequence)

    def report(self, title, text):
        self.pane.setProperty('reportTitle', title)
        self.pane.setProperty('report', text)

    def run(self, option):
        form, T = self.form, self.T
        if option == 'info.guide':
            self.report(T('EasyRPG controls'), '\n\n'.join(map(T, (
                'F1 settings  /  F and G speed', 'TestPlay: F9 debug, Ctrl walk through.',
                'Native controls depend on Player version.', 'Experimental. Back up your saves first.'))))
        elif option == 'tool.doctor':
            self.doctor()
        elif option == 'tool.log':
            self.window_.open(config.LOG_FILE)
        elif option == 'tool.copylog':
            QApplication.clipboard().setText(config.LOG_FILE.read_text(encoding='utf-8', errors='replace'))
            form.notes[option] = T('Copied.')
        elif option == 'tool.config':
            self.window_.open(config.CONFIG_DIR)
        elif option in ('tool.import', 'tool.export'):
            load = option == 'tool.import'
            chooser = QFileDialog.getOpenFileName if load else QFileDialog.getSaveFileName
            path = chooser(self, form.row(option)['label'],
                           str(Path.home() / 'rpgrimoire-export.json'), 'JSON (*.json)')[0]
            if not path:
                return
            if load:
                self.ask(('import', path), T('Import this file?'),
                         T('Trust this file? Paths, arguments and environment affect execution.'),
                         [('yes', 'Import'), ('keep', 'Cancel')])
            else:
                form.export(path)
                form.notes[option] = T('Saved.')

    def doctor(self):
        """Run the check without freezing the screen."""
        if self.process:
            return
        title = self.T('Check my setup')
        self.report(title, self.T('Checking…'))
        self.process = process = QProcess(self)
        process.setProcessChannelMode(QProcess.MergedChannels)
        process.setWorkingDirectory(str(Path(__file__).resolve().parents[2]))

        def finished(*_):
            if self.process is not process:
                return
            self.process = None
            text = bytes(process.readAllStandardOutput()).decode(errors='replace')
            if self.pane.property('report'):
                self.report(title, text or process.errorString())
        process.finished.connect(finished)
        process.errorOccurred.connect(finished)
        QTimer.singleShot(30000, process, process.kill)
        process.start(sys.executable, ['-m', 'rpgrimoire', 'doctor'])


class Notice(Screen):
    """A title, a sentence, optionally a report or one text field, and buttons."""

    def __init__(self, window, title, hint='', body='', value=None, buttons=('Close',)):
        super().__init__(window)
        self.setWindowTitle(title)
        self.dress(embed(self, 'Notice.qml', 640 if body else 520, 440 if body else 250, (420, 230)))
        self.text = value or ''
        self.pane.setProperty('info', dict(
            title=clean(title), hint=clean(hint), body=clean(body), field=value is not None,
            value=clean(self.text),
            buttons=[self.T(b) for b in buttons]))
        self.pane.answer.connect(self.answer)
        QTimer.singleShot(0, self, self.pane.appear)

    def answer(self, index, text):
        self.text = text
        # The first button is the affirmative one; with a single button it closes.
        self.done(QDialog.Accepted if index == 0 else QDialog.Rejected)


class QuickEntries(Screen):
    """Same selectedIndexes contract as Entries, without changing removal policy."""

    def __init__(self, window, games, restore=False):
        super().__init__(window)
        self.items = QListWidget()
        self.items.setSelectionMode(QListWidget.MultiSelection)
        self.items.addItems([g.title for g in games])
        T = self.T
        self.setWindowTitle(T('Ignored games' if restore else 'Confirm removal'))
        pane = embed(self, 'Entries.qml', 800, 510)
        self.dress(pane)
        pane.setProperty('info', dict(
            title=self.windowTitle(), restore=restore, empty=not games,
            hint=(str(len(games)) + ' ' + T('games') + '  ·  ' + T('Pick the ones to bring back.')
                  if games else T('No ignored games')) if restore else
                 T('Only the index changes. Game files and saves stay in place.'),
            cancel=T('Cancel') if games else T('Close'),
            ok=T('Restore' if restore else 'Remove from library') if games else ''))
        pane.setProperty('entries', [dict(title=clean(g.title), path=clean(g.path), checked=False)
                                     for g in games])
        pane.answer.connect(lambda ok: self.accept() if ok else self.reject())
        pane.choose.connect(lambda i, on: self.items.item(i).setSelected(on))
        self.finished.connect(self.deleteLater)
        QTimer.singleShot(0, self, pane.appear)
