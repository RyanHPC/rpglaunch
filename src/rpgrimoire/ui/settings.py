"""Schema-driven settings with a private draft. No write until Save."""

import copy
import json
import subprocess
import sys
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QScrollArea,
    QListWidget,
    QLineEdit,
    QComboBox,
    QSpinBox,
    QCheckBox,
    QFileDialog,
    QApplication,
    QMessageBox,
    QPlainTextEdit,
)
from .. import config, detect, provision, runners
from .dialogs import Sheet, label
from .widgets import button
from .strings import HELP, PT
from .forms import Conflict, friendly, save_profile, save_settings

from .sections import GROUPS, section as classify

def edit(value, key, T, choices=None):
    choices = choices or config.OPTIONS.get(key)
    if choices:
        ed = QComboBox()
        for v in choices:
            ed.addItem(T(v or "auto"), v)
        ed.setCurrentIndex(max(0, ed.findData(value)))
        return (
            ed,
            ed.currentData,
            lambda v: ed.setCurrentIndex(ed.findData(v)),
            ed.currentIndexChanged,
        )
    if isinstance(value, bool):
        ed = QCheckBox()
        ed.setChecked(value)
        return ed, ed.isChecked, ed.setChecked, ed.toggled
    if isinstance(value, int):
        ed = QSpinBox()
        ed.setRange(*config.LIMITS[key])
        ed.setValue(value)
        return ed, ed.value, ed.setValue, ed.valueChanged
    ed = QLineEdit()
    if isinstance(value, list):
        put = lambda v: ed.setText("; ".join(v))
        put(value)
        return (
            ed,
            lambda: [x.strip() for x in ed.text().split(";") if x.strip()],
            put,
            ed.textChanged,
        )
    ed.setText(value)
    return ed, ed.text, ed.setText, ed.textChanged


from PySide6.QtWidgets import QKeySequenceEdit
from PySide6.QtGui import QKeySequence
from .. import shortcuts


class Capture(QKeySequenceEdit):
    def __init__(self, dialog, name, value):
        super().__init__(QKeySequence(value))
        self.dialog, self.name = dialog, name
        self.line = self.findChild(QLineEdit)
        self.line.setReadOnly(True)
        self.setAccessibleName(dialog.T(name))

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.line.setText(self.dialog.T('Press a key…'))

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.line.setText(self.keySequence().toString())

    def keyPressEvent(self,event):
        key = event.key()
        if key in (Qt.Key_Shift, Qt.Key_Alt, Qt.Key_Control, Qt.Key_Meta):
            return
        dialog = self.dialog
        if key == Qt.Key_Escape:
            dialog.search.setFocus()
            return
        value = '' if key in (Qt.Key_Backspace, Qt.Key_Delete) else QKeySequence(event.keyCombination()).toString()
        value = shortcuts.normalize(value,None)
        if value is None:
            QMessageBox.warning(dialog, dialog.T('Shortcuts'), dialog.T('unsupported key'))
            return
        keys = dialog.draft['ui']['shortcuts']
        other = next((n for n in keys if n!=self.name and value and keys[n]==value),None)
        if other:
            if QMessageBox.question(dialog,dialog.T('Conflict'),
                dialog.T(other)+'   ·   '+value+'\n'+dialog.T('Swap bindings?')) != QMessageBox.Yes:
                return
            dialog.editors['shortcuts',other].setKeySequence(self.keySequence())
        self.setKeySequence(QKeySequence(value))
        self.focusNextChild()

    def keyReleaseEvent(self,event):
        event.accept()


class Guarded(Sheet):
    """Asks before Cancel, Esc or closing the window throws edits away."""

    def request_close(self):
        try:
            dirty = self.dirty()
        except ValueError:          # half typed input is unsaved too
            dirty = True
        if not dirty or QMessageBox.question(
                self, "RPGrimoire", self.T("Discard your changes?")) == QMessageBox.Yes:
            self.reject()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.request_close()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        event.ignore()
        self.request_close()


