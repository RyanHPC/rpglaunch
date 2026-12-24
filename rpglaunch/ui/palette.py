from PySide6.QtWidgets import QLineEdit, QListWidget, QListWidgetItem
from PySide6.QtCore import Qt
from .dialogs import Sheet
from .widgets import ROLE, icon, button, font
from PySide6.QtWidgets import QButtonGroup
from .dialogs import label
from PySide6.QtWidgets import QStyledItemDelegate, QStyle
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QPen
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QWidget
from .desk import Wrap


class CommandRow(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return QSize(120, 42)

    def paint(self, p, opt, index):
        palette = self.parent()
        theme = palette.paper
        key = index.data(ROLE)
        seq = palette.keys.get(key, '')
        p.save()
        selected = opt.state & QStyle.State_Selected
        r = opt.rect.adjusted(2, 1, -2, -1)
        if selected:
            p.fillRect(r, QColor(theme.accent))
        elif opt.state & QStyle.State_MouseOver:
            p.fillRect(r, QColor(theme.tint))
        p.setPen(QPen(QColor(theme.line), 1, Qt.DotLine))
        p.drawLine(r.bottomLeft(), r.bottomRight())
        cap = 0
        if seq:
            p.setFont(font('mono', 12, True))
            cap = p.fontMetrics().horizontalAdvance(seq) + 16
            box = QRect(r.right() - cap - 8, r.center().y() - 11, cap, 23)
            p.fillRect(box, QColor(theme.paper))
            p.setPen(QColor(theme.paper_ink))
            p.drawRect(box)
            p.drawText(box, Qt.AlignCenter, seq)
        p.setPen(QColor(theme.on if selected else theme.ink))
        p.setFont(font('text', 14, True))
        space = r.width() - cap - 30
        p.drawText(QRect(r.x() + 12, r.y(), space, r.height()), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(palette.T(key), Qt.ElideRight, space))
        p.restore()


class Palette(Sheet):
    def __init__(self, w, help_only=False):
        super().__init__(w, "Help" if help_only else "Commands", 620, 640)
        self.w = w
        self.actions = w.actions()
        self.keys = w.cfg["ui"]["shortcuts"]
        self.help_only = help_only
        self.search = QLineEdit()
        self.search.setPlaceholderText(w.T("Search") + "…")
        self.search.addAction(icon('search',w.theme.dim),QLineEdit.LeadingPosition)
        self.body.addWidget(self.search)
        holder = QWidget()
        filters = Wrap(holder, gap=6)
        self.body.addWidget(holder)
        self.groups = QButtonGroup(self)
        for i, name in enumerate(('All', 'Game', 'Library', 'System')):
            b = button(self.T(name), self.refresh, 'flat')
            self.groups.addButton(b, i)
            b.setCheckable(True)
            b.setChecked(i == 0)
            filters.add(b)
        self.items = QListWidget()
        self.items.setItemDelegate(CommandRow(self))
        self.items.setMouseTracking(True)
        self.body.addWidget(self.items, 1)
        self.items.setAccessibleName(w.T('Commands'))
        self.items.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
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
            group = (1 if key in ('Play', 'Favorite', 'Properties', 'Rename', 'Open folder',
                                  'Change cover', 'Clear cover', 'Regenerate cover', 'Remove') else
                     2 if key in ('Search', 'Scan', 'Add folder', 'Ignored games', 'Clean missing entries',
                                  'Grid', 'List', 'Details', 'All games', 'Favorites', 'Recently played',
                                  'Next game', 'Previous game') else 3)
            if self.groups.checkedId() not in (0, group):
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
