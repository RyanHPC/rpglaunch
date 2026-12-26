"""Shared Qt styling, icons, buttons and the library card delegate."""

from PySide6.QtCore import Qt, QSize, QRect, QPoint
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygon, QLinearGradient, QPainterPath
from PySide6.QtWidgets import QApplication, QPushButton, QStyledItemDelegate, QStyle
from functools import lru_cache
from pathlib import Path

ASSETS = Path(__file__).with_name('assets')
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


def app_icon():
    """The grimoire, for the window, the task bar and the fallback header."""
    return QIcon(str(ASSETS / 'rpgrimoire.png'))   # needs no SVG plugin


@lru_cache(maxsize=128)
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
    pix.setDevicePixelRatio(2)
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
            ("#f4f5fb", "#ffffff", "#d4d4e2", "#191a28", "#53546a", "#eae8f9")
            if light
            else ("#0d0b19", "#171328", "#303144", "#f7f7ff", "#a6a8bf", "#29213e")
        )
        if ui['theme']=='contrast':
            self.bg,self.panel,self.line,self.ink,self.dim,self.tint=(
                '#000000','#090909','#aaaaaa','#ffffff','#eeeeee','#28243b')
        mint = ui["accent"] == "mint"
        self.accent = (
            ("#126555" if mint else "#6041bd")
            if light
            else ("#76dfbb" if mint else "#bd9aff")
        )
        self.on = "#ffffff" if light else "#0d0b19"
        self.pad = 5 if ui["density"] == "compact" else 10

    def css(self):
        return """
        QWidget {background:%(bg)s; color:%(ink)s; font-size:14px; selection-background-color:%(accent)s; selection-color:%(on)s}
        #panel, #panel QLabel, QMenu, QStatusBar {background:%(panel)s}
        #panel {border:none}
        #stage {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 %(tint)s,stop:1 %(bg)s);border-right:1px solid %(line)s}
        #stage QLabel {background:transparent}
        #setting {background:%(panel)s;border-radius:10px}
        #setting QLabel, #setting QCheckBox {background:transparent}
        #categories {background:%(panel)s;border-radius:10px;padding:6px}
        #categories::item {border-radius:7px;padding:5px 7px}
        #categories::item:selected {color:%(accent)s;background:%(tint)s}
        QPushButton#nav:checked {border-bottom:2px solid %(accent)s}
        QLabel#brand {color:%(accent)s}
        QStatusBar {border-top:1px solid %(line)s}
        QLabel#number {background:%(tint)s;color:%(accent)s;padding:4px 10px;border-radius:10px;font-weight:bold}
        QStatusBar {padding:4px 15px}
        QPushButton#flat:checked {background:%(tint)s;border:1px solid %(line)s}
        QPushButton#primary:hover {background:%(ink)s;color:%(bg)s}
        QLabel#title {font-size:27px;font-weight:700;}
        QLabel#brand {font-size:21px;font-weight:700;}
        QLabel#hint, QStatusBar {color:%(dim)s;font-size:13px;}
        QLabel#cap {color:%(dim)s;font-size:11px;letter-spacing:2px;font-weight:bold}
        QPushButton,QLineEdit,QComboBox,QSpinBox,QKeySequenceEdit {background:%(tint)s;border:1px solid transparent;padding:%(pad)spx 11px;border-radius:6px;min-height:20px}
        QCheckBox::indicator {width:18px;height:18px;background:%(bg)s;border:2px solid %(dim)s;border-radius:4px}
        QCheckBox::indicator:checked {background:%(accent)s;border:4px solid %(tint)s;width:14px;height:14px}
        QCheckBox:focus {border:1px solid %(accent)s}
        QPushButton#nav {text-align:left;padding:9px 12px;background:transparent}
        QPushButton#flat {background:transparent}
        QPushButton#nav:checked,QPushButton#flat:checked {background:%(tint)s;color:%(accent)s;font-weight:bold}
        QPushButton#primary {background:%(accent)s;color:%(on)s;font-weight:bold;}
        QPushButton:disabled {color:%(dim)s;background:%(panel)s}
        QPushButton:hover,QPushButton#nav:hover,QPushButton#flat:hover,QKeySequenceEdit:focus,QSpinBox:focus,QPushButton:focus,QLineEdit:focus,QComboBox:focus,QAbstractItemView:focus {border:1px solid %(accent)s}
        QMenu::separator {height:1px;background:%(line)s;margin:4px}
        QMenu {padding:6px;border:1px solid %(line)s}
        QMenu::item {border-radius:6px}
        QDialog {border:1px solid %(line)s}
        QDialog QLineEdit {min-height:24px}
        QToolTip {color:%(ink)s;background:%(panel)s;border:1px solid %(line)s;padding:6px}
        QMenu::item, QListWidget::item {padding:9px 15px;}
        QMenu::item:selected,QListWidget::item:selected {background:%(tint)s;color:%(accent)s}
        QAbstractItemView,QScrollArea {border:1px solid transparent;outline:none}
        QScrollBar:vertical {width:8px;background:%(bg)s}
        QScrollBar::handle:vertical {background:%(line)s;min-height:30px}
        QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0px}
        """ % vars(self)


