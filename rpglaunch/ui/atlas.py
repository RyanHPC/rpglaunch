"""Atlas: crisp map symbols, paper and ink."""

from PySide6.QtCore import Qt, QSize, QRect, QPoint
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygon, QImageReader
from PySide6.QtWidgets import QApplication, QPushButton, QStyledItemDelegate, QStyle
from functools import lru_cache

ROLE = Qt.ItemDataRole.UserRole
SVG = {
    "all": "M3 4h4v16H3z M10 4h3v16h-3z M16 5l3-1 3 15-3 1z",
    "star": "M12 2l3 7 7 1-5 5 1 7-6-4-6 4 1-7-5-5 7-1z",
    "recent": "M12 2a10 10 0 1 1-.01 0 M12 6v6l4 2",
    "grid": "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
    "list": "M3 5h2m4 0h12 M3 12h2m4 0h12 M3 19h2m4 0h12",
    "scan": "M3 10A9 9 0 0 1 19 6l2 3m0-6v6h-6 M21 14A9 9 0 0 1 5 18l-2-3m0 6v-6h6",
    "settings": "M3 7h5m6 0h7M3 17h9m6 0h3 M8 7a3 3 0 1 1 .01 .1 M12 17a3 3 0 1 1 .01 .1",
    "plus": "M4 12h16M12 4v16",
    "search": "M10 3a7 7 0 1 1-.01 0 M15 15l6 6",
    "details": "M3 4h18v16H3z M14 4v16",
    "more": "M4 12h1m6 0h1m6 0h1",
    "cube": "M12 2l9 5v10l-9 5-9-5V7z M3 7l9 5 9-5 M12 12v10",
}


def icon(name, color, size=20):
    from PySide6.QtSvg import QSvgRenderer

    pix = QPixmap(size * 2, size * 2)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    if name == "sword":
        p.scale(size / 12, size / 12)
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        p.drawPolygon(
            QPolygon(
                [
                    QPoint(x, y)
                    for x, y in [
                        (2, 20),
                        (6, 16),
                        (3, 13),
                        (5, 11),
                        (8, 14),
                        (8, 11),
                        (17, 2),
                        (22, 2),
                        (22, 7),
                        (13, 16),
                        (10, 16),
                        (13, 19),
                        (11, 21),
                        (8, 18),
                        (4, 22),
                    ]
                ]
            )
        )
        p.drawRect(3, 4, 5, 1)
        p.drawRect(5, 2, 1, 5)
        p.drawRect(18, 17, 3, 1)
        p.drawRect(19, 16, 1, 3)
    else:
        svg = f'<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path d="{SVG[name]}" fill="none" stroke="{color}" stroke-width="1.9" stroke-linejoin="round" stroke-linecap="round"/></svg>'
        QSvgRenderer(svg.encode()).render(p)
    p.end()
    return QIcon(pix)


def button(text, slot, style="", symbol="", color="#ddddcc"):
    b = QPushButton(text)
    b.setObjectName(style)
    if symbol:
        b.setIcon(icon(symbol, color))
        b.setIconSize(QSize(19, 19))
    b.clicked.connect(lambda: slot())
    return b


