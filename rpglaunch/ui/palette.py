from PySide6.QtWidgets import QLineEdit, QListWidget, QListWidgetItem
from PySide6.QtCore import Qt
from .dialogs import Sheet
from .atlas import ROLE


class Palette(Sheet):
    def __init__(self, w, help_only=False):
        super().__init__(w, "Help" if help_only else "Commands", 560, 540)
        self.w = w
        self.actions = w.actions()
        self.keys = w.cfg["ui"]["shortcuts"]
        self.help_only = help_only
        self.search = QLineEdit()
        self.search.setPlaceholderText(w.T("Search") + "…")
        self.body.addWidget(self.search)
        self.items = QListWidget()
        self.body.addWidget(self.items)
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
