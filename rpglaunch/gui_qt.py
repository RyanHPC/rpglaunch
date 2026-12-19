"""Grade de capas em PySide6."""
import subprocess
import threading
from pathlib import Path

from PySide6.QtCore import Qt, QSize, Signal, QObject
from PySide6.QtGui import QPixmap, QIcon, QAction
from PySide6.QtWidgets import (QApplication, QMainWindow, QListWidget,
                               QListWidgetItem, QToolBar, QLineEdit,
                               QStatusBar, QMenu, QMessageBox, QFileDialog)

from . import config, covers, launcher, library

ROLE = Qt.ItemDataRole.UserRole
QSS = """
QMainWindow, QListWidget { background: #15161a; color: #e6e6e6; }
QListWidget::item { margin: 8px; padding: 4px; border-radius: 8px; }
QListWidget::item:selected { background: #2b3a55; }
QToolBar { background: #1d1f25; border: 0; padding: 4px; }
QLineEdit { background: #25272e; color: #e6e6e6; border: 1px solid #333;
            border-radius: 6px; padding: 4px 8px; }
QStatusBar { background: #1d1f25; color: #9a9a9a; }
"""


class _Bus(QObject):
    finished = Signal(str, int)


class Window(QMainWindow):
    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.games = library.load_index()
        self.running = set()
        self.bus = _Bus()
        self.bus.finished.connect(self._on_finished)
        self.setWindowTitle("RPGLaunch")
        self.resize(1100, 720)
        if cfg.get("ui", {}).get("theme", "dark") == "dark":
            self.setStyleSheet(QSS)

        tb = QToolBar()
        tb.setMovable(False)
        self.addToolBar(tb)
        for text, slot in (("Scan", self.rescan),
                           ("Add folder", self.add_folder)):
            act = QAction(text, self)
            act.triggered.connect(slot)
            tb.addAction(act)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscar...")
        self.search.textChanged.connect(self.refresh)
        tb.addWidget(self.search)

        cw, ch = cfg["ui"]["cover_w"], cfg["ui"]["cover_h"]
        g = self.grid = QListWidget()
        g.setViewMode(QListWidget.ViewMode.IconMode)
        g.setIconSize(QSize(cw, ch))
        g.setGridSize(QSize(cw + 24, ch + 48))
        g.setResizeMode(QListWidget.ResizeMode.Adjust)
        g.setMovement(QListWidget.Movement.Static)
        g.setWordWrap(True)
        g.itemActivated.connect(self.launch_item)
        g.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        g.customContextMenuRequested.connect(self.context_menu)
        self.setCentralWidget(g)
        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.refresh()

    def refresh(self):
        needle = self.search.text().lower().strip()
        self.grid.clear()
        n = 0
        for g in sorted(self.games, key=lambda x: x.name.lower()):
            if needle and needle not in g.name.lower():
                continue
            if not g.cover or not Path(g.cover).exists():
                g.cover = str(covers.extract(Path(g.path), g.engine, g.gid))
            item = QListWidgetItem(QIcon(QPixmap(g.cover)), g.name)
            item.setData(ROLE, g.gid)
            tip = f"{g.label}\n{g.path}"
            if g.has_movies:
                tip += f"\n{g.movie_count} cutscene(s): playback depends on runner"
            item.setToolTip(tip)
            self.grid.addItem(item)
            n += 1
        self.status.showMessage(f"{n} game(s)")

    def _game(self, item):
        gid = item.data(ROLE)
        return next((g for g in self.games if g.gid == gid), None)

    def launch_item(self, item):
        g = self._game(item)
        if g is None or g.gid in self.running:
            return
        self.running.add(g.gid)
        self.status.showMessage(f"Opening {g.name}...")

        def work():
            code = -1
            try:
                code = launcher.run(g, self.cfg)
            finally:
                self.bus.finished.emit(g.gid, code)
        threading.Thread(target=work, daemon=True).start()

    def _on_finished(self, gid, code):
        self.running.discard(gid)
        library.save_index(self.games)
        g = next((x for x in self.games if x.gid == gid), None)
        name = g.name if g else gid
        if code == -1:
            QMessageBox.warning(self, "RPGLaunch",
                                f"{name} did not open. Log:\n{config.LOG_FILE}")
        self.status.showMessage(f"{name} closed (code {code})")

    def context_menu(self, pos):
        item = self.grid.itemAt(pos)
        if item is None:
            return
        g = self._game(item)
        menu = QMenu(self)
        menu.addAction("Play").triggered.connect(lambda: self.launch_item(item))
        sub = menu.addMenu("Force runner")
        for key, label in (("", "Automatic"), ("easyrpg", "EasyRPG"),
                           ("mkxpz", "mkxp-z"), ("nwjs", "NW.js"),
                           ("nwjs_mv", "NW.js MV"), ("wine", "Wine")):
            act = sub.addAction(label)
            act.setCheckable(True)
            act.setChecked(g.runner_override == key)
            act.triggered.connect(lambda _=False, k=key: self._override(g, k))
        menu.addAction("Open folder").triggered.connect(
            lambda: subprocess.Popen(["xdg-open", g.path]))
        menu.exec(self.grid.mapToGlobal(pos))

    def _override(self, g, key):
        g.runner_override = key
        library.save_index(self.games)
        self.status.showMessage(f"{g.name}: runner = {key or 'automatic'}")

    def rescan(self):
        if self.running:
            self.status.showMessage("Close running games before scanning")
            return
        self.games = library.merge(self.games, library.scan(self.cfg))
        library.save_index(self.games)
        self.refresh()

    def add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Games folder")
        if folder and folder not in self.cfg["library_paths"]:
            self.cfg["library_paths"].append(folder)
            config.save(self.cfg)
        if folder:
            self.rescan()


def main(cfg):
    app = QApplication([])
    win = Window(cfg)
    win.show()
    return app.exec()