class Theme:
    def __init__(self, ui):
        light = ui["theme"] == "light" or (
            ui["theme"] == "system"
            and QApplication.palette().window().color().lightness() > 127
        )
        self.bg, self.panel, self.line, self.ink, self.dim, self.tint = (
            ("#f7f3e7", "#fffdf5", "#cdcabb", "#132e2b", "#526660", "#e3e6d6")
            if light
            else ("#101c1d", "#162627", "#2b3e3e", "#f7f4e9", "#adbfbb", "#273939")
        )
        mint = ui["accent"] == "mint"
        self.accent = (
            ("#126555" if mint else "#a43b0a")
            if light
            else ("#76dfbb" if mint else "#ff9051")
        )
        self.on = "#ffffff" if light else "#101c1d"
        self.pad = 5 if ui["density"] == "compact" else 8

    def css(self):
        return """
        QWidget {background:%(bg)s; color:%(ink)s; font-size:14px; selection-background-color:%(accent)s; selection-color:%(on)s}
        #panel, #panel QLabel, QMenu, QStatusBar {background:%(panel)s}
        #panel {border:1px solid %(line)s}
        QLabel#title {font-size:27px;font-weight:700;}
        QLabel#brand {font-size:21px;font-weight:700;}
        QLabel#hint, QStatusBar {color:%(dim)s;font-size:13px;}
        QLabel#cap {color:%(dim)s;font-size:11px;letter-spacing:2px;font-weight:bold}
        QPushButton,QLineEdit,QComboBox,QSpinBox,QKeySequenceEdit {background:%(tint)s;border:1px solid transparent;padding:%(pad)spx 11px;border-radius:6px;min-height:20px}
        QCheckBox::indicator {width:18px;height:18px;background:%(bg)s;border:2px solid %(dim)s;border-radius:4px}
        QCheckBox::indicator:checked {background:%(accent)s;border:4px solid %(tint)s;width:14px;height:14px}
        QCheckBox:focus {border:1px solid %(accent)s}
        QPushButton#nav {text-align:left;padding:10px 12px;background:transparent}
        QPushButton#flat {background:transparent}
        QPushButton#nav:checked,QPushButton#flat:checked {background:%(tint)s;color:%(accent)s;font-weight:bold}
        QPushButton#primary {background:%(accent)s;color:%(on)s;font-weight:bold;}
        QPushButton:disabled {color:%(dim)s;background:%(panel)s}
        QPushButton:hover,QPushButton#nav:hover,QPushButton#flat:hover,QPushButton:focus,QLineEdit:focus,QComboBox:focus,QAbstractItemView:focus {border:1px solid %(accent)s}
        QMenu::item, QListWidget::item {padding:9px 15px;}
        QMenu::item:selected,QListWidget::item:selected {background:%(tint)s;color:%(accent)s}
        QAbstractItemView,QScrollArea {border:1px solid transparent;outline:none}
        QScrollBar:vertical {width:8px;background:%(bg)s}
        QScrollBar::handle:vertical {background:%(line)s;min-height:30px}
        QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0px}
        """ % vars(self)


@lru_cache(maxsize=96)
def image(path, w, h):
    reader = QImageReader(path)
    if not reader.canRead():
        return QPixmap()
    reader.setScaledSize(reader.size().scaled(w, h, Qt.KeepAspectRatioByExpanding))
    return QPixmap.fromImage(reader.read())


class Cards(QStyledItemDelegate):
    def __init__(self, window):
        super().__init__(window.grid)
        self.w = window

    def sizeHint(self, option, index):
        return self.w.cell if self.w.tiles else QSize(300, 78)

    def paint(self, p, opt, index):
        w = self.w
        t = w.theme
        g = w.lookup[index.data(ROLE)]
        p.save()
        try:
            row = not w.tiles
            r = opt.rect.adjusted(t.pad, t.pad, -t.pad, -t.pad)
            sel = opt.state & QStyle.State_Selected
            box = QRect(
                r.x(),
                r.y(),
                48 if row else r.width(),
                r.height() if row else r.height() - 54,
            )
            if row:
                p.fillRect(r, QColor(t.tint if sel else t.panel))
            pix = (
                image(g.cover, box.width(), box.height())
                if g.cover and g.cover != "-"
                else QPixmap()
            )
            if pix.isNull():
                p.fillRect(box, QColor(t.tint))
                icon("sword", t.dim, 32).paint(
                    p, box.center().x() - 16, box.center().y() - 16, 32, 32
                )
            else:
                p.drawPixmap(
                    box,
                    pix,
                    QRect(
                        (pix.width() - box.width()) // 2,
                        (pix.height() - box.height()) // 2,
                        box.width(),
                        box.height(),
                    ),
                )
            if sel or opt.state & QStyle.State_MouseOver:
                p.setPen(QPen(QColor(t.accent if sel else t.dim), 2))
                p.drawRect((r if row else box).adjusted(-2, -2, 2, 2))
            x, y = (r.x() + 64, r.y() + 8) if row else (r.x(), box.bottom() + 10)
            f = p.font()
            f.setBold(True)
            f.setPixelSize(15)
            p.setFont(f)
            p.setPen(QColor(t.accent if sel else t.ink))
            p.drawText(
                x,
                y + 14,
                p.fontMetrics().elidedText(g.title, Qt.ElideRight, r.right() - x - 22),
            )
            p.setPen(QColor(t.accent if g.favorite else t.dim))
            p.drawText(r.right() - 18, y + 14, "★" if g.favorite else "⋯")
            f.setBold(False)
            f.setPixelSize(12)
            p.setFont(f)
            p.setPen(QColor(t.dim))
            p.drawText(
                x, y + 35, g.label + (f"    /    {g.play_count}×" if row else "")
            )
        finally:
            p.restore()
