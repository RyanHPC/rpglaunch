"""Qt Quick front end for the existing catalog and launcher actions."""
from collections import Counter
from pathlib import Path
import re
import time

from PySide6.QtCore import QEvent, QObject, QUrl, QTimer
from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtQuick import QQuickItem
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QPushButton, QLineEdit, QLabel

from .. import catalog, config, detect
from ..gui_qt import Window
from . import lumen_art
from .symbol_layer import SymbolLayer
from .widgets import Theme, ROLE


# Folder names that say nothing about the game inside them.
GENERIC_NAMES = {'data', 'game', 'games', 'www', 'project', 'app', 'main', 'bin', 'new',
                 'new folder', 'untitled', 'project1', 'game folder', 'files', 'release',
                 'ゲーム', '新しいフォルダー', '新規プロジェクト'}
SHELVES = (('all', 'All games'), ('favorites', 'Favorites'), ('recent', 'Recents'))
ORDERS = ('Name', 'Last played', 'Most played', 'Engine', 'Date added')
ENGINE_SHORT = {'rm2k': '2000', 'rm2k3': '2003', 'rmxp': 'XP', 'rmvx': 'VX',
                'rmvxace': 'VX Ace', 'rmmv': 'MV', 'rmmz': 'MZ'}
# Actions on the selected game live behind ••• only; ≡ holds the rest.
# 'cover', 'view' and 'advanced' open a further page of the menu.
GAME_MENU = ('Play', 'Favorite', 'cover', 'Rename', 'Open folder', 'Properties', 'Remove')
COVER_MENU = ('Change cover', 'Clear cover', 'Regenerate cover')
MAIN_MENU = ('Search', 'Add folder', 'Scan', 'view', 'Settings', 'Help', 'advanced')
ADVANCED_MENU = ('In-game shortcuts', 'Cheats', 'Cheat diagnostics', 'Log', 'Ignored games',
                 'Clean missing entries', 'Next game', 'Previous game', 'Quit')
MENU_PAGES = {'Game': 'game', 'cover': 'cover', 'Commands': 'commands', 'palette': 'commands',
              'advanced': 'advanced', 'view': 'view', 'engines': 'engines', 'order': 'order',
              'Help': 'help'}
MENU_TITLES = {'cover': 'Cover', 'view': 'View', 'advanced': 'Advanced'}


def vague(title):
    name = title.strip().casefold()
    return name in GENERIC_NAMES or (name.isascii() and bool(re.fullmatch(r'(.)\1+|\d{1,3}|.{1,2}', name)))


def tidy(path):
    """A path for display: home becomes ~."""
    home = str(Path.home())
    text = '~' + path[len(home):] if path == home or path.startswith(home + '/') else path
    return text.encode('utf-8', 'replace').decode('utf-8')


class WheelClock(QObject):
    """Hand each wheel event's own time to the scene, ahead of the event."""

    def __init__(self, view, scene):
        super().__init__(view)
        self.scene = scene

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Wheel:
            self.scene.setProperty('wheelStamp', float(event.timestamp()))
        return False


