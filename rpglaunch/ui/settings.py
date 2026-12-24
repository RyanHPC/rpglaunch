"""Schema-driven settings with a private draft. No write until Save."""

import copy
import json
import subprocess
import sys
from pathlib import Path
from PySide6.QtCore import Qt, QRect, QSize
from PySide6.QtGui import QColor, QFontMetrics, QPen
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QBoxLayout,
    QStyle,
    QStyledItemDelegate,
    QScrollArea,
    QSizePolicy,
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
from .desk import Wrap
from .widgets import button, font
from .strings import HELP, PT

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


# Headings of the index of sections, keyed by the first storage group of each cluster.
CLUSTERS = {'ui': 'Album', 'cheats': 'In game', 'audio': 'Media',
            'preferred': 'Engines and runners', 'tools': 'Support'}


class Index(QStyledItemDelegate):
    """The numbered table of contents, with a heading above each cluster."""

    def __init__(self, dialog):
        super().__init__(dialog)
        self.dialog = dialog

    def heading(self, row):
        if self.dialog.stacked:
            return ''
        return CLUSTERS.get(list(GROUPS.values())[row], '')

    def sizeHint(self, option, index):
        if self.dialog.stacked:
            text = index.data()
            return QSize(QFontMetrics(font('text', 14, True)).horizontalAdvance(text) + 34, 34)
        return QSize(200, 56 if self.heading(index.row()) else 31)

    def paint(self, p, option, index):
        theme = self.dialog.paper
        row, r = index.row(), option.rect
        p.save()
        heading = self.heading(row)
        if heading:
            p.setFont(font('mono', 11, True))
            p.setPen(QColor(theme.alert))
            p.drawText(QRect(r.x() + 6, r.y() + 6, r.width() - 8, 18), Qt.AlignLeft | Qt.AlignBottom,
                       self.dialog.T(heading).upper())
            r = r.adjusted(0, 26, 0, 0)
        r = r.adjusted(1, 1, -3, -1)
        selected = option.state & QStyle.State_Selected
        if selected:
            p.fillRect(r, QColor(theme.accent))
        elif option.state & QStyle.State_MouseOver:
            p.fillRect(r, QColor(theme.tint))
        if selected and option.widget.hasFocus():
            p.setPen(QPen(QColor(theme.focus), 3))
            p.drawRect(r.adjusted(1, 1, -2, -2))
        p.setPen(QColor(theme.on if selected else theme.ink))
        x = r.x() + 8
        if not self.dialog.stacked:
            p.setFont(font('mono', 12, True))
            p.drawText(QRect(x, r.y(), 24, r.height()), Qt.AlignLeft | Qt.AlignVCenter, f'{row + 1:02d}')
            x += 26
        p.setFont(font('text', 14, True))
        p.drawText(QRect(x, r.y(), r.right() - x - 2, r.height()), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(index.data(), Qt.ElideRight, r.right() - x - 2))
        p.restore()


class Entry(QWidget):
    """One setting: the text beside its control, or above it when space is short."""

    def __init__(self):
        super().__init__()
        self.setObjectName('setting')
        self.setAttribute(Qt.WA_StyledBackground)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        self.row = QBoxLayout(QBoxLayout.LeftToRight, self)
        self.row.setContentsMargins(4, 10, 4, 12)
        self.row.setSpacing(10)
        self.info = QVBoxLayout()
        self.info.setSpacing(2)
        self.row.addLayout(self.info, 1)
        self.controls = QHBoxLayout()
        self.controls.setSpacing(8)
        self.row.addLayout(self.controls)

    def resizeEvent(self, event):
        narrow = event.size().width() < 520
        direction = QBoxLayout.TopToBottom if narrow else QBoxLayout.LeftToRight
        if self.row.direction() != direction:
            self.row.setDirection(direction)
        super().resizeEvent(event)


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


