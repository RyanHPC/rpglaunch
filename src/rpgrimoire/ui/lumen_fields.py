"""Quick forms backed by the same draft, validation and save handlers as Qt."""
from pathlib import Path
from PySide6.QtCore import Qt, QUrl, QEvent
from PySide6.QtGui import QKeyEvent
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QKeySequenceEdit,
    QLabel, QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout)
from .settings import Settings, Properties, GROUPS


class Fields(QDialog):
    def __init__(self, window, game=None, section=None):
        super().__init__(window)
        self.T = window.T
        self.global_options = game is None
        self.form = Settings(window) if game is None else Properties(window, game)
        self.setWindowTitle(self.form.windowTitle())
        self.resize(1050, 730)
        self.setMinimumSize(680, 440)
        view = QQuickWidget(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.addWidget(view)
        view.setResizeMode(QQuickWidget.SizeRootObjectToView)
        view.setSource(QUrl.fromLocalFile(str(Path(__file__).with_name('lumen')/'Fields.qml')))
        if view.status() != QQuickWidget.Ready:
            raise RuntimeError(str(view.errors()))
        view.setFocus()
        self.pane = view.rootObject()
        self.pane.edit.connect(self.update_value)
        self.form.accepted.connect(self.accept)
        self.finished.connect(lambda _: self.form.deleteLater())
        commands = ['Save','Cancel']
        if self.global_options:
            commands += ['Reset section','Reset all']
            self.pane.setProperty('headings', [self.T(k) for k in GROUPS])
            if section in GROUPS.values():
                self.pane.setProperty('current', list(GROUPS.values()).index(section))
        self.pane.setProperty('words',dict(title=self.windowTitle(),search=self.T('Search'),
            commands=[self.T(c) for c in commands]))
        self.populate()

    def populate(self):
        data = []
        self.controls = []
        def add(group, name, note, editor, buttons=(), override=None, terms=''):
            kind = 'input'
            if isinstance(editor,QComboBox):
                kind, value = 'choice', editor.currentText()+'  ›'
                if editor.currentData() == 'amber':
                    value = ('Íris' if self.parent().cfg['ui']['language'] == 'pt-BR' else 'Iris') + '  ›'
            elif isinstance(editor,QCheckBox):
                kind, value = 'check', '✓' if editor.isChecked() else '○'
            elif isinstance(editor,QKeySequenceEdit):
                kind, value = 'shortcut', editor.keySequence().toString()
            elif isinstance(editor,QPushButton):
                kind, value = 'tool', '→'
            else:
                value = editor.text()
            self.controls.append((editor,buttons,override))
            data.append(dict(group=group,name=name,note=note,terms=terms+' '+name+' '+note,
                enabled=editor.isEnabled(),override=override is not None,kind=kind,value=value,
                buttons=[b.text() for b in buttons]))
        form = self.form
        if self.global_options:
            for category, terms, box, reset in form.rows:
                group = list(GROUPS.values()).index(category)
                buttons = box.findChildren(QPushButton)
                if not reset:
                    for b in buttons:
                        add(group,b.text(),'',b)
                    continue
                heading, hint = box.findChildren(QLabel)[:2]
                add(group, heading.text(), hint.text(), box.layout().itemAt(1).widget(), buttons, terms=terms)
        else:
            fields = form.scroll.widget().layout()
            for i in range(fields.count()):
                item = fields.itemAt(i)
                row = item.layout()
                if row:
                    override = row.itemAt(1).widget()
                    note = row.itemAt(3).widget().text() if row.count()>3 else self.T('Override')
                    add(0,row.itemAt(0).widget().text(),note,row.itemAt(2).widget(),override=override)
                elif isinstance(item.widget(),QPushButton):
                    add(0,item.widget().text(),'',item.widget())
            add(0,self.T('Notes'),form.g.title,form.memo)
        self.pane.setProperty('rows',data)

    def update_value(self, row, command, value):
        form = self.form
        self.pane.setProperty('recording',-1)
        if command == 'command':
            if value=='0':
                try:
                    form.save()
                except (ValueError, OSError) as error:
                    self.parent().error(error)
                return
            if value=='1':
                self.reject()
                return
            form.nav.setCurrentRow(self.pane.property('current'))
            form.reset() if value=='2' else form.reset_all()
        else:
            editor,buttons,override = self.controls[row]
            if command=='write':
                if isinstance(editor,QSpinBox):
                    if value.lstrip('-').isdigit():
                        editor.setValue(max(editor.minimum(),min(editor.maximum(),int(value))))
                else:
                    editor.setText(value)
                return
            if command=='button':
                buttons[int(value)].click()
            elif command=='override':
                override.toggle()
            elif command=='key':
                key, mods = map(int,value.split(':'))
                editor.keyPressEvent(QKeyEvent(QEvent.KeyPress,key,Qt.KeyboardModifiers(mods)))
            elif isinstance(editor,QComboBox):
                editor.setCurrentIndex((editor.currentIndex()+1)%editor.count())
            else:
                editor.click()
                if self.global_options:
                    report = form.findChild(QPlainTextEdit)
                    if report and report.toPlainText():
                        self.pane.setProperty('output',report.toPlainText())
        self.populate()


class QuickEntries(QDialog):
    """Same selectedIndexes contract as Entries, without changing removal policy."""
    def __init__(self, window, games, restore=False):
        super().__init__(window)
        from PySide6.QtWidgets import QListWidget
        self.items = QListWidget()
        self.items.setSelectionMode(QListWidget.MultiSelection)
        self.items.addItems([g.title for g in games])
        T = window.T
        self.setWindowTitle(T('Ignored games' if restore else 'Confirm removal'))
        self.resize(800,510)
        view = QQuickWidget(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.addWidget(view)
        view.setResizeMode(QQuickWidget.SizeRootObjectToView)
        view.setSource(QUrl.fromLocalFile(str(Path(__file__).with_name('lumen')/'Entries.qml')))
        if view.status() != QQuickWidget.Ready:
            raise RuntimeError(str(view.errors()))
        view.setFocus()
        pane = view.rootObject()
        pane.setProperty('info',dict(title=self.windowTitle(),restore=restore,
            hint=(str(len(games))+'   /   '+T('games') if games else T('No ignored games')) if restore else
                 T('Only the index changes. Game files and saves stay in place.'),
            cancel=T('Cancel'),ok=T('Restore' if restore else 'Remove from library')))
        pane.setProperty('entries',[dict(title=g.title,path=g.path,checked=False) for g in games])
        pane.answer.connect(lambda ok: self.accept() if ok else self.reject())
        pane.choose.connect(lambda i,on:self.items.item(i).setSelected(on))
        self.finished.connect(self.deleteLater)
