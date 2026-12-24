"""Window furniture: wrapping rows, the letter of the selected game, the mail-sorting
bar, the empty page and the postal marks."""

from PySide6.QtCore import Qt, QSize, QRect, QRectF, QPointF, QTimer, QVariantAnimation, QEasingCurve
from PySide6.QtGui import QColor, QPainter, QPen, QTextLayout, QTextOption, QFontMetrics
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLayout, QWidget

from . import paint
from .album import wrapped
from .widgets import font


class Wrap(QLayout):
    """A row that wraps. Items added with `grow` take the free space of their line;
    the first `end` item pushes itself and what follows it to the right."""

    def __init__(self, parent=None, gap=8):
        super().__init__(parent)
        self.gap = gap
        self.entries = []
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self.entries.append([item, False, False])

    def add(self, widget, grow=False, end=False):
        self.addWidget(widget)
        self.entries[-1][1:] = grow, end

    def insertWidget(self, index, widget):
        self.addWidget(widget)
        self.entries.insert(index, self.entries.pop())
        self.invalidate()

    def count(self):
        return len(self.entries)

    def itemAt(self, i):
        return self.entries[i][0] if 0 <= i < len(self.entries) else None

    def takeAt(self, i):
        return self.entries.pop(i)[0] if 0 <= i < len(self.entries) else None

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self.arrange(QRect(0, 0, width, 0), False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self.arrange(rect, True)

    def sizeHint(self):
        items = [e[0] for e in self.entries if not e[0].isEmpty()]
        return QSize(sum(i.sizeHint().width() + self.gap for i in items),
                     max((i.sizeHint().height() for i in items), default=0))

    def minimumSize(self):
        size = QSize()
        for item, *_ in self.entries:
            if not item.isEmpty():
                size = size.expandedTo(item.minimumSize())
        return size

    def arrange(self, rect, apply):
        lines, line, used = [], [], 0
        for entry in self.entries:
            item, grow, _ = entry
            if item.isEmpty():
                continue
            width = item.minimumSize().width() if grow else item.sizeHint().width()
            width = max(width, 120 if grow else 0)
            if line and used + self.gap + width > rect.width():
                lines.append(line)
                line, used = [], 0
            used += (self.gap if line else 0) + width
            line.append((entry, min(width, rect.width())))
        if line:
            lines.append(line)
        y = rect.y()
        for line in lines:
            height = max(e[0][0].sizeHint().height() for e in line)
            free = rect.width() - sum(w for _, w in line) - self.gap * (len(line) - 1)
            growing = [e for e, _ in line if e[1]]
            x = rect.x()
            pushed = False
            for (item, grow, end), width in line:
                if grow and free > 0:
                    extra = min(free // len(growing), max(0, item.maximumSize().width() - width))
                    width += extra
                if end and not pushed:
                    pushed = True
                    if not growing:
                        x += max(0, free)
                if apply:
                    h = min(height, item.maximumSize().height())
                    item.setGeometry(QRect(x, y + (height - h) // 2, width, h))
                x += width + self.gap
            y += height + self.gap
        return max(0, y - rect.y() - self.gap)


class Headline(QWidget):
    """A title that shrinks to fit two lines, then elides."""

    def __init__(self, largest=34, smallest=19, lines=2, color=None):
        super().__init__()
        self.largest, self.smallest, self.lines = largest, smallest, lines
        self.value = ''
        self.color = color
        self.setMinimumWidth(40)

    def setText(self, text):
        self.value = text
        self.setAccessibleName(text)
        self.fit()
        self.update()

    def text(self):
        return self.value

    def setSizes(self, largest, smallest):
        self.largest, self.smallest = largest, smallest
        self.fit()

    def measure(self, size, width):
        layout = QTextLayout(self.value, font('display', size))
        option = QTextOption()
        option.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        layout.setTextOption(option)
        layout.beginLayout()
        n = 0
        while n <= self.lines:
            line = layout.createLine()
            if not line.isValid():
                break
            line.setLineWidth(width)
            n += 1
        layout.endLayout()
        return n

    def fit(self):
        width = max(40, self.width())
        size = self.largest
        while size > self.smallest and self.measure(size, width) > self.lines:
            size -= 2
        self.size_px = size
        n = max(1, min(self.lines, self.measure(size, width)))
        height = n * QFontMetrics(font('display', size)).lineSpacing()
        if self.minimumHeight() != height or self.maximumHeight() != height:
            self.setFixedHeight(height)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setFont(font('display', self.size_px if hasattr(self, 'size_px') else self.largest))
        p.setPen(QColor(self.color) if self.color else self.palette().windowText().color())
        wrapped(p, QRectF(self.rect()), self.value, self.lines, Qt.AlignLeft)


class Poster(QWidget):
    """The selected game's stamp, enlarged on the letter."""

    def __init__(self, window):
        super().__init__()
        self.w = window
        self.pix = None
        self.game = None
        self.mark = 1.0
        self.note = ''
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(260)
        self.anim.setStartValue(1.9)
        self.anim.setEndValue(1.0)
        self.anim.setEasingCurve(QEasingCurve.OutBack)
        self.anim.valueChanged.connect(self.stamped)

    def stamped(self, value):
        self.mark = value
        self.update()

    def show_game(self, game, pix, note=''):
        changed = game is not None and (self.game is None or self.game.gid != game.gid)
        self.game, self.pix, self.note = game, pix, note
        if changed:
            self.anim.stop()
            self.mark = 1.0
            if not self.w.cfg['ui']['reduce_motion'] and game.last_played:
                self.anim.start()
        self.update()

    def paintEvent(self, event):
        if self.game is None:
            return
        p = QPainter(self)
        box_w, box_h = self.width() - 2 * paint.MARGIN - 8, self.height() - 2 * paint.MARGIN - paint.FOOT - 8
        if self.pix is not None and self.pix.isNull():
            box_w = min(box_w, int(box_h * .82))
        size = paint.stamp_size(self.pix, box_w, box_h)
        x, y = (self.width() - size[0]) // 2, (self.height() - size[1]) // 2
        p.translate(self.width() / 2, self.height() / 2)
        p.rotate(1.6)
        p.translate(-self.width() / 2, -self.height() / 2)
        paint.stamp(p, x, y, size, self.pix, self.game, self.w.theme, self.mark)
        if self.note:
            p.resetTransform()
            p.translate(self.width() / 2, self.height() / 2)
            p.rotate(-12)
            p.setFont(font('mono', 17, True))
            width = p.fontMetrics().horizontalAdvance(self.note) + 20
            band = QRectF(-width / 2, -18, width, 36)
            p.fillRect(band, QColor(self.w.theme.paper))
            p.setPen(QPen(QColor(self.w.theme.red), 3))
            p.drawRect(band)
            p.drawText(band, Qt.AlignCenter, self.note)


class Letter(QWidget):
    """An airmail envelope: paper with a striped edge."""

    def __init__(self, theme):
        super().__init__()
        self.theme = theme
        self.setObjectName('letter')

    def paintEvent(self, event):
        p = QPainter(self)
        rect = self.rect()
        p.fillRect(rect, QColor(self.theme.paper))
        paint.airmail(p, rect, self.theme, 8)


class SortingBar(QWidget):
    """Shown while mail is sorted (a library scan). Stripes move unless motion is reduced."""

    def __init__(self, theme, motion, cancel):
        super().__init__()
        self.theme, self.motion = theme, motion
        self.phase = 0
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 12, 14, 12)
        self.message = QLabel()
        self.message.setObjectName('cap')
        self.message.setMinimumWidth(40)
        row.addWidget(self.message, 1)
        row.addWidget(cancel)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.step)

    def setText(self, text):
        self.message.setText(text)

    def step(self):
        self.phase += 3
        self.update()

    def showEvent(self, event):
        if self.motion:
            self.timer.start(50)

    def hideEvent(self, event):
        self.timer.stop()

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(self.theme.panel))
        paint.airmail(p, self.rect(), self.theme, 6, self.phase)


class Mark(QWidget):
    """The wordmark: a date cancel beside the project name."""

    def __init__(self, theme):
        super().__init__()
        self.theme = theme
        self.compact = False
        self.setAccessibleName('RPGLaunch')

    def sizeHint(self):
        width = QFontMetrics(font('display', 23)).horizontalAdvance('RPGLaunch')
        return QSize(46 if self.compact else 56 + width, 42)

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self.theme
        c = QPointF(21, self.height() / 2)
        p.translate(c)
        p.rotate(-12)
        p.setPen(QPen(QColor(t.accent), 2.2))
        p.drawEllipse(QPointF(), 18, 18)
        p.setPen(QPen(QColor(t.accent), 1))
        p.drawEllipse(QPointF(), 13, 13)
        p.setFont(font('mono', 12, True))
        p.drawText(QRectF(-18, -18, 36, 36), Qt.AlignCenter, 'RM')
        p.resetTransform()
        if not self.compact:
            p.setPen(QColor(t.ink))
            p.setFont(font('display', 23))
            p.drawText(QRect(48, 0, self.width() - 48, self.height()), Qt.AlignLeft | Qt.AlignVCenter,
                       'RPGLaunch')


class Page(QWidget):
    """The window background; announces a folder being dragged over it."""

    def __init__(self, theme):
        super().__init__()
        self.theme = theme
        self.message = ''
        self.setObjectName('page')
        self.setAttribute(Qt.WA_StyledBackground)


class DropVeil(QWidget):
    def __init__(self, parent, theme):
        super().__init__(parent)
        self.theme = theme
        self.message = ''
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.hide()

    def paintEvent(self, event):
        p = QPainter(self)
        veil = QColor(self.theme.bg)
        veil.setAlpha(225)
        p.fillRect(self.rect(), veil)
        p.setPen(QPen(QColor(self.theme.accent), 4, Qt.DashLine))
        p.drawRect(self.rect().adjusted(14, 14, -14, -14))
        p.setPen(QColor(self.theme.ink))
        p.setFont(font('display', 24))
        p.drawText(self.rect().adjusted(30, 30, -30, -30), Qt.AlignCenter | Qt.TextWordWrap, self.message)


class EmptyPage(QWidget):
    """An album page with empty mounts waiting for stamps."""

    def __init__(self, theme):
        super().__init__()
        self.theme = theme

    def paintEvent(self, event):
        p = QPainter(self)
        t = self.theme
        line = QColor(t.line)
        p.setPen(QPen(line, 2, Qt.DashLine))
        w, h, gap = 118, 146, 30
        columns = max(1, (self.width() + gap) // (w + gap))
        left = (self.width() - columns * (w + gap) + gap) // 2
        for row in range((self.height() + gap) // (h + gap) + 1):
            y = 8 + row * (h + gap)
            for col in range(columns):
                p.drawRect(left + col * (w + gap), y, w, h)
            p.fillRect(0, y + h - 14, self.width(), 1, line)


class Postmarked(QWidget):
    """A rubber stamp such as RETURNED, used by errors and empty results."""

    def __init__(self, text, color):
        super().__init__()
        self.text, self.color = text, color
        self.setAccessibleName(text)
        self.setFixedHeight(70)

    def setText(self, text):
        self.text = text
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(font('mono', 20, True))
        width = min(self.width() - 12, p.fontMetrics().horizontalAdvance(self.text) + 34)
        p.translate(self.width() / 2, self.height() / 2)
        p.rotate(-5)
        box = QRectF(-width / 2, -23, width, 46)
        p.setPen(QPen(QColor(self.color), 3))
        p.drawRoundedRect(box, 5, 5)
        p.setPen(QPen(QColor(self.color), 1))
        p.drawRoundedRect(box.adjusted(4, 4, -4, -4), 3, 3)
        p.drawText(box, Qt.AlignCenter, self.text)