class Cards(QStyledItemDelegate):
    def __init__(self, window):
        super().__init__(window.grid)
        self.w = window

    def editorEvent(self,event,model,option,index):
        if (self.w.tiles and event.type()==event.Type.MouseButtonRelease
                and event.button()==Qt.LeftButton):
            r=option.rect.adjusted(0,0,-self.w.theme.pad,-54-self.w.theme.pad)
            if QRect(r.right()-45,r.bottom()-45,36,36).contains(event.position().toPoint()):
                self.w.grid.setCurrentIndex(index)
                self.w.play()
                return True
        return super().editorEvent(event,model,option,index)

    def sizeHint(self, option, index):
        return self.w.cell if self.w.tiles else QSize(300, 88)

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
                56 if row else r.width(),
                r.height() if row else r.height() - 54,
            )
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            if sel:
                p.setBrush(QColor(t.tint if sel else t.panel))
                p.drawRoundedRect(r.adjusted(-5,-5,5,5),10,10)
            scale = w.grid.devicePixelRatioF()
            ui = w.cfg['ui']
            width, height = (56, 68) if row else (ui['cover_w'], ui['cover_h'])
            pix = w.thumbs.get(g.cover, round(width*scale), round(height*scale))
            if pix is None:
                p.fillRect(box,QColor(t.tint))
                p.setPen(QColor(t.dim))
                p.drawText(box,Qt.AlignCenter,'· · ·')
            elif pix.isNull():
                clip = QPainterPath()
                clip.addRoundedRect(box,9,9)
                p.save()
                p.setClipPath(clip)
                from zlib import crc32
                seed = crc32((g.title+g.engine).encode())
                hue = 170 + seed % 151
                gradient = QLinearGradient(box.topLeft(), box.bottomRight())
                gradient.setColorAt(0,QColor.fromHsv(hue,155,144))
                gradient.setColorAt(1,QColor('#141329'))
                p.fillRect(box,gradient)
                p.setBrush(QColor('#eadfff'))
                c = box.center()
                p.drawEllipse(c,box.width()//6,box.width()//6)
                for i in range(27):
                    p.drawRect(box.x()+((seed>>i)*31)%box.width(), box.y()+((seed>>i)*17)%box.height(),2,2)
                for i in range(2):
                    p.setBrush(QColor('#443768' if not i else '#211c39'))
                    points = [box.bottomLeft()]
                    for j in range(12):
                        points.append(QPoint(box.x()+j*box.width()//10, c.y()+box.height()*(15+i*17-(seed>>j)%24)//100))
                    p.drawPolygon(QPolygon(points+[box.bottomRight()]))
                if not row:
                    p.setPen(QColor('#ffffff'))
                    p.drawText(box.adjusted(6,8,-6,-18), Qt.AlignBottom|Qt.AlignHCenter|Qt.TextWordWrap,g.title)
                p.restore()
            else:
                p.setRenderHint(QPainter.Antialiasing,False)
                p.drawPixmap(box, pix, pix.rect())
            if sel or opt.state & QStyle.State_MouseOver:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(t.accent if sel else t.dim), 2))
                p.drawRoundedRect((r if row else box).adjusted(-2,-2,2,2),10,10)
                if not row:
                    b = QRect(box.right()-45,box.bottom()-45,36,36)
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(t.accent))
                    p.drawEllipse(b)
                    p.setBrush(QColor(t.on))
                    p.drawPolygon(QPolygon([b.center()+QPoint(x,y) for x,y in [(-4,-7),(7,0),(-4,7)]]))
            x, y = (r.x() + 78, r.y() + 18) if row else (r.x(), box.bottom() + 10)
            f = p.font()
            f.setBold(True)
            f.setPixelSize(15)
            p.setFont(f)
            p.setPen(QColor(t.accent if sel else t.ink))
            p.drawText(
                x,
                y + 14,
                p.fontMetrics().elidedText(g.title, Qt.ElideRight, r.width() // 3 if row else r.right() - x - 22),
            )
            p.setPen(QColor(t.accent if g.favorite else t.dim))
            p.drawText(r.right() - 18, y + 14, "★" if g.favorite else "")
            f.setBold(False)
            f.setPixelSize(12)
            p.setFont(f)
            p.setPen(QColor(t.dim))
            if row:
                p.drawText(r.x()+r.width()//2, y+14, g.label)
                p.drawText(r.right()-115, y+14, f'{g.play_count} ×')
                p.fillRect(r.x(), r.bottom()+4, r.width(), 1, QColor(t.line))
            else:
                p.drawText(x, y+35, g.label)
        finally:
            p.restore()
