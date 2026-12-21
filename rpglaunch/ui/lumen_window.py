"""Qt Quick front end for the existing catalog and launcher actions."""
from pathlib import Path
import time

from PySide6.QtCore import Qt, QUrl, QTimer
from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QPushButton, QLineEdit, QLabel

from .. import catalog, config, detect
from ..gui_qt import Window
from .atlas import Theme, ROLE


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
        self.tiles = ui['view'] == 'grid'
        self.order = config.OPTIONS['order'].index(ui['order'])
        self.inspect = False
        self.rows = []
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

    def sceneProgress(self, value):
        self.scene.setProperty('progress', value)

    def shortcut(self, name):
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
            self.inspect = not self.inspect
            self.scene.setProperty('details', self.inspect)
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
        self.lookup = {g.gid:g for g in self.games}
        self.rows = catalog.visible(self.games, self.search.text(), self.engine,
                                    self.shelf, config.OPTIONS['order'][self.order])
        self.grid.blockSignals(True)
        self.grid.clear()
        items = []
        selected = 0 if self.rows else -1
        for i, game in enumerate(self.rows):
            if old and old.gid == game.gid:
                selected = i
            item = QListWidgetItem(game.title)
            item.setData(ROLE, game.gid)
            self.grid.addItem(item)
            last = time.strftime('%Y-%m-%d %H:%M', time.localtime(game.last_played)) if game.last_played else self.T('Never')
            items.append(dict(title=game.title, favorite=game.favorite, label=game.label,
                              info=f"{game.play_count} {self.T('plays')}\n{self.T('Last played')}   {last}\n\n{game.memo}",
                              art=QUrl.fromLocalFile(game.cover).toString() if game.cover not in ('','-',None) else ''))
        self.grid.setCurrentRow(selected)
        self.grid.blockSignals(False)
        self.scene.setProperty('selected', -1)
        self.scene.setProperty('games', items)
        self.scene.setProperty('listStart', max(0,selected-6))
        self.scene.setProperty('selected', selected)
        self.scene.setProperty('query', self.search.text())
        self.scene.setProperty('stateInfo', dict(
            accent=ui['accent'], theme=ui['theme'], count=self.T('games'),
            collection=self.T({'recent':'Recents','favorites':'Favorites','all':'All games'}[self.shelf]),
            filtered=bool(self.engine or self.shelf != 'all'), play=self.T('Play'), commands=self.T('Commands'),
            nav=[self.T(k) for k in ('Recents','Favorites','Games','Settings')],
            tab=list(self.navigation).index(self.shelf), tiles=self.tiles,
            cols=max(4,min(9,round(1080/ui['cover_w']) + int(ui['density']=='compact'))),
            ratio=ui['cover_h']/240, heading=self.T('All games'),
            order=self.T(('Name','Last played','Most played','Engine','Date added')[self.order]).lower(),
            back=self.T('Cancel'), placeholder=self.T('Search games…'),
            empty=self.T('Clear filters' if self.games else 'Add folder'), motion=not ui['reduce_motion']))
        self.sceneProgress(self.T('Playing')+' / '+self.running.title if self.running else self.T('Scanning…') if self.task else '')
        QTimer.singleShot(0, self.scene.reveal)

    def channels(self, name, keys):
        self.scene.setProperty('commandSearch', False)
        self.scene.setProperty('caption', name)
        self.scene.setProperty('channels', [dict(key=k,title=self.T(t)) for k,t in keys])

    def menu(self, help_only=False):
        shortcuts = self.cfg['ui']['shortcuts']
        rows = []
        for name in self.actions():
            seq = shortcuts.get(name,'')
            if not help_only or name in shortcuts:
                rows.append(dict(key='back' if help_only else name,
                                 title=self.T(name)+('    ·    '+seq if seq else '')))
        self.scene.setProperty('caption', self.T('Help' if help_only else 'Commands'))
        self.scene.setProperty('commandSearch', True)
        self.scene.setProperty('channels',rows)
        self.scene.filterMenu()

    def request(self, action, row=-1):
        if row >= 0:
            self.pick(row)
        if action == 'pick':
            return
        if action.startswith('query:'):
            self.search.setText(action[6:])
            return
        self.scene.setProperty('channels', [])
        self.scene.hideSearch()
        if action == 'shelf':
            self.channels(self.T('Library'),[(k,k) for k in ('All games','Favorites','Recently played')]+[('engines','ENGINES')])
        elif action == 'Game' and self.current():
            self.channels(self.current().title, [('Details','Details')] + [(k,k) for k in list(self.actions())[:9]])
        elif action == 'Commands':
            self.channels(self.T('Commands'), [(k,'Commands' if k=='palette' else 'ENGINES' if k=='engines' else k) for k in ('Search','Add folder','Scan','engines','Grid','List','Details','Settings','palette','Help','Quit')])
        elif action == 'palette':
            self.menu()
        elif action == 'order':
            self.channels(self.T('Library'), [('sort:'+str(i),k) for i,k in enumerate(('Name','Last played','Most played','Engine','Date added'))])
        elif action.startswith('sort:'):
            self.order = int(action[5:])
            self.refresh()
        elif action == 'engines':
            self.channels(self.T('ENGINES'), [('filter:'+k,detect.ENGINE_LABEL.get(k,'All games')) for k in ('',*detect.ALL_ENGINES)])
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

    def properties(self):
        from .lumen_fields import Fields
        if self.current():
            dialog = Fields(self, game=self.current())
            dialog.exec()
            dialog.deleteLater()
