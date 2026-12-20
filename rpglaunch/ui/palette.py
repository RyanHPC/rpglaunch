from PySide6.QtWidgets import QLineEdit, QListWidget, QListWidgetItem
from PySide6.QtCore import Qt
from .dialogs import Sheet
from .atlas import ROLE, icon
from .dialogs import label
from PySide6.QtWidgets import QStyledItemDelegate, QStyle
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor


class CommandRow(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return QSize(330,44)

    def paint(self,p,opt,index):
        palette = self.parent()
        theme = palette.w.theme
        key = index.data(ROLE)
        seq = palette.keys.get(key,'')
        p.save()
        selected = opt.state & (QStyle.State_Selected | QStyle.State_MouseOver)
        r = opt.rect.adjusted(1,2,-1,-2)
        p.setPen(Qt.NoPen)
        if selected:
            p.setBrush(QColor(theme.tint))
            p.drawRoundedRect(r,8,8)
        p.setPen(QColor(theme.accent if selected else theme.ink))
        p.drawText(r.adjusted(14,0,-14,0),Qt.AlignLeft|Qt.AlignVCenter,palette.T(key))
        p.setPen(QColor(theme.dim))
        p.drawText(r.adjusted(14,0,-14,0),Qt.AlignRight|Qt.AlignVCenter,seq)
        p.restore()


class Palette(Sheet):
    def __init__(self, w, help_only=False):
        super().__init__(w, "Help" if help_only else "Commands", 620, 570)
        self.w = w
        self.actions = w.actions()
        self.keys = w.cfg["ui"]["shortcuts"]
        self.help_only = help_only
        self.search = QLineEdit()
        self.search.setPlaceholderText(w.T("Search") + "…")
        self.search.addAction(icon('search',w.theme.dim),QLineEdit.LeadingPosition)
        self.body.addWidget(self.search)
        self.items = QListWidget()
        self.items.setItemDelegate(CommandRow(self))
        self.items.setMouseTracking(True)
        self.body.addWidget(self.items)
        self.empty=label(w.T('No matches'),'hint')
        self.empty.setAlignment(Qt.AlignCenter)
        self.body.addWidget(self.empty,1)
        self.body.addWidget(label('↑ ↓     ·     Enter     ·     Esc','hint'))
        self.search.textChanged.connect(self.refresh)
        self.search.installEventFilter(self)
        self.search.returnPressed.connect(self.run)
        self.items.itemActivated.connect(self.run)
        self.items.itemClicked.connect(self.run)
        self.refresh()
        self.search.setFocus()

    def refresh(self):
        self.items.clear()
        for key in self.keys if self.help_only else self.actions:
            if key not in self.actions:
                continue
            text = self.T(key) + "     " + self.keys.get(key, "")
            if self.search.text().casefold() in text.casefold():
                item = QListWidgetItem(text)
                item.setData(ROLE, key)
                self.items.addItem(item)
        self.items.setCurrentRow(0)
        self.empty.setVisible(not self.items.count())
        self.items.setVisible(bool(self.items.count()))

    def eventFilter(self, obj, event):
        if event.type() == event.Type.KeyPress and event.key() in (
            Qt.Key_Up,
            Qt.Key_Down,
        ):
            self.items.setCurrentRow(
                (self.items.currentRow() + (1 if event.key() == Qt.Key_Down else -1))
                % max(1, self.items.count())
            )
            return True
        return super().eventFilter(obj, event)

    def run(self):
        item = self.items.currentItem()
        if item and not self.help_only and self.isVisible():
            self.accept()
            self.actions[item.data(ROLE)]()
