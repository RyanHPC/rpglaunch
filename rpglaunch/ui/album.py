"""The stockbook page: stamps in glassine pockets, or a printed catalogue (list view)."""

from collections import OrderedDict
import time

from PySide6.QtCore import Qt, QSize, QRect, QRectF, QPointF, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QTextLayout, QTextOption
from PySide6.QtWidgets import QListWidget, QStyle, QStyledItemDelegate, QStyleOptionViewItem

from . import paint
from .widgets import ROLE, font


def wrapped(p, rect, text, lines=2, align=Qt.AlignHCenter):
    """Draw `text` on up to `lines` lines, eliding the last one. CJK wraps anywhere."""
    layout = QTextLayout(text.replace('\n', ' '), p.font())
    option = QTextOption()
    option.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
    layout.setTextOption(option)
    layout.beginLayout()
    spans = []
    while True:
        line = layout.createLine()
        if not line.isValid():
            break
        line.setLineWidth(rect.width())
        spans.append((line.textStart(), line.textLength()))
        if len(spans) > lines:
            break
    layout.endLayout()
    metrics = p.fontMetrics()
    step = metrics.lineSpacing()
    source = layout.text()
    for i, (start, length) in enumerate(spans[:lines]):
        part = source[start:start + length].strip()
        if i == lines - 1 and len(spans) > lines:
            part = metrics.elidedText(source[start:], Qt.ElideRight, int(rect.width()))
        p.drawText(QRectF(rect.x(), rect.y() + i * step, rect.width(), step),
                   align | Qt.AlignVCenter, part)


