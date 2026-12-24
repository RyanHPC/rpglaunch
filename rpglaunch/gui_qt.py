"""Qt library. File operations are limited to the XDG catalog and cover cache.

The window is laid out as a stamp collector's stockbook: a header, album tabs,
the page of stamps (grid) or printed catalogue (list), and at the bottom the
letter of the selected game.
"""

import copy
import html
import sys
import threading
import time
from pathlib import Path
from PySide6.QtCore import (Qt, QSize, Signal, QTimer, QUrl, QPropertyAnimation, QEasingCurve,
                            QTranslator, QLibraryInfo)
from PySide6.QtGui import QDesktopServices, QImageReader, QShortcut, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QListWidgetItem,
    QLineEdit,
    QMenu,
    QFileDialog,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QComboBox,
    QInputDialog,
    QLabel,
    QGraphicsOpacityEffect,
    QPlainTextEdit,
    QSizePolicy,
)
from . import config, covers, launcher, library, catalog, detect
from .ui import paint
from .ui.album import Album, Stamps
from .ui.desk import (Wrap, Headline, Poster, Letter, SortingBar, Mark, Page, DropVeil,
                      EmptyPage, Postmarked)
from .ui.widgets import Theme, Push, ROLE, font, icon
from .ui.thumbs import Thumbs
from .ui.dialogs import Entries, Sheet, label
from .ui.strings import translate

SHELVES = (("all", "Library"), ("favorites", "Favorites"), ("recent", "Recently played"))


def group(*widgets, gap=6):
    box = QWidget()
    row = QHBoxLayout(box)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(gap)
    for w in widgets:
        row.addWidget(w)
    return box


