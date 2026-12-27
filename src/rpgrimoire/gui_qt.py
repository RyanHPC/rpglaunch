"""Qt library. File operations are limited to the XDG catalog and cover cache."""

import copy
import sys
import threading
import time
from pathlib import Path
from PySide6.QtCore import Qt, QSize, Signal, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFont, QImageReader
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QListWidget,
    QListWidgetItem,
    QLineEdit,
    QMenu,
    QFileDialog,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QComboBox,
    QInputDialog,
)
from . import config, covers, launcher, library, catalog, detect
from .ui.widgets import Theme, Cards, ROLE, app_icon, button, icon
from .ui.thumbs import Thumbs
from .ui.dialogs import Entries, Sheet, label
from .ui.strings import translate


def panel(parent, horizontal=False, name="panel", pad=16):
    w = QWidget()
    w.setObjectName(name)
    parent.addWidget(w)
    layout = (QHBoxLayout if horizontal else QVBoxLayout)(w)
    layout.setContentsMargins(pad, pad, pad, pad)
    layout.setSpacing(10)
    return layout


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
        self.progress.connect(
            lambda n: self.statusBar().showMessage(f'{self.T("Folders")}  /  {n}')
        )
        self.setAcceptDrops(True)
        font = QFont()
        font.setFamilies(['Inter','Noto Sans','DejaVu Sans','sans-serif'])
        self.setFont(font)
        self.setWindowTitle("RPGrimoire")
        self.resize(1280, 820)
        self.build()
        if config.PROBLEMS:
            QTimer.singleShot(0, lambda: self.error("\n".join(config.PROBLEMS[:5])))

    def T(self, key):
        return translate(self.cfg, key)

    def error(self, exc):
        self.record_error(exc)
        self.error_sheet(exc)

    def record_error(self, exc):
        try:
            with config.LOG_FILE.open("a", encoding="utf-8") as log:
                print("Qt:", exc, file=log)
        except OSError:
            pass

    def error_sheet(self, exc):
        from PySide6.QtWidgets import QPlainTextEdit
        dialog = Sheet(self, 'Operation failed', 600, 320)
        message = QPlainTextEdit(str(exc))
        message.setReadOnly(True)
        dialog.body.addWidget(message)
        dialog.body.addWidget(label(str(config.LOG_FILE), 'hint'))
        dialog.body.addWidget(self.btn('Close', dialog.accept, '', 'primary'))
        dialog.exec()

    def build(self):
        ui = self.cfg["ui"]
        self.theme = t = Theme(ui)
        self.setStyleSheet(t.css())
        self.tiles = ui["view"] == "grid"
        self.base_cell = self.cell = QSize(
            ui["cover_w"] + 2 * t.pad, ui["cover_h"] + 54 + 2 * t.pad
        )
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        header = panel(root, True, pad=17)
        logo = label("")
        logo.setPixmap(app_icon().pixmap(34, 34))
        header.addWidget(logo)
        header.addWidget(label("RPGrimoire", "brand"))
        header.addSpacing(18)
        self.navigation = {}
        for key, title, symbol in [
            ("all", "Library", "all"),
            ("favorites", "Favorites", "star"),
            ("recent", "Recently played", "recent"),
        ]:
            b = self.btn(title, lambda k=key: self.navigate(k, ""), symbol, "nav")
            b.setCheckable(True)
            header.addWidget(b)
            self.navigation[key] = b
        header.addStretch()
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText(self.T("Search games…"))
        self.search.addAction(icon("search", t.dim), QLineEdit.LeadingPosition)
        self.search.textChanged.connect(self.refresh)
        self.search.returnPressed.connect(lambda: self.grid.setFocus())
        self.search.setMaximumWidth(300)
        header.addWidget(self.search, 1)
        header.addWidget(self.btn("", self.settings, "settings", "flat", "Settings"))
        header.addWidget(self.btn("", self.menu, "more", "flat", "Commands"))
        main = panel(root, True, "", 0)
        main.setSpacing(0)
        stage = panel(main, name="stage", pad=24)
        self.waitPoster = False
        self.stage = stage.parentWidget()
        self.stage.setFixedWidth(336)
        stage.addStretch()
        self.poster = label('')
        self.poster.setFixedSize(270, 350)
        self.poster.setAlignment(Qt.AlignCenter)
        stage.addWidget(self.poster, 0, Qt.AlignCenter)
        stage.addSpacing(8)
        self.gameTitle = label('', 'title')
        self.gameTitle.setTextFormat(Qt.PlainText)
        stage.addWidget(self.gameTitle)
        self.subtitle = label('', 'hint')
        stage.addWidget(self.subtitle)
        self.info = panel(stage, pad=8)
        self.stats = label('', 'hint')
        self.info.addWidget(self.stats)
        self.info.parentWidget().hide()
        self.fade = None
        stage.addSpacing(6)
        actions = QHBoxLayout()
        stage.addLayout(actions)
        self.launch = self.btn('Play', self.play, '', 'primary')
        actions.addWidget(self.launch, 1)
        self.star = self.btn('', self.favorite, 'star', 'flat', 'Favorite')
        self.star.setCheckable(True)
        actions.addWidget(self.star)
        actions.addWidget(self.btn('', self.properties, 'settings', 'flat', 'Properties'))
        stage.addStretch()
        center = panel(main, False, "", 22)
        bar = QHBoxLayout()
        center.addLayout(bar)
        self.heading = label("", "title")
        bar.addSpacing(8)
        bar.addWidget(self.heading)
        self.count = label("", "number")
        bar.addWidget(self.count)
        bar.addStretch()
        self.engines = QComboBox()
        self.engines.addItem(self.T('ENGINES'), '')
        for key in detect.ALL_ENGINES:
            self.engines.addItem(detect.ENGINE_LABEL[key], key)
        self.engines.currentIndexChanged.connect(
            lambda: self.navigate(self.shelf, self.engines.currentData()))
        bar.addWidget(self.engines)
        self.sort = QComboBox()
        self.sort.addItems(
            [
                self.T(k)
                for k in ("Name", "Last played", "Most played", "Engine", "Date added")
            ]
        )
        self.sort.setCurrentIndex(config.OPTIONS["order"].index(ui["order"]))
        self.sort.currentIndexChanged.connect(self.refresh)
        bar.addWidget(self.sort)
        self.views = []
        for k in ("grid", "list", "details"):
            b = self.btn("", lambda key=k: self.view(key), k, "flat", k.title())
            b.setCheckable(True)
            self.views.append(b)
            bar.addWidget(b)
        self.scan = self.btn("", self.rescan, "scan", "flat", "Scan")
        if self.task and not self.running:
            self.scan.setText(self.T('Cancel'))
        bar.addWidget(self.scan)
        bar.addWidget(self.btn("", self.add_folder, "plus", "primary", "Add folder"))
        self.grid = g = QListWidget()
        g.setObjectName('shelf')
        g.setMouseTracking(True)
        g.setUniformItemSizes(True)
        g.setResizeMode(g.ResizeMode.Adjust)
        g.setSelectionMode(g.SelectionMode.ExtendedSelection)
        g.setVerticalScrollMode(g.ScrollMode.ScrollPerPixel)
        g.setItemDelegate(Cards(self))
        g.itemDoubleClicked.connect(lambda *_: self.play())
        g.currentItemChanged.connect(self.details)
        g.setContextMenuPolicy(Qt.CustomContextMenu)
        g.customContextMenuRequested.connect(self.context)
        center.addWidget(g, 1)
        self.empty = panel(center, False, "", 22)
        self.empty.addStretch()
        insignia=label('')
        insignia.setPixmap(icon('sword',t.accent,64).pixmap(64,64))
        self.empty.addWidget(insignia,0,Qt.AlignCenter)
        self.emptyTitle = label("", "title")
        self.emptyTitle.setAlignment(Qt.AlignCenter)
        self.empty.addWidget(self.emptyTitle)
        self.hint = label("", "hint")
        self.hint.setAlignment(Qt.AlignCenter)
        self.empty.addWidget(self.hint)
        self.start = self.btn("", self.reset_filter, "plus", "primary")
        self.empty.addWidget(self.start, 0, Qt.AlignCenter)
        self.empty.addWidget(self.btn('Settings', self.settings, 'settings', 'flat'), 0, Qt.AlignCenter)
        self.empty.addStretch()
        self.busy = label(self.T('Scanning…'), 'number')
        self.busy.setVisible(bool(self.task and not self.running))
        root.addWidget(self.busy)
        self.set_view()
        self.refresh()
        self.bindings()

    def btn(self, key, slot, symbol="", style="", tip=""):
        b = button(
            ("  " if key and symbol else "") + self.T(key),
            slot,
            style,
            symbol,
            self.theme.on if style == "primary" else self.theme.dim if style == "nav" else self.theme.ink,
        )
        b.setToolTip(self.T(tip or key))
        b.setAccessibleName(b.toolTip())
        return b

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

    def view(self, key):
        if key == "details":
            if self.fade is not None:
                self.fade.stop()
                self.fade.deleteLater()
                self.fade = None
                self.info.parentWidget().setGraphicsEffect(None)
            self.info.parentWidget().setVisible(self.views[2].isChecked())
            QTimer.singleShot(0, self.fit)
            self.details()
            if self.views[2].isChecked() and not self.cfg["ui"]["reduce_motion"]:
                from PySide6.QtCore import QPropertyAnimation
                from PySide6.QtWidgets import QGraphicsOpacityEffect

                effect = QGraphicsOpacityEffect(self)
                self.info.parentWidget().setGraphicsEffect(effect)
                self.fade = QPropertyAnimation(effect, b"opacity", self)
                self.fade.setDuration(160)
                self.fade.setStartValue(0.3)
                self.fade.setEndValue(1.0)
                from PySide6.QtCore import QEasingCurve
                self.fade.setEasingCurve(QEasingCurve.OutCubic)
                pane = self.info.parentWidget()
                self.fade.finished.connect(lambda: pane.setGraphicsEffect(None))
                self.fade.start()
        else:
            self.tiles = key == "grid"
            self.set_view()
            self.grid.doItemsLayout()
            QTimer.singleShot(0, self.fit)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        QTimer.singleShot(0, self.fit)

    def fit(self):
        if self.tiles:
            width = self.grid.width() - 18
            count = max(1, width // self.base_cell.width())
            self.cell = QSize(max(90, width // count), self.base_cell.height())
            if self.grid.gridSize() != self.cell:
                self.grid.setGridSize(self.cell)

    def set_view(self):
        g = self.grid
        self.views[0].setChecked(self.tiles)
        self.views[1].setChecked(not self.tiles)
        g.setViewMode(g.ViewMode.IconMode if self.tiles else g.ViewMode.ListMode)
        g.setMovement(g.Movement.Static)
        g.setGridSize(self.cell if self.tiles else QSize())
        g.setSpacing(0)
        g.setAcceptDrops(False)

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
        self.heading.setText(
            self.T(
                {
                    "all": "Library",
                    "favorites": "Favorites",
                    "recent": "Recently played",
                }[self.shelf]
            )
        )
        self.count.setText(str(len(rows)))
        self.grid.blockSignals(True)
        self.grid.clear()
        self.coverRows = {}
        selected = 0
        for i, g in enumerate(rows):
            self.coverRows.setdefault(g.cover,[]).append(i)
            item = QListWidgetItem(g.title)
            item.setData(ROLE, g.gid)
            item.setToolTip(g.label + "\n" + g.path)
            self.grid.addItem(item)
            if g.gid == gid:
                selected = i
        self.grid.setCurrentRow(selected)
        self.grid.blockSignals(False)
        self.grid.setVisible(bool(rows))
        self.empty.parentWidget().setVisible(not rows)
        self.emptyTitle.setText(
            self.T("No matches" if self.games else "Nothing here yet")
        )
        self.hint.setText(
            self.T("Try another collection or engine.") if self.games else self.T("Drop a game folder here to begin.")
        )
        self.start.setText(self.T("Clear filters" if self.games else "Add folder"))
        self.details()
        self.statusBar().showMessage(
            (self.T("Playing") + "   /   " + self.running.title)
            if self.running
            else f"  {len(rows)} / {len(self.games)} {self.T('games')}     ·     {sum(g.favorite for g in self.games)} ★"
        )

    def current(self):
        item = self.grid.currentItem()
        return self.lookup.get(item.data(ROLE)) if item else None

    def thumbnail(self, path):
        for row in self.coverRows.get(path,[]):
            self.grid.update(self.grid.model().index(row,0))
        if len(self.thumbs.pending)<3:
            self.grid.viewport().update()
        if self.current() and (self.current().cover == path or
                               (self.waitPoster and len(self.thumbs.pending) < 6)):
            self.updatePoster()

    def updatePoster(self):
        g = self.current()
        scale = self.devicePixelRatioF()
        pix = self.thumbs.get(g.cover, round(270*scale), round(350*scale))
        self.waitPoster = pix is None
        if pix is None or pix.isNull():
            pix = icon('sword', self.theme.accent, 96).pixmap(96, 96)
        else:
            pix.setDevicePixelRatio(scale)
        self.poster.setPixmap(pix)

    def details(self):
        g = self.current()
        if self.stage.isHidden() == bool(g):
            QTimer.singleShot(0, self.fit)
        self.stage.setVisible(bool(g))
        if not g:
            return
        self.updatePoster()
        self.gameTitle.setText(self.gameTitle.fontMetrics().elidedText(g.title, Qt.ElideRight, 284))
        self.gameTitle.setToolTip(g.title)
        self.subtitle.setText(f'{g.label}    ·    {g.play_count} {self.T("play" if g.play_count == 1 else "plays")}')
        self.launch.setEnabled(not self.task)
        self.star.setChecked(g.favorite)
        last = (time.strftime('%Y-%m-%d %H:%M', time.localtime(g.last_played))
                if g.last_played else self.T('Never'))
        self.stats.setText(self.T('Last played') + '   /   ' + last + '\n' +
                           self.T('Notes') + '   /   ' + g.memo[:22])
        self.stats.setTextFormat(Qt.PlainText)
        self.stats.setToolTip(g.memo)

    def context(self, pos):
        if pos.x() < 0 and self.grid.currentItem():
            pos = self.grid.visualItemRect(self.grid.currentItem()).center()
        if not self.grid.itemAt(pos):
            return
        if not self.grid.itemAt(pos).isSelected():
            self.grid.setCurrentItem(self.grid.itemAt(pos))
        menu = QMenu(self)
        actions = self.actions()

        def add(target, k):
            seq = self.cfg['ui']['shortcuts'].get(k,'')
            target.addAction(self.T(k)+'\t'+seq, lambda checked=False, fn=actions[k]: fn())
        for k in ('Play', 'Favorite'):
            add(menu, k)
        covers_menu = menu.addMenu(self.T('Cover'))
        for k in ('Change cover', 'Clear cover', 'Regenerate cover'):
            add(covers_menu, k)
        for k in ('Rename', 'Open folder', 'Properties'):
            add(menu, k)
        menu.addSeparator()
        add(menu, 'Remove')
        menu.exec(self.grid.viewport().mapToGlobal(pos))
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
        # Merge with the file instead of overwriting it: `rpgrimoire run` may have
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

    def ask_name(self, game):
        return QInputDialog.getText(self, "RPGrimoire", self.T("Rename"), text=game.title)

    def rename(self):
        g = self.current()
        if g:
            name, ok = self.ask_name(g)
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

    def dropEvent(self, e):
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
    # On Wayland the desktop file name is the window's app_id: it is how the
    # compositor finds rpgrimoire.desktop and its icon.
    app.setApplicationName("rpgrimoire")
    app.setDesktopFileName("rpgrimoire")
    app.setWindowIcon(app_icon())
    try:
        from .ui.lumen_window import LibraryWindow
        win = LibraryWindow(cfg)
    except Exception as exc:
        print(f"Qt Quick unavailable: {exc}", file=sys.stderr)
        win = Window(cfg)
    sys.excepthook = lambda typ, e, tb: win.error(e)
    win.showMaximized() if cfg["ui"]["maximized"] else win.show()
    return app.exec()