class Settings(Guarded):
    def __init__(self, w):
        super().__init__(w, "Settings", 1000, 700)
        self.w = w
        self.draft = copy.deepcopy(w.cfg)
        self.editors = {}
        self.search = QLineEdit()
        self.search.setPlaceholderText(self.T("Search settings…"))
        self.body.addWidget(self.search)
        row = QVBoxLayout()
        self.body.addLayout(row, 1)
        self.nav = QListWidget()
        self.nav.setObjectName('categories')
        from PySide6.QtCore import QSize
        self.nav.setFlow(QListWidget.LeftToRight)
        self.nav.setWrapping(True)
        self.nav.setResizeMode(QListWidget.Adjust)
        self.nav.setGridSize(QSize(183, 38))
        self.nav.setFixedHeight(132)
        self.nav.addItems([self.T(k) for k in GROUPS])
        row.addWidget(self.nav)
        content = QVBoxLayout()
        row.addLayout(content,1)
        self.sectionTitle = label('', 'brand')
        content.addWidget(self.sectionTitle)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        content.addWidget(self.scroll)
        self.nav.setCurrentRow(0)
        self.nav.currentRowChanged.connect(self.navigate)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter)
        self.populate()
        footer = self.footer("Save", self.save)
        self.resetSection = button(self.T("Reset section"), self.reset)
        footer.insertWidget(0, self.resetSection)
        self.filter()
        footer.insertWidget(1, button(self.T("Reset all"), self.reset_all))

    def populate(self):
        widget = QWidget()
        self.layoutRows = QVBoxLayout(widget)
        self.rows = []
        self.editors.clear()
        self.scroll.setWidget(widget)
        for group in (*GROUPS.values(), 'casefix'):
            if group in ('speed', 'toolbar', 'advanced'):
                continue
            if group == "tools":
                self.tools()
                continue
            if group == "shortcuts":
                from ..shortcuts import DEFAULTS

                for k in DEFAULTS:
                    self.field(group, group, k)
                continue
            keys = (
                list(config.DEFAULTS[group])
                if group
                else ["library_paths", "scan_max_depth"]
            )
            if group == "ui":
                keys = [
                    "theme",
                    "language",
                    "accent",
                    "density",
                    "view",
                    "cover_w",
                    "cover_h",
                    "reduce_motion",
                    "maximized",
                ]
            if group == "easyrpg":
                keys.append("soundfont")
            if group == "":
                keys.extend(["order", "remove"])
            for key in keys:
                path = (
                    "ui"
                    if key in ("order", "remove")
                    else "" if key == "soundfont" else group
                )
                self.field(classify(path, key), path, key)
        self.layoutRows.addStretch()
        self.filter()

    def field(self, section, path, k):
        if path == "shortcuts":
            from ..shortcuts import DEFAULTS

            d = self.draft["ui"]["shortcuts"]
            default = DEFAULTS[k]
        else:
            d = self.draft[path] if path else self.draft
            default = (config.DEFAULTS[path] if path else config.DEFAULTS)[k]
        name = detect.ENGINE_LABEL.get(k) or self.T(
            "Remove policy" if k == "remove" else k.replace("_", " ").capitalize()
        )
        if path == "runner_paths":
            name = runners.RUNNER_LABEL.get(k, k)
        if path == 'casefix':
            name = self.T('Casefix') + ' · ' + name
        choices = None
        if path == "preferred":
            choices = [
                "",
                *(
                    ["easyrpg"]
                    if k in detect.LCF_ENGINES
                    else ["mkxpz"] if k in detect.RGSS_ENGINES else ["nwjs", "nwjs_mv"]
                ),
                "wine",
            ]
        if path == "shortcuts":
            name = self.T(k)
            ed = Capture(self, k, d[k])
            if hasattr(ed, "setMaximumSequenceLength"):
                ed.setMaximumSequenceLength(1)
            get = lambda: ed.keySequence().toString()
            put = lambda v: ed.setKeySequence(QKeySequence(v))
            changed = ed.keySequenceChanged
        else:
            ed, get, put, changed = edit(d[k], k, self.T, choices)
        box = QWidget()
        box.setObjectName("setting")
        row = QHBoxLayout(box)
        info = QVBoxLayout()
        row.addLayout(info, 1)
        heading = label(name)
        info.addWidget(heading)
        hint = HELP.get(k, HELP.get("runner") if path == "preferred" else None)
        detail = (
            hint[int(self.w.cfg["ui"]["language"] == "pt-BR")]
            if hint
            else (
                path
                + "."
                + k
                + "   /   "
                + self.T("Default")
                + ": "
                + str(default or "—")
            )
        )
        if path == "runner_paths":
            detail = self.T('Local executable or automatic detection')
        if path == "shortcuts":
            detail = self.T("Default") + "   /   " + default
        if path=='cheats' and k in config.cheats.HOTKEYS:
            detail = self.T('In game · F6–F11 or Tab only')
        if path=='shortcuts':
            detail = self.T('Launcher')+'   ·   '+detail
        note = label(detail, 'hint')
        note.setWordWrap(True)
        info.addWidget(note)
        self.editors[path, k] = ed
        ed.setMinimumWidth(60 if type(default) is bool else 168)
        ed.setAccessibleName(name)
        row.addWidget(ed)
        if path=='cheats' and k in config.cheats.HOTKEYS:
            ed.setToolTip(self.T('In game · F6–F11 or Tab only'))

        def update():
            d[k] = get()
            if path=='ui' and k in ('accent','theme','density') and self.isVisible():
                from .widgets import Theme
                self.setStyleSheet(Theme(self.draft['ui']).css())
            heading.setText(
                name + ("   • " + self.T("Modified") if d[k] != default else "")
            )

        changed.connect(update)
        update()

        def browse():
            if k in ("library_paths", "prefix"):
                v = QFileDialog.getExistingDirectory(self)
                if v:
                    put(list(dict.fromkeys(get() + [v])) if k == "library_paths" else v)
            else:
                v = QFileDialog.getOpenFileName(self)[0]
                if v:
                    put(v)

        def find():
            result = provision.report(self.draft).get(k)
            if isinstance(result, (Path, str)):
                put(str(result))
            else:
                QMessageBox.information(self, name, str(result or self.T("No matches")))

        if k in ("library_paths", "prefix", "soundfont") or path == "runner_paths":
            row.addWidget(button("…", browse))
        if path == "runner_paths":
            row.addWidget(button(self.T("Detect"), find))
        reset = button("↺", lambda: put(copy.deepcopy(default)), "flat")
        reset.setToolTip(self.T("Reset"))
        row.addWidget(reset)
        self.layoutRows.addWidget(box)
        self.rows.append(
            (section, name + " " + path + " " + k + " " + detail, box, reset)
        )

    def navigate(self):
        self.search.clear()
        self.filter()

    def filter(self):
        query = self.search.text().strip().casefold()
        if hasattr(self, 'resetSection'):
            self.resetSection.setEnabled(not query and self.nav.currentRow() != len(GROUPS)-1)
        self.sectionTitle.setText(self.T('Search') if query else self.nav.currentItem().text())
        for group, text, box, _ in self.rows:
            box.setVisible(
                query in text.casefold()
                if query
                else group == list(GROUPS.values())[self.nav.currentRow()]
            )
        self.scroll.verticalScrollBar().setValue(0)

    def reset(self):
        for group, _, _, b in self.rows:
            if group == list(GROUPS.values())[self.nav.currentRow()] and b:
                b.click()

    def reset_all(self):
        if (
            QMessageBox.question(self, "RPGrimoire", self.T("Reset all") + "?")
            == QMessageBox.Yes
        ):
            self.draft = copy.deepcopy(config.DEFAULTS)
            self.populate()

    def tools(self):
        box = QWidget()
        v = QVBoxLayout(box)
        log = QPlainTextEdit()
        log.setReadOnly(True)
        log.setMinimumHeight(240)

        def doctor():
            p = subprocess.run(
                [sys.executable, "-m", "rpgrimoire", "doctor"],
                cwd=Path(__file__).resolve().parents[2],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=30,
            )
            log.setPlainText(p.stdout.decode(errors="replace"))

        def transfer(load):
            dialog = (
                QFileDialog.getOpenFileName if load else QFileDialog.getSaveFileName
            )
            path = dialog(
                self, "JSON", str(Path.home() / "rpgrimoire-export.json"), "JSON (*.json)"
            )[0]
            if not path:
                return
            if load:
                if (
                    QMessageBox.question(
                        self,
                        "JSON",
                        self.T(
                            "Trust this file? Paths, arguments and environment affect execution."
                        ),
                    )
                    != QMessageBox.Yes
                ):
                    return
                self.draft = config.validate(json.loads(Path(path).read_text(
                    encoding="utf-8-sig", errors="surrogateescape")))
                self.populate()
            else:
                if any(
                    Path(path).resolve().is_relative_to(Path(g.path).resolve())
                    for g in self.w.games
                ):
                    raise ValueError(path)
                config.atomic(Path(path), json.dumps(self.draft, indent=2).encode())

        def copylog():
            QApplication.clipboard().setText(
                config.LOG_FILE.read_text(encoding="utf-8", errors="replace")
            )

        for k, slot in [
            ("Doctor", doctor),
            ("Log", lambda: self.w.open(config.LOG_FILE)),
            ("Copy log", copylog),
            ("Open config", lambda: self.w.open(config.CONFIG_DIR)),
            ("Import", lambda: transfer(True)),
            ("Export", lambda: transfer(False)),
        ]:
            v.addWidget(button(self.T(k), slot))
        v.addWidget(log)
        self.layoutRows.addWidget(box)
        self.rows.append(
            ("tools", "doctor log config json import export diagnostics " + PT["Diagnostics"], box, None)
        )

    def save(self):
        try:
            save_settings(self.w, self.draft)
        except Conflict as exc:
            QMessageBox.warning(self, self.T("Conflict"), str(exc))
            return
        except ValueError as exc:
            QMessageBox.warning(self, self.T('Conflict'), friendly(self.T, exc))
            return
        except OSError as exc:
            QMessageBox.warning(self, "RPGrimoire", str(exc))
            return
        self.accept()

    def dirty(self):
        return dict(self.draft) != dict(self.w.cfg)


