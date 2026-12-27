from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QListWidget
from .widgets import button


def label(text, style=""):
    w = QLabel(text)
    w.setObjectName(style)
    return w


class Sheet(QDialog):
    def __init__(self, w, title, width=580, height=400):
        super().__init__(w)
        self.T = w.T
        self.setWindowTitle(w.T(title))
        self.resize(width, height)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(24, 24, 24, 24)
        self.body.setSpacing(18)
        heading = QHBoxLayout()
        heading.addWidget(label('◆', 'brand'))
        heading.addWidget(label(w.T(title), 'title'), 1)
        close = button('×', lambda: self.request_close(), 'flat')
        close.setAccessibleName(self.T('Close'))
        close.setAutoDefault(False)
        heading.addWidget(close)
        self.body.addLayout(heading)

    def request_close(self):
        """Cancel and ×. Forms override it to protect unsaved edits."""
        self.reject()

    def footer(self, action, slot):
        row = QHBoxLayout()
        self.body.addLayout(row)
        row.setSpacing(10)
        row.addStretch()
        row.addWidget(button(self.T("Cancel"), lambda: self.request_close()))
        row.addWidget(button(self.T(action), slot, "primary"))
        return row


class Entries(Sheet):
    def __init__(self, w, games, restore=False):
        super().__init__(w, "Ignored games" if restore else "Confirm removal", 680)
        if not restore:
            self.body.addWidget(
                label(
                    w.T("Only the index changes. Game files and saves stay in place."),
                    "hint",
                )
            )
        self.body.addWidget(label(f"{len(games)}   /   {self.T('games')}", 'cap'))
        self.items = QListWidget()
        self.items.setSelectionMode(
            QListWidget.SelectionMode.ExtendedSelection
            if restore
            else QListWidget.SelectionMode.NoSelection
        )
        self.body.addWidget(self.items)
        for g in games:
            self.items.addItem(g.title + "\n" + g.path)
        if not games:
            self.body.addWidget(label(w.T("No ignored games")))
        self.footer("Restore" if restore else "Remove from library", self.accept)