class Album(QListWidget):
    def __init__(self):
        super().__init__()
        self.strip = 56
        self.theme = None
        self.tiles = True
        self.setObjectName('shelf')
        self.setMouseTracking(True)
        self.setUniformItemSizes(True)
        self.setResizeMode(self.ResizeMode.Adjust)
        self.setSelectionMode(self.SelectionMode.ExtendedSelection)
        self.setVerticalScrollMode(self.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setTabKeyNavigation(False)
        self.setMinimumSize(60, 40)
        # Pointing at a game selects it once the pointer rests there, so crossing
        # other stamps on the way to the letter does not change the selection.
        self.pointer = None
        self.rest = QTimer(self)
        self.rest.setSingleShot(True)
        self.rest.setInterval(160)
        self.rest.timeout.connect(self.select_pointed)

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        if event.buttons() == Qt.NoButton and event.modifiers() == Qt.NoModifier:
            self.pointer = event.position().toPoint()
            self.rest.start()
        else:
            self.rest.stop()

    def leaveEvent(self, event):
        self.rest.stop()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        self.rest.stop()
        super().mousePressEvent(event)

    def select_pointed(self):
        item = self.itemAt(self.pointer)
        # A multiple selection was made on purpose: hovering must not undo it.
        if item and item is not self.currentItem() and len(self.selectedItems()) <= 1:
            scroll = self.verticalScrollBar().value()
            self.setCurrentItem(item)
            self.verticalScrollBar().setValue(scroll)

    def sizeHint(self):
        return QSize(400, 300)

    def paintEvent(self, event):
        # The card strips of the stockbook run across the whole page, under the stamps.
        if self.tiles and self.theme and self.count():
            t = self.theme
            cell = self.gridSize()
            if cell.height() > 0:
                p = QPainter(self.viewport())
                y = -self.verticalOffset() + cell.height() - self.strip
                while y < self.viewport().height():
                    if y + self.strip > 0:
                        p.fillRect(0, y, self.viewport().width(), self.strip, QColor(t.panel))
                        p.fillRect(0, y, self.viewport().width(), 1, QColor(t.line))
                    y += cell.height()
                p.end()
        super().paintEvent(event)


class Stamps(QStyledItemDelegate):
    def __init__(self, window):
        super().__init__(window.grid)
        self.w = window
        # Finished cells, so that scrolling only copies pixels.
        self.cells = OrderedDict()

    def sizeHint(self, option, index):
        if self.w.tiles:
            return self.w.cell
        return QSize(max(60, self.w.grid.viewport().width()), 60 if self.w.theme.compact else 80)

    def pixmap(self, game, box_w, box_h):
        scale = self.w.grid.devicePixelRatioF()
        pix = self.w.thumbs.get(game.cover, round(box_w * scale), round(box_h * scale))
        if pix is not None and not pix.isNull():
            pix.setDevicePixelRatio(scale)
        return pix

    def paint(self, p, opt, index):
        g = self.w.lookup[index.data(ROLE)]
        p.save()
        try:
            if self.w.tiles:
                p.drawPixmap(opt.rect.topLeft(), self.cached(opt, g))
            else:
                p.setRenderHint(QPainter.Antialiasing)
                self.row(p, opt, g, index.row() + 1)
        finally:
            p.restore()

    def cached(self, opt, g):
        pix = self.pixmap(g, *self.w.art)
        ratio = self.w.grid.devicePixelRatioF()
        state = opt.state & (QStyle.State_Selected | QStyle.State_HasFocus | QStyle.State_MouseOver)
        key = (g.gid, g.title, g.engine, g.favorite, g.play_count, g.last_played, self.w.art,
               opt.rect.width(), opt.rect.height(), self.w.grid.strip, ratio, state.value,
               self.w.grid.hasFocus(), None if pix is None else pix.cacheKey())
        cell = self.cells.get(key)
        if cell is None:
            cell = QPixmap(round(opt.rect.width() * ratio), round(opt.rect.height() * ratio))
            cell.setDevicePixelRatio(ratio)
            cell.fill(Qt.transparent)
            option = QStyleOptionViewItem(opt)
            option.rect = QRect(0, 0, opt.rect.width(), opt.rect.height())
            painter = QPainter(cell)
            painter.setRenderHint(QPainter.Antialiasing)
            self.tile(painter, option, g, pix)
            painter.end()
            self.cells[key] = cell
            while len(self.cells) > 96:
                self.cells.popitem(last=False)
        else:
            self.cells.move_to_end(key)
        return cell

    def ring(self, opt):
        """Selection outline: solid focus colour with keyboard focus, dashed without."""
        t = self.w.theme
        if opt.state & QStyle.State_Selected:
            if opt.state & QStyle.State_HasFocus or self.w.grid.hasFocus():
                return QPen(QColor(t.focus), 4)
            return QPen(QColor(t.accent), 2, Qt.DashLine)
        if opt.state & QStyle.State_MouseOver:
            return QPen(QColor(t.dim), 2)
        return None

    def tile(self, p, opt, g, pix):
        w, t = self.w, self.w.theme
        cell = opt.rect
        strip = w.grid.strip
        box_w, box_h = w.art
        size = paint.stamp_size(pix, box_w, box_h)
        x = cell.x() + (cell.width() - size[0]) // 2
        base = cell.bottom() - strip + 9
        lift = 4 if opt.state & (QStyle.State_MouseOver | QStyle.State_Selected) else 0
        y = base - size[1] - lift
        pen = self.ring(opt)
        if pen:
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(x - 8, y - 8, size[0] + 16, size[1] + 16), 4, 4)
        paint.stamp(p, x, y, size, pix, g, t)
        # The glassine film holds the lower edge of the stamp.
        film = QColor(t.paper if t.name != 'contrast' else '#000000')
        film.setAlpha(38)
        p.fillRect(QRect(cell.x() + 4, base - 7, cell.width() - 8, 8), film)
        selected = opt.state & QStyle.State_Selected
        area = QRect(cell.x() + 6, cell.bottom() - strip + 8, cell.width() - 12, strip - 9)
        if selected:
            p.fillRect(area.adjusted(0, -2, 0, -1), QColor(t.accent))
        p.setPen(QColor(t.on if selected else t.ink))
        p.setFont(font('text', 13 if t.compact else 14, True))
        lines = max(1, min(2, (area.height() - 2) // p.fontMetrics().lineSpacing()))
        top = area.y() + (area.height() - lines * p.fontMetrics().lineSpacing()) // 2 - 1
        wrapped(p, QRectF(area.x() + 3, top, area.width() - 6, area.height()), g.title, lines)

    def row(self, p, opt, g, number):
        w, t = self.w, self.w.theme
        r = opt.rect.adjusted(4, 2, -6, -2)
        selected = opt.state & QStyle.State_Selected
        p.fillRect(r, QColor(t.tint if selected else t.panel))
        if selected:
            p.fillRect(QRect(r.x(), r.y(), 7, r.height()), QColor(t.accent))
        pen = self.ring(opt)
        if pen:
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRect(r.adjusted(1, 1, -2, -2))
        width = r.width()
        x = r.x() + 14
        if width > 700:
            p.setPen(QColor(t.dim))
            p.setFont(font('mono', 13, True))
            p.drawText(QRect(x, r.y(), 46, r.height()), Qt.AlignLeft | Qt.AlignVCenter,
                       f'№{number:03d}')
            x += 52
        box_h = r.height() - 8
        box_w = round(box_h * 1.25)
        if width > 360:
            pix = self.pixmap(g, box_w, box_h)
            art = QRect(x, r.y() + 4, box_w, box_h)
            p.fillRect(art, QColor(t.paper))
            inner = art.adjusted(3, 3, -3, -3)
            if pix is None:
                p.fillRect(inner, QColor('#d8cdb2'))
            elif pix.isNull():
                paint.engraving(p, QRectF(inner), g, t)
            else:
                size = pix.deviceIndependentSize()
                k = min(inner.width() / size.width(), inner.height() / size.height())
                target = QRectF(0, 0, size.width() * k, size.height() * k)
                target.moveCenter(QPointF(inner.center()) + QPointF(.5, .5))
                p.drawPixmap(target, pix, QRectF(pix.rect()))
            x += box_w + 12
        right = r.right() - 12
        p.setFont(font('text', 17, True))
        p.setPen(QColor(t.alert))
        p.drawText(QRect(right - 16, r.y(), 16, r.height()), Qt.AlignCenter, '★' if g.favorite else '')
        right -= 26
        plays = f"{g.play_count} {w.T('plays')}"
        last = (time.strftime('%d.%m.%Y', time.localtime(g.last_played))
                if g.last_played else w.T('Never'))
        columns = []
        if width > 820:
            columns = [(g.label, 170), (plays, 110), (last, 110)]
        elif width > 620:
            columns = [(paint.SHORT.get(g.engine, '?'), 80), (plays, 110)]
        p.setFont(font('mono', 13, True))
        for text, size in reversed(columns):
            right -= size
            p.setPen(QColor(t.dim))
            p.drawText(QRect(right, r.y(), size - 8, r.height()), Qt.AlignRight | Qt.AlignVCenter, text)
        space = max(20, right - x - 8)
        two = not columns
        p.setPen(QColor(t.ink))
        p.setFont(font('display', 15 if t.compact else 17))
        title = p.fontMetrics().elidedText(g.title, Qt.ElideRight, space)
        p.drawText(QRect(x, r.y() + (2 if two else 0), space, r.height() // 2 + 4 if two else r.height()),
                   Qt.AlignLeft | Qt.AlignVCenter, title)
        if two:
            p.setFont(font('mono', 12, True))
            p.setPen(QColor(t.dim))
            sub = f"{paint.SHORT.get(g.engine, '?')} · {plays}"
            p.drawText(QRect(x, r.center().y() + 4, space, r.height() // 2 - 6), Qt.AlignLeft | Qt.AlignVCenter,
                       p.fontMetrics().elidedText(sub, Qt.ElideRight, space))