def diagnostics(w):
    dialog = Sheet(w, 'Cheat diagnostics', 720, 440)
    dialog.body.addWidget(label(w.T('Ins mode  /  Del focus  /  S step  /  D number  /  F search')))
    dialog.body.addWidget(label(w.T('Recent sessions (all games)'), 'hint'))
    view = QPlainTextEdit()
    view.setReadOnly(True)
    view.setPlainText(speed_events(w))
    dialog.body.addWidget(view)
    dialog.body.addWidget(button(w.T('Close'), dialog.accept))
    dialog.exec()


def speed_events(w):
    try:
        with config.LOG_FILE.open('rb') as source:
            source.seek(max(0, source.seek(0, 2) - 65536))
            lines = source.read().decode('utf8', 'replace').splitlines()
    except OSError:
        lines = []
    # The log carried over from before the rename uses the old tag.
    recent = [line for line in lines
              if '[rpgrimoire-speed]' in line or '[rpgl-speed]' in line][-40:]
    return '\n'.join(recent) or w.T('No recent speed events.')


class Properties(Guarded):
    def __init__(self, w, g):
        super().__init__(w, "Properties", 800, 560)
        self.w, self.g = w, g
        self.setWindowTitle(f"{w.T('Properties')} — {g.title}")
        self.body.addWidget(label(g.title + "   /   " + g.label, "hint"))
        outer = self.body
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        outer.addWidget(self.scroll)
        container = QWidget()
        self.body = QVBoxLayout(container)
        self.scroll.setWidget(container)
        self.profile = copy.deepcopy(w.cfg["profiles"].get(g.gid, {}))
        self.fields = []
        for k, default in [
            (
                "runner",
                (
                    g.runner_override or w.cfg["preferred"][g.engine]
                    if g.engine in detect.ALL_ENGINES
                    else ""
                ),
            ),
            ("encoding", w.cfg["easyrpg"]["encoding"]),
            ("soundfont", w.cfg["soundfont"]),
            ("fix_asset_names", w.cfg["easyrpg"]["fix_asset_names"]),
            ("args", ""),
            ("env", {}),
        ]:
            group = (
                self.profile.setdefault("easyrpg", {})
                if k in ("encoding", "fix_asset_names")
                else self.profile
            )
            value = group.get(k, default)
            if k == "env":
                value = json.dumps(value)
            ed, get, _, _ = edit(
                value, k, self.T, ["", *runners.RUNNER_LABEL] if k == "runner" else None
            )
            row = QHBoxLayout()
            self.body.addLayout(row)
            name = {"args": "Extra arguments", "env": "Environment"}.get(
                k, k.replace("_", " ").capitalize()
            )
            row.addWidget(label(self.T(name)), 1)
            active = QCheckBox(self.T("Override"))
            active.setChecked(k in group)
            row.addWidget(active)
            ed.setMinimumWidth(210)
            row.addWidget(ed)
            ed.setEnabled(active.isChecked())
            active.toggled.connect(ed.setEnabled)
            row.addWidget(
                label(
                    self.T("Inherited")
                    + ": "
                    + str(default if default != "" else "auto"),
                    "hint",
                )
            )
            self.fields.append((group, k, active, get))
        from ..profiles import selected
        runner = selected(w.cfg, g)
        capability = ('Unsupported runner' if runner == 'wine' else
                      'EasyRPG: F / G • F9 in TestPlay' if g.engine in detect.LCF_ENGINES else
                      'mkxp-z: toolbar, speed and RGSS menu' if g.engine in detect.RGSS_ENGINES else
                      'NW.js: toolbar, speed and menu • standard projects' if g.engine in detect.NWJS_ENGINES else
                      'Unsupported runner')
        self.body.addWidget(label('Cheats   /   ' + self.T(capability)))
        self.body.addWidget(label(self.T('Experimental. Back up your saves first.'), 'hint'))
        if runner != 'wine' and g.engine in detect.LCF_ENGINES:
            def guide():
                dlg = Sheet(w, 'EasyRPG controls', 500, 260)
                controls = QListWidget()
                controls.setStyleSheet('QListWidget{border:3px double #ced4df;background:#15192a;color:white;padding:6px} QListWidget::item:selected{background:#454e6e;color:white}')
                for line in ('F1 settings  /  F and G speed', 'TestPlay: F9 debug, Ctrl walk through.',
                             'Native controls depend on Player version.', 'Experimental. Back up your saves first.'):
                    controls.addItem(self.T(line))
                controls.setCurrentRow(0)
                dlg.body.addWidget(controls)
                dlg.body.addWidget(button(self.T('Close'), dlg.accept))
                dlg.exec()
            self.body.addWidget(button(self.T('EasyRPG controls'), guide))
        group = self.profile.setdefault('cheats', {})
        self.cheat_fields = []
        for k, default in w.cfg['cheats'].items():
            if k not in config.DEFAULTS['cheats']:
                continue
            if k not in ('enable_cheats', 'backup_saves') and (k == 'test_play') != (g.engine in detect.LCF_ENGINES):
                continue
            ed, get, _, _ = edit(group.get(k, default), k, self.T)
            row = QHBoxLayout()
            self.body.addLayout(row)
            row.addWidget(label(self.T(k.replace('_', ' ').capitalize())), 1)
            active = QCheckBox(self.T('Override'))
            active.setChecked(k in group)
            ed.setEnabled(active.isChecked())
            active.toggled.connect(ed.setEnabled)
            row.addWidget(active)
            ed.setMinimumWidth(210)
            row.addWidget(ed)
            self.cheat_fields.append((group, k, active, get))
        self.memo = QLineEdit(g.memo)
        self.memo.setPlaceholderText(self.T("Notes"))
        self.body.addWidget(self.memo)
        self.body = outer
        self.footer("Save", self.save)

    def save(self):
        for group, k, active, get in self.fields + self.cheat_fields:
            if active.isChecked():
                group[k] = json.loads(get()) if k == "env" else get()
            else:
                group.pop(k, None)
        try:
            save_profile(self.w, self.g, self.profile, self.memo.text())
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, self.T('Conflict'), friendly(self.T, exc))
            return
        self.accept()

    def dirty(self):
        if self.memo.text() != self.g.memo:
            return True
        stored = self.w.cfg["profiles"].get(self.g.gid, {})
        for group, k, active, get in self.fields + self.cheat_fields:
            saved = stored.get("easyrpg" if k in ("encoding", "fix_asset_names") else "cheats", {}) \
                if group is not self.profile else stored
            if active.isChecked() != (k in saved):
                return True
            if active.isChecked():
                value = json.loads(get()) if k == "env" else get()
                if value != saved[k]:
                    return True
        return False