class Window(QMainWindow):
    done = Signal(object, object)
    progress = Signal(int)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.thumbs = Thumbs(self)
        self.thumbs.changed.connect(self.thumbnail)
        self.games = library.load_index()
        self.synced = library.snapshot(self.games)
        self.shelf, self.engine = "all", ""
        self.running = None
        self.task = None
        self.stop = threading.Event()
        self.done.connect(self.finish)
        self.progress.connect(self.sorting)
        self.clock = QLabel()
        self.statusBar().addPermanentWidget(self.clock)
        self.minute = QTimer(self)
        self.minute.timeout.connect(self.tick)
        self.minute.start(5000)
        self.tick()
        self.setAcceptDrops(True)
        self.setWindowTitle("RPGLaunch")
        self.setMinimumSize(340, 420)
        self.resize(1280, 820)
        self.build()
        if config.PROBLEMS:
            QTimer.singleShot(0, lambda: self.error("\n".join(config.PROBLEMS[:5])))

    def tick(self):
        self.clock.setText(time.strftime('%H:%M') + '  ')

    def T(self, key):
        return translate(self.cfg, key)

    def error(self, exc):
        try:
            with config.LOG_FILE.open("a", encoding="utf-8") as log:
                print("Qt:", exc, file=log)
        except OSError:
            pass
        dialog = Sheet(self, 'Operation failed', 620, 430)
        dialog.body.addWidget(Postmarked(self.T('RETURNED'), self.theme.alert))
        message = QPlainTextEdit(str(exc))
        message.setReadOnly(True)
        message.setAccessibleName(self.T('Operation failed'))
        dialog.body.addWidget(message, 1)
        where = label(str(config.LOG_FILE), 'hint')
        where.setWordWrap(True)
        where.setTextInteractionFlags(Qt.TextSelectableByMouse)
        dialog.body.addWidget(where)
        close = self.btn('Close', dialog.accept, '', 'primary')
        dialog.body.addWidget(close)
        close.setFocus()
        dialog.exec()

    def build(self):
        ui = self.cfg["ui"]
        app = QApplication.instance()
        if app.property('systemPalette') is None:
            app.setProperty('systemPalette', app.palette())
        self.translate_qt(app, ui["language"])
        self.theme = t = Theme(ui)
        app.setPalette(t.palette())
        self.setStyleSheet(t.css())
        self.setFont(font('text', 14))
        self.tiles = ui["view"] == "grid"
        self.art = (ui["cover_w"], ui["cover_h"])
        self.cell = QSize(ui["cover_w"] + 48, ui["cover_h"] + 100)
        central = Page(t)
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header: wordmark, search, library commands.
        top = QVBoxLayout()
        top.setContentsMargins(16, 12, 16, 0)
        top.setSpacing(10)
        root.addLayout(top)
        header = Wrap(gap=10)
        top.addLayout(header)
        self.mark = Mark(t)
        header.add(self.mark)
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText(self.T("Search games…"))
        self.search.setAccessibleName(self.T("Search games…"))
        self.search.addAction(icon("search", t.dim), QLineEdit.LeadingPosition)
        self.search.textChanged.connect(self.refresh)
        self.search.returnPressed.connect(lambda: self.grid.setFocus())
        self.search.setMinimumWidth(96)
        self.search.setMaximumWidth(520)
        header.add(self.search, grow=True)
        self.addButton = self.btn("Add folder", self.add_folder, "plus", "primary")
        self.scan = self.btn("", self.rescan, "scan", "", "Scan")
        if self.task and not self.running:
            self.scan.setText(self.T('Cancel'))
        self.commandButton = self.btn("", self.menu, "command", "", "Commands")
        self.settingsButton = self.btn("", self.settings, "settings", "", "Settings")
        header.add(group(self.addButton, self.scan, self.commandButton, self.settingsButton), end=True)

        # Album tabs and filters.
        head = Wrap(gap=8)
        top.addLayout(head)
        self.navigation = {}
        tabs = []
        for key, title in SHELVES:
            b = self.btn(title, lambda k=key: self.navigate(k, ""), "", "tab")
            b.setCheckable(True)
            tabs.append(b)
            self.navigation[key] = b
        head.add(group(*tabs, gap=3))
        self.engines = QComboBox()
        self.engines.setAccessibleName(self.T('Engine'))
        self.engines.addItem(self.T('All engines'), '')
        for key in detect.ALL_ENGINES:
            self.engines.addItem(detect.ENGINE_LABEL[key], key)
        self.engines.currentIndexChanged.connect(
            lambda: self.navigate(self.shelf, self.engines.currentData()))
        self.engines.setMinimumWidth(120)
        self.sort = QComboBox()
        self.sort.setAccessibleName(self.T('Order'))
        self.sort.addItems(
            [
                self.T(k)
                for k in ("Name", "Last played", "Most played", "Engine", "Date added")
            ]
        )
        self.sort.setCurrentIndex(config.OPTIONS["order"].index(ui["order"]))
        self.sort.currentIndexChanged.connect(self.refresh)
        self.views = []
        for k in ("grid", "list"):
            b = self.btn("", lambda key=k: self.view(key), k, "flat", k.title())
            b.setCheckable(True)
            self.views.append(b)
        for combo in (self.engines, self.sort):
            combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(9)
        self.engines.setMinimumContentsLength(10)
        self.engines.setMinimumWidth(100)
        self.sort.setMinimumWidth(100)
        head.add(group(self.engines, self.sort, group(*self.views, gap=2)), end=True)
        rule = QWidget()
        rule.setFixedHeight(3)
        rule.setStyleSheet(f"background:{t.accent}")
        top.addSpacing(-10)
        top.addWidget(rule)

        self.busy = SortingBar(t, not ui["reduce_motion"], self.btn("Cancel", self.rescan))
        self.busy.setText(self.T('Scanning…'))
        self.busy.setVisible(bool(self.task and not self.running))
        root.addWidget(self.busy)

        # The page of stamps.
        self.grid = g = Album()
        g.theme = t
        g.setAccessibleName(self.T("Library"))
        g.setItemDelegate(Stamps(self))
        g.itemDoubleClicked.connect(lambda *_: self.play())
        g.currentItemChanged.connect(self.details)
        g.setContextMenuPolicy(Qt.CustomContextMenu)
        g.customContextMenuRequested.connect(self.context)
        g.setAcceptDrops(False)
        g.viewport().installEventFilter(self)
        shelf = QVBoxLayout()
        shelf.setContentsMargins(10, 8, 4, 0)
        shelf.addWidget(g)
        root.addLayout(shelf, 1)

        page = EmptyPage(t)
        outer = QVBoxLayout(page)
        outer.setContentsMargins(16, 12, 16, 12)
        card = QWidget()
        card.setObjectName('page')
        card.setAttribute(Qt.WA_StyledBackground)
        card.setMaximumWidth(520)
        self.empty = QVBoxLayout(card)
        self.empty.setContentsMargins(24, 16, 24, 16)
        self.empty.setSpacing(10)
        self.rubber = Postmarked(self.T('RETURNED'), t.alert)
        self.empty.addWidget(self.rubber)
        self.emptyTitle = label("", "empty")
        self.emptyTitle.setAlignment(Qt.AlignCenter)
        self.emptyTitle.setWordWrap(True)
        self.empty.addWidget(self.emptyTitle)
        self.hint = label("", "hint")
        self.hint.setAlignment(Qt.AlignCenter)
        self.hint.setWordWrap(True)
        self.empty.addWidget(self.hint)
        self.start = self.btn("", self.reset_filter, "", "primary")
        self.empty.addWidget(self.start, 0, Qt.AlignCenter)
        self.empty.addWidget(self.btn('Settings', self.settings, 'settings', 'flat'), 0, Qt.AlignCenter)
        middle = QHBoxLayout()
        middle.addStretch(1)
        middle.addWidget(card, 100)
        middle.addStretch(1)
        outer.addStretch()
        outer.addLayout(middle)
        outer.addStretch()
        self.emptyPage = page
        root.addWidget(page, 1)

        self.build_letter(root)
        self.veil = DropVeil(central, t)
        self.veil.message = self.T('Drop to add this folder')

        QShortcut(QKeySequence('Escape'), central, self.escape).setContext(Qt.WindowShortcut)
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().setContentsMargins(10, 0, 0, 0)
        self.adapt()
        self.set_view()
        self.refresh()
        self.bindings()

    def build_letter(self, root):
        self.waitPoster = False
        self.stage = Letter(self.theme)
        holder = QVBoxLayout()
        holder.setContentsMargins(12, 6, 12, 2)
        holder.addWidget(self.stage)
        root.addLayout(holder)
        row = QHBoxLayout(self.stage)
        row.setContentsMargins(22, 18, 22, 18)
        row.setSpacing(18)
        text = QVBoxLayout()
        text.setSpacing(4)
        row.addLayout(text, 1)
        text.addStretch()
        self.kicker = label('', 'kicker')
        self.kicker.setMinimumWidth(40)
        text.addWidget(self.kicker)
        self.gameTitle = Headline(color=self.theme.paper_ink)
        text.addWidget(self.gameTitle)
        self.subtitle = label('', 'hint')
        self.subtitle.setMinimumWidth(40)
        self.subtitle.setWordWrap(True)
        text.addWidget(self.subtitle)
        panel = QWidget()
        self.info = QVBoxLayout(panel)
        self.info.setContentsMargins(0, 4, 0, 0)
        self.stats = QLabel()
        self.stats.setObjectName('hint')
        self.stats.setTextFormat(Qt.RichText)
        self.stats.setWordWrap(True)
        self.stats.setMinimumWidth(40)
        self.stats.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.stats.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.info.addWidget(self.stats)
        panel.hide()
        text.addWidget(panel)
        self.fade = None
        text.addSpacing(6)
        actions = Wrap(gap=8)
        text.addLayout(actions)
        text.addStretch()
        self.launch = self.btn('Play', self.play, '', 'primary')
        self.star = self.btn('Favorite', self.favorite, 'star', '', 'Favorite', self.theme.paper_ink)
        self.star.setCheckable(True)
        self.propertiesButton = self.btn('Properties', self.properties, 'sliders', '', '',
                                         self.theme.paper_ink)
        info = self.btn('Details', lambda: self.view('details'), 'details', '', '', self.theme.paper_ink)
        info.setCheckable(True)
        self.views.append(info)
        self.moreButton = self.btn('', self.more, 'more', '', 'Game actions', self.theme.paper_ink)
        for b in (self.launch, self.star, self.propertiesButton, info, self.moreButton):
            actions.add(b)
        self.poster = Poster(self)
        row.addWidget(self.poster)

    def translate_qt(self, app, language):
        """Translate Qt's own buttons (OK, Cancel, Yes, No) along with the interface."""
        old = app.property('qtTranslator')
        if old is not None:
            app.removeTranslator(old)
            app.setProperty('qtTranslator', None)
        if language != 'pt-BR':
            return
        translator = QTranslator(app)
        if translator.load('qtbase_pt_BR', QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
            app.installTranslator(translator)
            app.setProperty('qtTranslator', translator)

    def btn(self, key, slot, symbol="", style="", tip="", color=None):
        t = self.theme
        b = Push(self.T(key) if key else "")
        b.setObjectName(style)
        b.setCursor(Qt.PointingHandCursor)
        if symbol:
            b.setIcon(icon(symbol, color or (t.on if style == "primary" else t.ink)))
            b.setIconSize(QSize(18, 18))
        b.clicked.connect(lambda: slot())
        b.setToolTip(self.T(tip or key))
        b.setAccessibleName(b.toolTip())
        return b

    def adapt(self):
        """Fit the furniture to whatever size the tiling window manager chose."""
        width, height = self.width(), self.height()
        narrow = width < 960
        self.mark.compact = width < 640
        self.mark.setVisible(width >= 420)
        self.mark.updateGeometry()
        self.mark.update()
        self.addButton.setText("" if narrow else self.T("Add folder"))
        self.commandButton.setText("" if narrow else self.T("Commands"))
        for b in (self.scan, self.settingsButton, self.addButton, self.commandButton):
            tight = width < 560 and not b.text()
            b.setMinimumWidth(38 if tight else 0)
            b.setMaximumWidth(38 if tight else 16777215)
        short = height < 680 or width < 680
        self.compactLetter = short
        for b, key in ((self.star, "Favorite"), (self.propertiesButton, "Properties"),
                       (self.views[2], "Details")):
            b.setText("" if width < 900 else self.T(key))
        # The narrowest tiles keep the letter's actions on a single line.
        tiny = width < 420
        self.launch.setStyleSheet('padding-left:10px; padding-right:10px' if tiny else '')
        for b in (self.star, self.propertiesButton, self.views[2], self.moreButton):
            b.setMaximumWidth(38 if tiny else 16777215)
        self.statusBar().setVisible(height >= 520)
        self.gameTitle.setSizes(*((23, 16) if short else (36, 22)))
        self.poster.setVisible(width >= 540)
        side = (130, 128) if short else (230, 196)
        if height < 520:
            side = (110, 96)
        self.poster.setFixedSize(*side)
        layout = self.stage.layout()
        margin = 11 if width < 420 else 14 if short else 22
        layout.setContentsMargins(margin, 12 if short else 18, margin, 12 if short else 18)
        self.subtitle.setVisible(height >= 500)
        self.kicker.setVisible(height >= 560)
        for key, title in SHELVES:
            self.tab_text(key, title)

    def tab_text(self, key, title):
        counts = {"all": len(self.games), "favorites": sum(g.favorite for g in self.games),
                  "recent": sum(bool(g.last_played) for g in self.games)}
        text = self.T(title)
        if self.width() < 560 and key == "recent":
            text = self.T("Recent")
        if self.width() >= 880:
            text += f"  {counts[key]}"
        self.navigation[key].setText(text)

    def navigate(self, shelf, engine):
        self.shelf, self.engine = shelf, engine
        self.engines.blockSignals(True)
        self.engines.setCurrentIndex(self.engines.findData(engine))
        self.engines.blockSignals(False)
        if shelf == "recent":
            self.sort.setCurrentIndex(1)
        self.refresh()

    def reset_filter(self):
        if not self.games:
            self.add_folder()
        else:
            self.search.clear()
            self.navigate("all", "")

    def escape(self):
        """Back out one step: close details, then clear the search and filters."""
        if self.views[2].isChecked() and self.stage.isVisible():
            self.views[2].click()
        elif self.search.text() or self.engine or self.shelf != "all":
            self.search.clear()
            self.navigate("all", "")
        self.grid.setFocus()

    def view(self, key):
        if key == "details":
            if self.fade is not None:
                self.fade.stop()
                self.fade.deleteLater()
                self.fade = None
                self.info.parentWidget().setGraphicsEffect(None)
            self.info.parentWidget().setVisible(self.views[2].isChecked())
            self.details()
            QTimer.singleShot(0, self.fit)
            if self.views[2].isChecked() and not self.cfg["ui"]["reduce_motion"]:
                pane = self.info.parentWidget()
                effect = QGraphicsOpacityEffect(pane)
                pane.setGraphicsEffect(effect)
                self.fade = QPropertyAnimation(effect, b"opacity", self)
                self.fade.setDuration(180)
                self.fade.setStartValue(0.2)
                self.fade.setEndValue(1.0)
                self.fade.setEasingCurve(QEasingCurve.OutCubic)
                self.fade.finished.connect(lambda: pane.setGraphicsEffect(None))
                self.fade.start()
        else:
            self.tiles = key == "grid"
            self.set_view()
            self.grid.doItemsLayout()
            QTimer.singleShot(0, self.fit)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'poster'):
            self.adapt()
            self.details()
        QTimer.singleShot(0, self.fit)

    def eventFilter(self, obj, event):
        if event.type() == event.Type.Resize and obj is self.grid.viewport():
            QTimer.singleShot(0, self.fit)
        return super().eventFilter(obj, event)

    def fit(self):
        """Size the stamps: the configured cover size is the largest; smaller
        windows print smaller stamps so that whole rows stay visible."""
        g = self.grid
        if not self.tiles:
            if g.count() and g.visualItemRect(g.item(0)).width() != g.viewport().width():
                g.doItemsLayout()
            return
        ui = self.cfg["ui"]
        width, height = g.viewport().width(), g.viewport().height()
        gap = 14 if self.theme.compact else 26
        # A very short page keeps one line of title and prints small stamps.
        g.strip = 30 if height < 230 else 46 if self.theme.compact else 58
        chrome = 2 * paint.MARGIN + paint.FOOT + g.strip + 8
        rows = 2 if height > 430 else 1
        smallest = 48 if height < 230 else 96
        scale = min(1.0, max(smallest, height / rows - chrome) / ui["cover_h"],
                    max(64, width / 2 - 2 * paint.MARGIN - gap - 2) / ui["cover_w"])
        scale = max(scale, min(1.0, smallest / ui["cover_h"]))
        art = (int(ui["cover_w"] * scale) // 4 * 4, int(ui["cover_h"] * scale) // 4 * 4)
        columns = max(1, width // (art[0] + 2 * paint.MARGIN + gap))
        cell = QSize(max(60, (width - 2) // columns), art[1] + chrome + (0 if self.theme.compact else 8))
        if art != self.art or cell != self.cell or g.gridSize() != cell:
            self.art, self.cell = art, cell
            g.setGridSize(cell)
            g.doItemsLayout()
            if g.currentItem():
                g.scrollToItem(g.currentItem())

    def set_view(self):
        g = self.grid
        g.tiles = self.tiles
        self.views[0].setChecked(self.tiles)
        self.views[1].setChecked(not self.tiles)
        g.setViewMode(g.ViewMode.IconMode if self.tiles else g.ViewMode.ListMode)
        g.setMovement(g.Movement.Static)
        g.setGridSize(self.cell if self.tiles else QSize())
        g.setSpacing(0)
        g.setDragEnabled(False)
        g.setAcceptDrops(False)
        g.viewport().setAcceptDrops(False)

    def refresh(self):
        before = self.grid.currentItem()
        gid = before.data(ROLE) if before else None
        self.lookup = {g.gid: g for g in self.games}
        rows = catalog.visible(
            self.games,
            self.search.text(),
            self.engine,
            self.shelf,
            config.OPTIONS["order"][self.sort.currentIndex()],
        )
        for key, b in self.navigation.items():
            b.setChecked(key == self.shelf)
        for key, title in SHELVES:
            self.tab_text(key, title)
        self.grid.blockSignals(True)
        self.grid.clear()
        self.coverRows = {}
        selected = 0
        for i, g in enumerate(rows):
            self.coverRows.setdefault(g.cover, []).append(i)
            item = QListWidgetItem(g.title)
            item.setData(ROLE, g.gid)
            item.setToolTip(g.title + "\n" + g.label + "\n" + g.path)
            self.grid.addItem(item)
            if g.gid == gid:
                selected = i
        self.grid.setCurrentRow(selected)
        self.grid.blockSignals(False)
        self.grid.setVisible(bool(rows))
        self.emptyPage.setVisible(not rows)
        self.rubber.setVisible(bool(self.games))
        self.emptyTitle.setText(
            self.T("No matches" if self.games else "Nothing here yet")
        )
        self.hint.setText(
            self.T("Try another collection or engine.") if self.games
            else self.T("Drop a game folder here to begin.")
        )
        self.start.setText(self.T("Clear filters" if self.games else "Add folder"))
        self.start.setAccessibleName(self.start.text())
        self.details()
        self.statusBar().showMessage(
            (self.T("Playing") + "  ·  " + self.running.title)
            if self.running
            else f"{len(rows)} / {len(self.games)} {self.T('games')}  ·  "
                 f"{sum(g.favorite for g in self.games)} ★"
        )
        QTimer.singleShot(0, self.fit)

    def sorting(self, n):
        text = f'{self.T("Scanning…")}  ·  {self.T("Folders")} {n}'
        self.busy.setText(text)
        self.statusBar().showMessage(text)

    def current(self):
        item = self.grid.currentItem()
        return self.lookup.get(item.data(ROLE)) if item else None

    def thumbnail(self, path):
        for row in self.coverRows.get(path, []):
            self.grid.update(self.grid.model().index(row, 0))
        if len(self.thumbs.pending) < 3:
            self.grid.viewport().update()
        if self.current() and (self.current().cover == path or
                               (self.waitPoster and len(self.thumbs.pending) < 6)):
            self.updatePoster()

    def updatePoster(self):
        g = self.current()
        if not g:
            return
        scale = self.devicePixelRatioF()
        width = self.poster.width() - 2 * paint.MARGIN - 8
        height = self.poster.height() - 2 * paint.MARGIN - paint.FOOT - 8
        pix = self.thumbs.get(g.cover, round(width * scale), round(height * scale))
        self.waitPoster = pix is None
        if pix is not None and not pix.isNull():
            pix.setDevicePixelRatio(scale)
        playing = self.running is not None and self.running.gid == g.gid
        self.poster.show_game(g, pix, self.T('IN THE MAIL') if playing else '')

    def details(self):
        g = self.current()
        if self.stage.isHidden() == bool(g):
            QTimer.singleShot(0, self.fit)
        self.stage.setVisible(bool(g))
        if not g:
            return
        self.updatePoster()
        row = self.grid.currentRow() + 1
        self.kicker.setText(f'{g.label}   ·   № {row:03d}')
        self.gameTitle.setText(g.title)
        self.gameTitle.setToolTip(g.title)
        last = (time.strftime('%d.%m.%Y %H:%M', time.localtime(g.last_played))
                if g.last_played else self.T('Never'))
        self.subtitle.setText(f'{g.play_count} {self.T("plays")}  ·  {self.T("Last played")}: {last}')
        if self.height() < 560:
            self.subtitle.setText(f'{paint.SHORT.get(g.engine, g.label)}  ·  {g.play_count} {self.T("plays")}')
        playing = self.running is not None and self.running.gid == g.gid
        self.launch.setText(self.T('Playing…' if playing else 'Play'))
        self.launch.setEnabled(not self.task)
        self.star.setChecked(g.favorite)
        for b, name in ((self.star, 'star'), (self.views[2], 'details')):
            b.setIcon(icon(name, self.theme.paper if b.isChecked() else self.theme.paper_ink))
        added = time.strftime('%d.%m.%Y', time.localtime(g.added))
        path = html.escape(g.path.encode('utf-8', 'replace').decode()).replace('/', '/\u200b')
        values = [(self.T('Added'), added),
                  (self.T('Runner'), html.escape(g.runner or self.T('Automatic'))),
                  (self.T('Last exit code'),
                   '—' if g.last_exit_code is None else html.escape(str(g.last_exit_code))),
                  (self.T('Path'), path)]
        memo = g.memo if len(g.memo) <= 160 else g.memo[:159] + '…'
        if memo:
            values.insert(0, (self.T('Notes'), html.escape(memo)))
        short = {self.T('Notes'), self.T('Path')}
        lines = ['   ·   '.join(f'<b>{k}:</b> {v}' for k, v in values if k not in short)]
        lines += [f'<b>{k}:</b> {v}' for k, v in values if k in short]
        self.stats.setText('<br>'.join(lines))
        self.stats.setToolTip(g.memo)

    def game_menu(self):
        menu = QMenu(self)
        for k, slot in self.actions().items():
            if k in ('Rename', 'Change cover', 'Remove'):
                menu.addSeparator()
            seq = self.cfg['ui']['shortcuts'].get(k, '')
            menu.addAction(self.T(k) + '\t' + seq, lambda checked=False, fn=slot: fn())
            if k == "Remove":
                break
        menu.addSeparator()
        menu.addAction(self.T('Details') + '\t' + self.cfg['ui']['shortcuts'].get('Details', ''),
                       self.views[2].click)
        return menu

    def context(self, pos):
        if pos.x() < 0 and self.grid.currentItem():
            pos = self.grid.visualItemRect(self.grid.currentItem()).center()
        if not self.grid.itemAt(pos):
            return
        if not self.grid.itemAt(pos).isSelected():
            self.grid.setCurrentItem(self.grid.itemAt(pos))
        menu = self.game_menu()
        menu.exec(self.grid.viewport().mapToGlobal(pos))
        menu.deleteLater()

    def more(self):
        if not self.current():
            return
        menu = self.game_menu()
        size = menu.sizeHint()
        corner = self.moreButton.mapToGlobal(self.moreButton.rect().topLeft())
        corner.setY(corner.y() - size.height())
        menu.exec(corner)
        menu.deleteLater()

    def actions(self):
        return {
            "Play": self.play,
            "Favorite": self.favorite,
            "Properties": self.properties,
            "Rename": self.rename,
            "Open folder": lambda: self.current() and self.open(self.current().path),
            "Change cover": lambda: self.cover("new"),
            "Clear cover": lambda: self.cover("clear"),
            "Regenerate cover": lambda: self.cover("regen"),
            "Remove": self.remove,
            "Commands": self.menu,
            "Help": lambda: self.menu(True),
            "Search": self.search.setFocus,
            "Scan": self.rescan,
            "Add folder": self.add_folder,
            "Settings": self.settings,
            "In-game shortcuts": lambda: self.settings("shortcuts"),
            "Cheats": lambda: self.settings("cheats"),
            "Cheat diagnostics": self.cheat_diagnostics,
            "Ignored games": self.restore,
            "Clean missing entries": self.clean,
            "Log": lambda: self.open(config.LOG_FILE),
            "Grid": self.views[0].click,
            "List": self.views[1].click,
            "Details": self.views[2].click,
            "All games": self.navigation['all'].click,
            "Favorites": self.navigation['favorites'].click,
            "Recently played": self.navigation['recent'].click,
            "Next game": lambda: self.grid.setCurrentRow(min(self.grid.count()-1,self.grid.currentRow()+1)),
            "Previous game": lambda: self.grid.setCurrentRow(max(0,self.grid.currentRow()-1)),
            "Quit": self.close,
        }

    def open(self, path):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.error(path)

    def persist(self):
        # Merge with the file instead of overwriting it: `rpgl run` may have
        # recorded plays while this window was open.
        try:
            library.persist(self.games, self.synced)
        except OSError as exc:  # for example an index that cannot be read
            self.error(str(exc))
        self.refresh()

    def favorite(self):
        if self.current():
            self.current().favorite = not self.current().favorite
            self.persist()

    def rename(self):
        g = self.current()
        if g:
            name, ok = QInputDialog.getText(
                self, "RPGLaunch", self.T("Rename"), text=g.title
            )
            if ok:
                g.alias = name.strip()
                self.persist()

    def cover(self, mode):
        g = self.current()
        if not g:
            return
        path = "-"
        if mode == "new":
            path = QFileDialog.getOpenFileName(
                self, self.T("Change cover"), "", "Images (*.png *.jpg *.jpeg *.webp)"
            )[0]
            if not path:
                return
            if not QImageReader(path).canRead():
                self.error(path)
                return
        elif mode == "regen":
            path = str(covers.extract(Path(g.path), g.engine, g.gid, True))
        g.cover = path
        self.thumbs.clear()
        self.persist()

    entry_dialog = Entries

    def remove(self, rows=None):
        if self.task:
            self.error(self.T("Close the game or finish scanning first."))
            return
        clean = rows is not None
        if not clean:
            rows = [self.lookup[i.data(ROLE)] for i in self.grid.selectedItems()]
        if not rows:
            self.statusBar().showMessage(self.T("No matches"))
            return
        if self.entry_dialog(self, rows).exec():
            if not clean and self.cfg["ui"]["remove"] == "ignore":
                library.save_ignored(library.ignored() + rows)
            self.games = catalog.exclude(self.games, rows)
            self.persist()

    def clean(self):
        self.remove([g for g in self.games if not Path(g.path).is_dir()])

    def restore(self):
        if self.task:
            return
        rows = library.ignored()
        d = self.entry_dialog(self, rows, True)
        if d.exec():
            chosen = [rows[i.row()] for i in d.items.selectedIndexes()]
            library.save_ignored(catalog.exclude(rows, chosen))
            self.games = library.merge(self.games, chosen)
            self.persist()

    def start_work(self, fn, finish):
        self.task = finish

        def worker():
            try:
                result = fn()
            except Exception as exc:
                self.done.emit(None, str(exc))
                return
            self.done.emit(result, None)

        threading.Thread(target=worker, daemon=False).start()

    def finish(self, value, err):
        callback, self.task = self.task, None
        self.busy.hide()
        self.scan.setText("")
        self.running = None
        if err is not None:
            self.refresh()
            self.error(err)
        else:
            callback(value)

    def play(self):
        g = self.current()
        if self.task or not g:
            return
        cfg = copy.deepcopy(self.cfg)
        self.running = copy.deepcopy(g)

        def finished(result):
            game, code = result
            for field in ("last_played", "play_count", "runner", "last_exit_code"):
                setattr(g, field, getattr(game, field))
            self.persist()
            if code:
                self.error(f"{g.title}: {code}")

        self.start_work(
            lambda: (self.running, launcher.run(self.running, cfg)), finished
        )
        self.refresh()

    def rescan(self):
        if self.task:
            if not self.running:
                self.stop.set()
            return
        self.stop.clear()
        self.busy.setText(self.T("Scanning…"))
        self.busy.show()
        self.scan.setText(self.T("Cancel"))
        cfg = copy.deepcopy(self.cfg)
        n = 0

        def visit(_):
            nonlocal n
            n += 1
            if n % 16 == 1:
                self.progress.emit(n)
            return not self.stop.is_set()

        def scan():
            rows = library.scan(cfg, visit)
            for g in rows:
                if self.stop.is_set():
                    break
                try:
                    g.cover = str(covers.extract(Path(g.path), g.engine, g.gid))
                except Exception as exc:
                    config.warn(g.path, exc)
            return rows

        def finished(rows):
            if not self.stop.is_set():
                self.games = library.merge(self.games, rows)
                self.persist()
            else:
                self.refresh()

        self.start_work(scan, finished)

    def add_folder(self, path=None):
        if self.task:
            return
        folder = path or QFileDialog.getExistingDirectory(self, self.T("Add folder"))
        if folder:
            if folder not in self.cfg["library_paths"]:
                self.cfg["library_paths"].append(folder)
                try:
                    config.save(self.cfg)
                except OSError as exc:
                    self.error(str(exc))
            self.rescan()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and e.mimeData().urls()[0].isLocalFile():
            e.acceptProposedAction()
            self.veil.setGeometry(self.centralWidget().rect())
            self.veil.raise_()
            self.veil.show()

    def dragLeaveEvent(self, e):
        self.veil.hide()

    def dropEvent(self, e):
        self.veil.hide()
        folder = e.mimeData().urls()[0].toLocalFile()
        if Path(folder).is_dir():
            self.add_folder(folder)
            e.acceptProposedAction()

    def closeEvent(self, e):
        if self.task:
            e.ignore()
            self.error(self.T("Close the game or finish scanning first."))
        else:
            e.accept()

    def menu(self, help_only=False):
        from .ui.palette import Palette

        Palette(self, help_only).exec()

    def cheat_diagnostics(self):
        from .ui.settings import diagnostics
        diagnostics(self)

    def settings(self, section=None):
        from .ui.settings import Settings, GROUPS

        dialog = Settings(self)
        if section in ('cheats', 'shortcuts'):
            dialog.nav.setCurrentRow(list(GROUPS.values()).index(section))
        if dialog.exec():
            self.build()

    def properties(self):
        from .ui.settings import Properties

        if self.current():
            Properties(self, self.current()).exec()

    def bindings(self):
        from PySide6.QtGui import QShortcut, QKeySequence

        actions = self.actions()
        for name, seq in self.cfg["ui"]["shortcuts"].items():
            if seq and name in actions:
                local = name in ("Play", "Remove", "Rename", "Favorite", "Properties")
                key = QShortcut(
                    QKeySequence(seq), self.grid if local else self.centralWidget()
                )
                key.setContext(Qt.WidgetShortcut if local else Qt.WindowShortcut)
                key.setAutoRepeat(False)
                key.activated.connect(actions[name])
        self.grid.setFocus()
        QTimer.singleShot(0, self.fit)


def main(cfg):
    app = QApplication([])
    app.setStyle("Fusion")
    win = Window(cfg)
    sys.excepthook = lambda typ, e, tb: win.error(e)
    win.showMaximized() if cfg["ui"]["maximized"] else win.show()
    return app.exec()
