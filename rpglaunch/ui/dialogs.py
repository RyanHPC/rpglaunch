from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QWidget

from .desk import Headline, Wrap
from .paint import airmail
from .widgets import button, Theme


def label(text, style=""):
    w = QLabel(text)
    w.setObjectName(style)
    return w


class Sheet(QDialog):
    """Every dialog is a postal form: an airmail edge on top, then the title."""

    def __init__(self, w, title, width=580, height=400):
        super().__init__(w)
        self.T = w.T
        self.paper = getattr(w, 'theme', None) or Theme(w.cfg['ui'])
        self.setWindowTitle(w.T(title))
        self.setMinimumSize(340, 280)
        screen = self.screen().availableGeometry() if self.screen() else None
        if screen:
            width, height = min(width, screen.width()), min(height, screen.height())
        self.resize(width, height)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(20, 22, 20, 18)
        self.body.setSpacing(12)
        heading = QHBoxLayout()
        self.heading = Headline(28, 20, 2)
        self.heading.setText(w.T(title))
        heading.addWidget(self.heading, 1)
        close = button('', self.reject, 'flat', 'close', self.paper.ink)
        close.setAccessibleName(self.T('Close'))
        close.setToolTip(self.T('Close'))
        close.setAutoDefault(False)
        heading.addWidget(close, 0, Qt.AlignTop)
        self.body.addLayout(heading)
        self.closer = close

    def showEvent(self, event):
        super().showEvent(event)
        # Start on the first field or action, not on the close button.
        if self.focusWidget() not in (self.closer, None):
            return
        widget = self.closer.nextInFocusChain()
        while widget is not self.closer:
            if (widget.focusPolicy() & Qt.TabFocus and widget.isEnabled()
                    and widget.isVisibleTo(self) and self.isAncestorOf(widget)):
                widget.setFocus(Qt.TabFocusReason)
                return
            widget = widget.nextInFocusChain()

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        band = self.rect()
        band.setHeight(8)
        p.fillRect(band, QColor(self.paper.paper))
        airmail(p, band.adjusted(0, 0, 0, 8), self.paper, 8)

    def footer(self, action, slot):
        holder = QWidget()
        row = Wrap(holder, gap=10)
        self.body.addWidget(holder)
        pair = QWidget()
        answers = QHBoxLayout(pair)
        answers.setContentsMargins(0, 0, 0, 0)
        answers.setSpacing(10)
        answers.addWidget(button(self.T("Cancel"), self.reject))
        answers.addWidget(button(self.T(action), slot, "primary"))
        row.add(pair, end=True)
        return row


class Entries(Sheet):
    def __init__(self, w, games, restore=False):
        super().__init__(w, "Ignored games" if restore else "Confirm removal", 680)
        if not restore:
            note = label(w.T("Only the index changes. Game files and saves stay in place."), "hint")
            note.setWordWrap(True)
            self.body.addWidget(note)
        self.body.addWidget(label(f"{len(games)} {self.T('games')}", 'cap'))
        self.items = QListWidget()
        self.items.setSelectionMode(
            QListWidget.SelectionMode.ExtendedSelection
            if restore
            else QListWidget.SelectionMode.NoSelection
        )
        self.body.addWidget(self.items, 1)
        self.items.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.items.setAccessibleName(self.windowTitle())
        for g in games:
            self.items.addItem(g.title + "\n" + g.path)
            # Room for two lines of the taller Japanese fallback fonts.
            row = self.items.item(self.items.count() - 1)
            row.setSizeHint(QSize(10, 64))
            row.setToolTip(row.text())
        if not games:
            self.body.addWidget(label(w.T("No ignored games")))
        self.footer("Restore" if restore else "Remove from library", self.accept)