class LibraryWindow(Window):
    def build(self):
        from .lumen_fields import QuickEntries
        self.entry_dialog = QuickEntries
        ui = self.cfg['ui']
        self.theme = Theme(ui)
        base = Path(__file__).with_name('lumen')
        view = QQuickWidget(self)
        view.setMouseTracking(True)
        view.setResizeMode(QQuickWidget.SizeRootObjectToView)
        self.art = lumen_art.Art(base / 'Jersey.ttf')
        view.engine().addImageProvider('lumen', self.art)
        view.setSource(QUrl.fromLocalFile(str(base / 'Library.qml')))
        if view.status() != QQuickWidget.Ready:
            raise RuntimeError('; '.join(e.toString() for e in view.errors()))
        self.setCentralWidget(view)
        self.setStyleSheet(self.theme.css() + '''
            QDialog {background:#100d1c;color:#f3eeff;font-family:monospace}
            QDialog QLabel {background:transparent;color:#ece6ff}
            QDialog QLabel#title {color:#c5a5ff}
            QDialog QLineEdit, QDialog QPlainTextEdit, QDialog QListWidget {
                background:#1b1629;color:#eeeaff;border:1px solid #695387;selection-color:white;selection-background-color:#533880}
            QDialog QPushButton {background:#302342;border:1px solid #9879c3;color:white;padding:7px}
            QDialog QPushButton:hover, QDialog QListWidget::item:selected {background:#553580;color:white}
        ''')
        self.statusBar().hide()
        self.scene = view.rootObject()
        self.scene.request.connect(self.request)
        view.installEventFilter(WheelClock(view, self.scene))
        self.scene.setProperty('focused', self.isActiveWindow())
        custom = self.art.symbol
        self.scene.setProperty('symbolShape', custom.width() / custom.height() if custom else 0)
        self.scene.setProperty('playing', bool(self.running))
        self.layer = SymbolLayer(view, self.scene.findChild(QQuickItem, 'mark'), self.art)
        self.tiles = ui['view'] == 'grid'
        self.order = config.OPTIONS['order'].index(ui['order'])
        self.trail = []            # open menu pages: [page, key to return to]
        self.rows = []
        self.listed = None          # what the scene last showed
        # Nonvisual selection and command adapters for Window.actions/remove/rescan.
        self.grid = QListWidget()
        self.search = QLineEdit()
        self.busy, self.scan = QLabel(view), QPushButton()
        self.busy.setFixedSize(0,0)
        self.navigation = {}
        for shelf in ('recent', 'favorites', 'all'):
            b = QPushButton()
            b.clicked.connect(lambda checked=False, key=shelf: self.navigate(key, ''))
            self.navigation[shelf] = b
        self.views = []
        for key in ('grid', 'list', 'details'):
            b = QPushButton()
            b.clicked.connect(lambda checked=False, action=key: self.view(action))
            self.views.append(b)
        self.grid.currentRowChanged.connect(self.pick)
        self.search.textChanged.connect(self.refresh)
        if not hasattr(self, 'progress_hook'):
            self.progress_hook = self.statusBar().messageChanged.connect(self.sceneProgress)
        self.refresh()
        for name, seq in ui['shortcuts'].items():
            if seq and name in self.actions():
                key = QShortcut(QKeySequence(seq), view)
                key.setAutoRepeat(False)
                key.activated.connect(lambda action=name: self.shortcut(action))
        view.setFocus()

    def changeEvent(self, event):
        super().changeEvent(event)
        # The symbol only moves while this window has the focus.
        if event.type() == QEvent.ActivationChange and getattr(self, 'scene', None) is not None:
            self.scene.setProperty('focused', self.isActiveWindow())

    # The symbol rests while a game launched from here is running.
    def play(self):
        super().play()
        self.scene.setProperty('playing', bool(self.running))

    def finish(self, value, err):
        # First: the base class may open a modal error dialog before returning.
        self.scene.setProperty('playing', False)
        super().finish(value, err)

    def sceneProgress(self, value):
        self.scene.setProperty('progress', value)

    def shortcut(self, name):
        if self.channelsOpen() and name in ('Play','Next game','Previous game'):
            if name == 'Play':
                self.scene.menuActivate()
            else:
                self.scene.menuStep(1 if name == 'Next game' else -1)
            return
        if self.scene.property('searching') and name in ('Play','Rename','Remove','Favorite','Properties'):
            if name == 'Play':
                self.scene.hideSearch()
            return
        if self.channelsOpen() and name in ('Play','Remove','Rename','Favorite','Properties'):
            return
        if name == 'Commands':
            self.menu()
        else:
            self.request(name)

    def channelsOpen(self):
        return self.scene.property('channels').toVariant() if hasattr(self.scene.property('channels'), 'toVariant') else self.scene.property('channels')

    def actions(self):
        result = super().actions()
        result['Search'] = self.scene.search
        result['Details'] = lambda: self.properties('details')
        result['In-game shortcuts'] = lambda: self.settings('ingame')
        result['Next game'] = lambda: self.step(1)
        result['Previous game'] = lambda: self.step(-1)
        return result

    def step(self, delta):
        self.pick(min(len(self.rows)-1, max(0, self.grid.currentRow()+delta)))
        self.scene.reveal()

    def fit(self):
        pass  # GridView owns geometry.

    def view(self, key):
        if key == 'details':
            self.properties('details')
        else:
            self.tiles = key == 'grid'
            self.refresh()

    def navigate(self, shelf, engine):
        self.shelf, self.engine = shelf, engine
        if shelf == 'recent':
            self.order = 1
        self.refresh()

    def pick(self, row):
        if 0 <= row < len(self.rows):
            if self.grid.currentRow() != row:
                self.grid.setCurrentRow(row)
            self.scene.setProperty('selected', row)
            start = self.scene.property('listStart')
            if row < start or row >= start+12:
                self.scene.setProperty('listStart', max(0,row-6))

    def refresh(self):
        ui = self.cfg['ui']
        old = self.current()
        view = self.scene.findChild(QQuickItem, 'groveList')
        place = view.property('contentY')
        self.lookup = {g.gid:g for g in self.games}
        self.rows = catalog.visible(self.games, self.search.text(), self.engine,
                                    self.shelf, config.OPTIONS['order'][self.order])
        self.grid.blockSignals(True)
        self.grid.clear()
        items = []
        selected = 0 if self.rows else -1
        repeated = Counter(g.title.casefold() for g in self.games)
        for i, game in enumerate(self.rows):
            if old and old.gid == game.gid:
                selected = i
            item = QListWidgetItem(game.title)
            item.setData(ROLE, game.gid)
            self.grid.addItem(item)
            items.append(self.entry(game, repeated[game.title.casefold()] > 1))
        self.grid.setCurrentRow(selected)
        self.grid.blockSignals(False)
        # The same games in the same layout keep the scroll position.
        listed = (self.tiles, ui['density'], ui['cover_w'], ui['cover_h'],
                  [g.gid for g in self.rows])
        same, self.listed = listed == self.listed, listed
        self.scene.setProperty('selected', -1)
        # Empty while the view settings change: GridView keeps a stale row
        # origin when its cells change shape under existing items.
        self.scene.setProperty('games', [])
        self.scene.setProperty('query', self.search.text())
        view_label = self.T(dict(SHELVES)[self.shelf])
        if self.engine:
            view_label += '  ·  ' + detect.ENGINE_LABEL.get(self.engine, self.engine)
        self.scene.setProperty('stateInfo', dict(
            accent=ui['accent'], theme=ui['theme'], total=len(self.games),
            shelf=self.shelf, filtered=bool(self.engine or self.shelf != 'all'),
            viewLabel=view_label, searchName=self.T('Search'), favoriteName=self.T('Favorite'),
            clearText=self.T('Clear filters'),
            play=self.T('Play'), commands=self.T('Commands'), more=self.T('Game menu'),
            goBack=self.T('Back'), close=self.T('Close'),
            tiles=self.tiles, compact=ui['density']=='compact',
            coverW=ui['cover_w'], coverH=ui['cover_h'],
            back=self.T('Cancel'), placeholder=self.T('Search games…'),
            noMatch=self.T('No matches'), noGames=self.T('Nothing here yet'),
            drop=self.T('Drop a game folder here to begin.'),
            empty=self.T('Clear filters' if self.games else 'Add folder'), motion=not ui['reduce_motion']))
        self.scene.setProperty('games', items)
        self.scene.setProperty('listStart', max(0,selected-6))
        self.scene.setProperty('selected', selected)
        self.sceneProgress(self.T('Playing')+' / '+self.running.title if self.running else self.T('Scanning…') if self.task else '')
        if same:
            self.scene.keepPlace(place)
        else:
            QTimer.singleShot(0, self.scene.settle)

    def entry(self, game, repeated):
        """Display-only description of one game; nothing is saved."""
        folder = Path(game.path)
        cover = lumen_art.probe(game.cover, folder.name)
        short = ENGINE_SHORT.get(game.engine, '')
        label = 'RPG Maker ' + short if short else game.label
        # A title that does not identify the game gets its parent folder.
        unclear = bool(repeated or (not game.alias and vague(game.title)))
        context = ''
        if unclear and folder.parent.name:
            # The folder name is only repeated when the title is something else.
            context = folder.parent.name + ('/' if folder.name == game.title else '/' + folder.name)
            context = context.encode('utf-8', 'replace').decode('utf-8')
        last = time.strftime('%Y-%m-%d %H:%M', time.localtime(game.last_played)) if game.last_played else self.T('Never')
        return dict(
            title=game.title, favorite=game.favorite, label=game.label,
            short=short or game.label, hint=context or label, unclear=bool(context),
            path=tidy(game.path),
            info=(f"{game.play_count} {self.T('play' if game.play_count == 1 else 'plays')}\n"
                  f"{self.T('Last played')}   {last}\n"
                  + (f"{self.T('Cover')}   {cover[0]}×{cover[1]}\n" if cover else '')
                  + f"\n{game.memo}"),
            hasCover=cover is not None,
            nw=cover[0] if cover else lumen_art.CARD_SIZE[0],
            nh=cover[1] if cover else lumen_art.CARD_SIZE[1],
            key=lumen_art.key(game.cover if cover else '', cover[2] if cover else 0, game.title, short))

    def item(self, key, title=None, **extra):
        """One menu row. Its hint is the shortcut saved for the action."""
        text = self.T(title or key)
        return {'key': key, 'title': text, 'terms': (text + ' ' + (title or key)).casefold(),
                'hint': self.cfg['ui']['shortcuts'].get(key, ''), 'mark': '', 'sub': key in MENU_PAGES,
                'danger': False, 'line': False, 'hidden': False, **extra}

    def menu_rows(self, page):
        """Rows of one menu page, built from the current state."""
        def mark(on):
            return '✓' if on else ''
        if page == 'game':
            game = self.current()
            rows = [self.item(key, MENU_TITLES.get(key)) for key in GAME_MENU]
            rows[1]['mark'] = '♥' if game and game.favorite else ''
            rows[-1].update(danger=True, line=True)
            return rows
        if page == 'cover':
            return [self.item(key) for key in COVER_MENU]
        if page == 'advanced':
            rows = [self.item(key) for key in ADVANCED_MENU]
            rows[-1]['line'] = True
            return rows
        if page == 'view':
            rows = [self.item(key, mark=mark(self.shelf == shelf)) for (shelf, _), key in zip(
                SHELVES, ('All games', 'Favorites', 'Recently played'))]
            rows += [self.item('engines', 'Engine', line=True,
                               hint=detect.ENGINE_LABEL.get(self.engine, '') if self.engine else ''),
                     self.item('order', 'Order', hint=self.T(ORDERS[self.order])),
                     self.item('Grid', mark=mark(self.tiles), line=True),
                     self.item('List', mark=mark(not self.tiles))]
            if self.engine or self.shelf != 'all' or self.search.text():
                rows.append(self.item('reset', 'Clear filters', line=True))
            return rows
        if page == 'order':
            return [self.item('sort:' + str(i), name, mark=mark(i == self.order))
                    for i, name in enumerate(ORDERS)]
        if page == 'engines':
            return [self.item('filter:' + k, detect.ENGINE_LABEL.get(k, 'All engines'),
                              mark=mark(k == self.engine)) for k in ('', *detect.ALL_ENGINES)]
        if page == 'help':
            rows = [self.item('back', title, hint=keys) for title, keys in (
                ('Move through the library', '←↑↓→  Home  End  PgUp  PgDn'),
                ('Next control', 'Tab / Shift+Tab'),
                ('Press a control', 'Return / Space'),
                ('Game menu', 'Menu / Shift+F10'),
                ('Back one level', 'Esc'))]
            keys = self.cfg['ui']['shortcuts']
            return rows + [self.item('back', name, hint=keys[name]) for name in self.actions()
                           if name in keys]
        rows = [self.item(key, MENU_TITLES.get(key)) for key in MAIN_MENU]
        rows[-1]['line'] = True
        # Typing also finds what sits one level down.
        for under, keys in (('advanced', ADVANCED_MENU), ('view', ('All games', 'Favorites',
                            'Recently played', 'engines', 'order', 'Grid', 'List'))):
            for key in keys:
                title = {'engines': 'Engine', 'order': 'Order'}.get(key)
                extra = self.item(key, title, hidden=True)
                extra['hint'] = extra['hint'] or self.T(MENU_TITLES[under])
                rows.append(extra)
        return rows

    def show_page(self, again=None):
        """Draw the page on top of the trail, selecting the row `again`."""
        page = self.trail[-1][0]
        title = {'game': self.current().title if self.current() else '',
                 'commands': self.T('Commands'), 'help': self.T('Help'),
                 'engines': self.T('ENGINES'), 'order': self.T('Order')}.get(page)
        count = len(self.games)
        footnote = '%s · %d %s' % (time.strftime('%H:%M'), count, self.T(
            'game' if count == 1 else 'games')) if page == 'commands' else ''
        rows = self.menu_rows(page)
        self.scene.setProperty('commandSearch', page in ('commands', 'help'))
        self.scene.setProperty('footnote', footnote)
        self.scene.setProperty('caption', title or self.T(MENU_TITLES.get(page, '')))
        self.scene.setProperty('menuDepth', len(self.trail))
        self.scene.setProperty('channels', rows)
        self.scene.filterMenu()
        if again:
            shown = [row['key'] for row in rows if not row['hidden']]
            if again in shown:
                self.scene.setProperty('menuIndex', shown.index(again))

    def open_menu(self, action):
        page = MENU_PAGES[action]
        if self.trail and self.channelsOpen() and action not in ('Game', 'palette', 'Commands'):
            self.trail[-1][1] = action
            self.trail.append([page, None])
        else:
            self.trail = [[page, None]]
        self.show_page()

    def close_menu(self):
        self.trail = []
        self.scene.setProperty('channels', [])

    def menu(self, help_only=False):
        self.scene.hideSearch()
        self.open_menu('Help' if help_only else 'palette')

    def request(self, action, row=-1):
        if row >= 0:
            self.pick(row)
        if action == 'pick':
            return
        if action.startswith('query:'):
            self.search.setText(action[6:])
            return
        if action == 'back' and len(self.trail) > 1 and self.channelsOpen():
            self.trail.pop()
            self.show_page(self.trail[-1][1])
            return
        if action in MENU_PAGES and (action != 'Game' or self.current()):
            self.scene.hideSearch()
            self.open_menu(action)
            return
        self.close_menu()
        self.scene.hideSearch()
        if action.startswith('sort:'):
            self.order = int(action[5:])
            self.refresh()
        elif action.startswith('filter:'):
            self.navigate(self.shelf, action[7:])
        elif action == 'reset':
            self.reset_filter()
        elif action in self.actions():
            self.actions()[action]()

    def settings(self, section=None):
        from .lumen_fields import Fields
        dialog = Fields(self, section=section)
        if dialog.exec():
            self.build()
        dialog.deleteLater()

    def properties(self, section=None):
        from .lumen_fields import Fields
        if self.current():
            dialog = Fields(self, game=self.current(), section=section)
            # The Details shortcut closes what it opened.
            sequence = self.cfg['ui']['shortcuts'].get('Details')
            if section == 'details' and sequence:
                QShortcut(QKeySequence(sequence), dialog).activated.connect(dialog.request_close)
            dialog.exec()
            dialog.deleteLater()

    def ask_name(self, game):
        from .lumen_fields import Notice
        dialog = Notice(self, self.T('Rename'),
                        self.T('Only the name shown here changes. Leave empty to use the original:')
                        + ' ' + game.name.encode('utf-8', 'replace').decode('utf-8'),
                        value=game.title, buttons=('Save', 'Cancel'))
        accepted = bool(dialog.exec())
        dialog.deleteLater()
        # An untouched field must not rewrite a name that cannot be shown exactly.
        shown = game.title.encode('utf-8', 'replace').decode('utf-8')
        return (game.title if dialog.text == shown else dialog.text), accepted

    def cheat_diagnostics(self):
        from .lumen_fields import Notice
        from .settings import speed_events
        dialog = Notice(self, self.T('Cheat diagnostics'),
                        self.T('Ins mode  /  Del focus  /  S step  /  D number  /  F search') + '\n'
                        + self.T('Recent sessions (all games)'), body=speed_events(self))
        dialog.exec()
        dialog.deleteLater()

    def error(self, exc):
        self.record_error(exc)
        try:
            from .lumen_fields import Notice
            dialog = Notice(self, self.T('Operation failed'), str(config.LOG_FILE), body=str(exc))
        except Exception:
            self.error_sheet(exc)
            return
        dialog.exec()
        dialog.deleteLater()