class Settings(Sheet):
    def __init__(self, w):
        super().__init__(w, "Settings", 1060, 760)
        self.w = w
        self.stacked = False
        self.draft = copy.deepcopy(w.cfg)
        self.editors = {}
        self.search = QLineEdit()
        self.search.setPlaceholderText(self.T("Search settings…"))
        self.search.setAccessibleName(self.T("Search settings…"))
        self.body.addWidget(self.search)
        self.split = QBoxLayout(QBoxLayout.LeftToRight)
        self.split.setSpacing(16)
        self.body.addLayout(self.split, 1)
        self.nav = QListWidget()
        self.nav.setObjectName('categories')
        self.nav.setAccessibleName(self.T('Settings sections'))
        self.nav.setMouseTracking(True)
        self.nav.setItemDelegate(Index(self))
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.nav.addItems([self.T(k) for k in GROUPS])
        self.split.addWidget(self.nav)
        content = QVBoxLayout()
        self.split.addLayout(content, 1)
        self.sectionTitle = label('', 'brand')
        content.addWidget(self.sectionTitle)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFocusPolicy(Qt.NoFocus)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content.addWidget(self.scroll, 1)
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
        self.arrange()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'nav'):
            self.arrange()

    def arrange(self):
        """Index beside the form on wide windows, as wrapped labels above it otherwise."""
        self.stacked = self.width() < 720
        nav = self.nav
        nav.setFlow(QListWidget.LeftToRight if self.stacked else QListWidget.TopToBottom)
        nav.setWrapping(self.stacked)
        nav.setResizeMode(QListWidget.Adjust)
        self.split.setDirection(QBoxLayout.TopToBottom if self.stacked else QBoxLayout.LeftToRight)
        if self.stacked:
            nav.setMinimumWidth(0)
            nav.setMaximumWidth(16777215)
            nav.doItemsLayout()
            bottom = max(nav.visualItemRect(nav.item(i)).bottom() for i in range(nav.count()))
            # On short windows the index scrolls so that the form keeps its room.
            nav.setFixedHeight(max(40, min(bottom + 8, self.height() // 4)))
        else:
            nav.setMinimumHeight(0)
            nav.setMaximumHeight(16777215)
            nav.setFixedWidth(230)
            nav.doItemsLayout()
        if nav.currentItem():
            nav.scrollToItem(nav.currentItem())

    def populate(self):
        widget = QWidget()
        self.layoutRows = QVBoxLayout(widget)
        self.layoutRows.setSpacing(0)
        self.layoutRows.setContentsMargins(0, 0, 8, 0)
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
        box = Entry()
        row, info = box.controls, box.info
        heading = label(name)
        heading.setWordWrap(True)
        heading.setFont(font('text', 15, True))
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
        ed.setMinimumWidth(60 if type(default) is bool else 150)
        ed.setMaximumWidth(260)
        ed.setAccessibleName(name)
        row.addWidget(ed)
        if path=='cheats' and k in config.cheats.HOTKEYS:
            ed.setToolTip(self.T('In game · F6–F11 or Tab only'))

        def update():
            d[k] = get()
            if path=='ui' and k in ('accent','theme','density') and self.isVisible():
                from .widgets import Theme
                self.paper = Theme(self.draft['ui'])
                self.setStyleSheet(self.paper.css())
                self.setPalette(self.paper.palette())
                self.update()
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
            more = button("…", browse)
            more.setToolTip(self.T('Browse…'))
            more.setAccessibleName(name + ' · ' + self.T('Browse…'))
            row.addWidget(more)
        if path == "runner_paths":
            row.addWidget(button(self.T("Detect"), find))
        reset = button("", lambda: put(copy.deepcopy(default)), "flat", "reset", self.paper.ink)
        reset.setToolTip(self.T("Reset"))
        reset.setAccessibleName(name + " · " + self.T("Reset"))
        row.addWidget(reset)
        row.addStretch()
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
        self.sectionTitle.setText(self.T('Search') if query else
                                  f'{self.nav.currentRow() + 1:02d}  ·  {self.nav.currentItem().text()}')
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
            QMessageBox.question(self, "RPGLaunch", self.T("Reset all") + "?")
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
                [sys.executable, "-m", "rpglaunch", "doctor"],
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
                self, "JSON", str(Path.home() / "rpgl-export.json"), "JSON (*.json)"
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

        holder = QWidget()
        commands = Wrap(holder)
        for k, slot in [
            ("Doctor", doctor),
            ("Log", lambda: self.w.open(config.LOG_FILE)),
            ("Copy log", copylog),
            ("Open config", lambda: self.w.open(config.CONFIG_DIR)),
            ("Import", lambda: transfer(True)),
            ("Export", lambda: transfer(False)),
        ]:
            commands.add(button(self.T(k), slot))
        v.addWidget(holder)
        v.addWidget(log)
        self.layoutRows.addWidget(box)
        self.rows.append(
            ("tools", "doctor log config json import export diagnostics " + PT["Diagnostics"], box, None)
        )

    def save(self):
        from ..shortcuts import conflicts

        pair = conflicts(self.draft["ui"]["shortcuts"])
        if pair:
            QMessageBox.warning(self, self.T("Conflict"), " / ".join(map(self.T, pair)))
            return
        try:
            cfg = config.validate(self.draft)
        except ValueError as exc:
            QMessageBox.warning(self, self.T('Conflict'), str(exc))
            return
        try:
            config.save(cfg)
        except OSError as exc:
            QMessageBox.warning(self, "RPGLaunch", str(exc))
            return
        # "Reset all" and "Import" replace the file; keep merging afterwards.
        self.w.cfg = cfg if isinstance(cfg, config.Settings) else config.tracked(cfg)
        self.accept()


def diagnostics(w):
    dialog = Sheet(w, 'Cheat diagnostics', 720, 440)
    for text, style in (('Ins mode  /  Del focus  /  S step  /  D number  /  F search', ''),
                        ('Recent sessions (all games)', 'hint')):
        line = label(w.T(text), style)
        line.setWordWrap(True)
        dialog.body.addWidget(line)
    view = QPlainTextEdit()
    view.setReadOnly(True)
    try:
        with config.LOG_FILE.open('rb') as source:
            source.seek(max(0, source.seek(0, 2) - 65536))
            lines = source.read().decode('utf8', 'replace').splitlines()
    except OSError:
        lines = []
    recent = [line for line in lines if '[rpgl-speed]' in line][-40:]
    view.setPlainText('\n'.join(recent) or w.T('No recent speed events.'))
    dialog.body.addWidget(view)
    dialog.body.addWidget(button(w.T('Close'), dialog.accept))
    dialog.exec()


class Properties(Sheet):
    def __init__(self, w, g):
        super().__init__(w, "Properties", 760, 640)
        self.w, self.g = w, g
        which = label(g.title + "   ·   " + g.label, "hint")
        which.setWordWrap(True)
        which.setTextFormat(Qt.PlainText)
        self.body.addWidget(which)
        outer = self.body
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFocusPolicy(Qt.NoFocus)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer.addWidget(self.scroll, 1)
        container = QWidget()
        self.body = QVBoxLayout(container)
        self.body.setSpacing(0)
        self.body.setContentsMargins(0, 0, 8, 0)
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
            name = {"args": "Extra arguments", "env": "Environment"}.get(
                k, k.replace("_", " ").capitalize()
            )
            inherited = self.T("Inherited") + ": " + str(default if default != "" else "auto")
            active = self.override(self.T(name), ed, k in group, inherited)
            self.fields.append((group, k, active, get))
        from ..profiles import selected
        runner = selected(w.cfg, g)
        capability = ('Unsupported runner' if runner == 'wine' else
                      'EasyRPG: F / G • F9 in TestPlay' if g.engine in detect.LCF_ENGINES else
                      'mkxp-z: toolbar, speed and RGSS menu' if g.engine in detect.RGSS_ENGINES else
                      'NW.js: toolbar, speed and menu • standard projects' if g.engine in detect.NWJS_ENGINES else
                      'Unsupported runner')
        for text, style in (('Cheats   ·   ' + self.T(capability), 'brand'),
                            (self.T('Experimental. Back up your saves first.'), 'hint')):
            line = label(text, style)
            line.setWordWrap(True)
            line.setContentsMargins(4, 8, 4, 0)
            self.body.addWidget(line)
        if runner != 'wine' and g.engine in detect.LCF_ENGINES:
            def guide():
                dlg = Sheet(w, 'EasyRPG controls', 500, 260)
                controls = QListWidget()
                controls.setWordWrap(True)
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
            active = self.override(self.T(k.replace('_', ' ').capitalize()), ed, k in group)
            self.cheat_fields.append((group, k, active, get))
        self.memo = QLineEdit(g.memo)
        self.memo.setPlaceholderText(self.T("Notes"))
        self.memo.setAccessibleName(self.T("Notes"))
        heading = label(self.T("Notes"), "brand")
        heading.setContentsMargins(4, 12, 4, 4)
        self.body.addWidget(heading)
        self.body.addWidget(self.memo)
        self.body.addStretch()
        self.body = outer
        self.footer("Save", self.save)

    def override(self, name, editor, active, note=''):
        """A field that inherits the global value until "Override" is ticked."""
        box = Entry()
        heading = label(name)
        heading.setFont(font('text', 15, True))
        box.info.addWidget(heading)
        if note:
            hint = label(note, 'hint')
            hint.setWordWrap(True)
            hint.setTextFormat(Qt.PlainText)
            box.info.addWidget(hint)
        check = QCheckBox(self.T("Override"))
        check.setChecked(active)
        check.setAccessibleName(name + ' · ' + self.T("Override"))
        editor.setAccessibleName(name)
        editor.setMinimumWidth(150)
        editor.setMaximumWidth(260)
        editor.setEnabled(active)
        check.toggled.connect(editor.setEnabled)
        box.controls.addWidget(check)
        box.controls.addWidget(editor, 1)
        self.body.addWidget(box)
        return check

    def save(self):
        for group, k, active, get in self.fields + self.cheat_fields:
            if active.isChecked():
                group[k] = json.loads(get()) if k == "env" else get()
            else:
                group.pop(k, None)
        cfg = copy.deepcopy(self.w.cfg)
        cfg["profiles"][self.g.gid] = self.profile
        try:
            cfg = config.validate(cfg)
            config.save(cfg)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, self.T('Conflict'), str(exc))
            return
        self.w.cfg = cfg
        self.g.memo = self.memo.text()
        self.w.persist()
        self.accept()
