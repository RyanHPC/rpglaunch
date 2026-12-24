"""Visual identity: palettes, bundled fonts, line icons, buttons and the Qt style sheet.

The interface is a stamp collector's stockbook. Pages follow the chosen theme;
stamps and the selected game's letter are always printed on paper.
"""

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import QApplication, QPushButton

ROLE = Qt.ItemDataRole.UserRole
FONT_DIR = Path(__file__).with_name('fonts')
ART_DIR = Path(__file__).with_name('art')
# Latin faces are bundled (OFL); Japanese falls back to the system CJK fonts.
CJK = ['Noto Sans CJK JP', 'Noto Sans JP', 'Source Han Sans JP', 'Noto Sans', 'DejaVu Sans']
FAMILIES = {
    'text': ['Atkinson Hyperlegible', *CJK, 'sans-serif'],
    'display': ['Young Serif', 'Noto Serif CJK JP', *CJK, 'serif'],
    'mono': ['Courier Prime', 'Noto Sans Mono CJK JP', *CJK, 'monospace'],
}
SVG = {
    'star': 'M12 2.5l2.9 6.2 6.6.8-4.9 4.6 1.3 6.6L12 17.4l-5.9 3.3 1.3-6.6-4.9-4.6 6.6-.8z',
    'grid': 'M3 4h7v7H3z M14 4h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
    'list': 'M3 6h2 M9 6h12 M3 12h2 M9 12h12 M3 18h2 M9 18h12',
    'scan': 'M4 10a8 8 0 0 1 14-4l2 2 M20 3v5h-5 M20 14a8 8 0 0 1-14 4l-2-2 M4 21v-5h5',
    'settings': 'M4 7h9 M17 7h3 M4 17h3 M11 17h9 M13 7a2 2 0 1 0 4 0a2 2 0 1 0-4 0 '
                'M7 17a2 2 0 1 0 4 0a2 2 0 1 0-4 0',
    'plus': 'M5 12h14 M12 5v14',
    'search': 'M10.5 4a6.5 6.5 0 1 0 0 13a6.5 6.5 0 1 0 0-13 M15.5 15.5L21 21',
    'details': 'M3 5h18v14H3z M3 6l9 7 9-7',
    'more': 'M5 12h.5 M12 12h.5 M19 12h.5',
    'command': 'M4 5h16v14H4z M7 9l3 3-3 3 M12 15h5',
    'sliders': 'M5 4v16 M12 4v16 M19 4v16 M3 9h4 M10 15h4 M17 8h4',
    'play': 'M8 5l11 7-11 7z',
    'reset': 'M5 9a8 8 0 1 1-1 4 M4 4v6h6',
    'close': 'M6 6l12 12 M18 6L6 18',
}


@lru_cache(maxsize=1)
def load_fonts():
    for path in sorted(FONT_DIR.glob('*.ttf')):
        QFontDatabase.addApplicationFont(str(path))


def font(kind, size, bold=False):
    f = QFont()
    f.setFamilies(FAMILIES[kind])
    f.setPixelSize(max(6, int(size)))
    f.setBold(bold)
    return f


@lru_cache(maxsize=128)
def icon(name, color, size=20):
    from PySide6.QtCore import QByteArray
    from PySide6.QtSvg import QSvgRenderer

    pix = QPixmap(size * 2, size * 2)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    fill = color if name in ('play',) else 'none'
    svg = (f'<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path d="{SVG[name]}" '
           f'fill="{fill}" stroke="{color}" stroke-width="2" stroke-linejoin="round" '
           'stroke-linecap="round"/></svg>')
    QSvgRenderer(QByteArray(svg.encode())).render(painter)
    painter.end()
    pix.setDevicePixelRatio(2)
    return QIcon(pix)


class Push(QPushButton):
    """A button that also answers Return, so every control works from the keyboard."""

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and not event.isAutoRepeat():
            self.click()
            return
        super().keyPressEvent(event)


def button(text, slot, style='', symbol='', color='#ddddcc'):
    b = QPushButton(text)
    b.setObjectName(style)
    if symbol:
        b.setIcon(icon(symbol, color))
        b.setIconSize(QSize(18, 18))
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda: slot())
    return b


class Theme:
    def __init__(self, ui):
        load_fonts()
        name = ui['theme']
        if name == 'system':
            app = QApplication.instance()
            base = app.property('systemPalette') if app else None
            base = base or QApplication.palette()
            name = 'light' if base.window().color().lightness() > 127 else 'dark'
        self.name = name
        mint = ui['accent'] == 'mint'
        if name == 'light':
            self.bg, self.panel, self.line = '#e6dbc3', '#f5efdf', '#8d7e60'
            self.ink, self.dim, self.tint = '#1c1814', '#4c4232', '#dacda9'
            self.accent = '#0b5a47' if mint else '#5130ad'
            self.on, self.focus, self.alert = '#ffffff', '#0047c2', '#9f2817'
            self.paper, self.paper_ink, self.paper_dim = '#fffaed', '#1c1814', '#55493a'
        elif name == 'contrast':
            self.bg, self.panel, self.line = '#000000', '#000000', '#ffffff'
            self.ink, self.dim, self.tint = '#ffffff', '#f2f2f2', '#262626'
            self.accent = '#9dffd8' if mint else '#dccdff'
            self.on, self.focus, self.alert = '#000000', '#ffe600', '#ff9c8c'
            self.paper, self.paper_ink, self.paper_dim = '#ffffff', '#000000', '#111111'
        else:
            self.bg, self.panel, self.line = '#161310', '#262119', '#5a5042'
            self.ink, self.dim, self.tint = '#f4edde', '#c0b49d', '#332d23'
            self.accent = '#78ddb4' if mint else '#bda8ff'
            self.on, self.focus, self.alert = '#161310', '#ffd23f', '#ff8a73'
            self.paper, self.paper_ink, self.paper_dim = '#f2e9d5', '#1c1814', '#55493a'
        # Ink colours used on paper keep their contrast in every theme.
        self.seal = '#0b5a47' if mint else '#5130ad'
        self.paper_focus = '#0047c2'
        self.red, self.blue = '#b8321f', '#24508f'
        self.pad = 6 if ui['density'] == 'compact' else 11
        self.compact = ui['density'] == 'compact'

    def palette(self):
        p = QPalette()
        roles = {
            QPalette.Window: self.bg, QPalette.WindowText: self.ink,
            QPalette.Base: self.panel, QPalette.AlternateBase: self.tint,
            QPalette.Text: self.ink, QPalette.Button: self.tint,
            QPalette.ButtonText: self.ink, QPalette.Highlight: self.accent,
            QPalette.HighlightedText: self.on, QPalette.ToolTipBase: self.paper,
            QPalette.ToolTipText: self.paper_ink, QPalette.PlaceholderText: self.dim,
        }
        for role, color in roles.items():
            p.setColor(role, QColor(color))
        for role in (QPalette.Text, QPalette.ButtonText, QPalette.WindowText):
            p.setColor(QPalette.Disabled, role, QColor(self.line))
        return p

    def css(self):
        values = dict(vars(self))
        values['vpad'] = 3 if self.compact else 7
        light_page = self.name == 'light'
        art = ART_DIR.as_posix()
        arrows = 'dark' if light_page else 'light'
        values['check'] = f'{art}/check-{"light" if light_page else "dark"}.svg'
        values['up'] = f'{art}/up-{arrows}.svg'
        values['down'] = f'{art}/down-{arrows}.svg'
        for kind, families in FAMILIES.items():
            values[kind] = ', '.join(f'"{f}"' for f in families[:-1])
        return """
        QWidget { color:%(ink)s; font-family:%(text)s; font-size:14px;
                  selection-background-color:%(accent)s; selection-color:%(on)s }
        QMainWindow, QDialog, #page { background:%(bg)s }
        QLabel { background:transparent }
        QLabel#title { font-family:%(display)s; font-size:26px }
        QLabel#empty { font-family:%(display)s; font-size:30px }
        QLabel#brand { font-family:%(display)s; font-size:19px; color:%(accent)s }
        QLabel#hint { color:%(dim)s; font-size:13px }
        QLabel#cap, QLabel#number { font-family:%(mono)s; font-size:12px; font-weight:bold; color:%(dim)s }
        QLabel#number { color:%(accent)s }

        QPushButton { background:%(tint)s; border:2px solid %(line)s; border-radius:3px;
                      padding:%(vpad)spx 12px; min-height:20px; font-weight:bold }
        QPushButton:hover { border-color:%(ink)s }
        QPushButton:pressed { background:%(panel)s }
        QPushButton:disabled { color:%(dim)s; border-style:dashed }
        QPushButton:focus { border:3px solid %(focus)s; padding:%(vpad)spx 11px }
        QPushButton#flat { background:transparent; border-color:transparent }
        QPushButton#flat:hover { border-color:%(line)s }
        QPushButton#flat:checked { background:%(tint)s; border-color:%(accent)s; color:%(accent)s }
        QPushButton#flat:focus { border-color:%(focus)s }
        QPushButton#primary { background:%(accent)s; border-color:%(accent)s; color:%(on)s }
        QPushButton#primary:hover { border-color:%(ink)s }
        QPushButton#primary:focus { border-color:%(focus)s }
        QPushButton#tab { background:transparent; border:2px solid %(line)s; border-bottom:none;
                          border-top-left-radius:9px; border-top-right-radius:9px;
                          border-bottom-left-radius:0; border-bottom-right-radius:0;
                          color:%(dim)s; padding:8px 14px }
        QPushButton#tab:hover { color:%(ink)s; background:%(tint)s }
        QPushButton#tab:checked { background:%(panel)s; color:%(ink)s; border-top:5px solid %(accent)s;
                                  padding-top:5px }
        QPushButton#tab:focus { min-height:20px; border:3px solid %(focus)s; border-bottom:none; padding:7px 13px }

        QLineEdit, QComboBox, QSpinBox, QKeySequenceEdit, QPlainTextEdit {
            background:%(panel)s; border:2px solid %(line)s; border-radius:3px;
            padding:%(vpad)spx 8px; min-height:20px }
        QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus, QKeySequenceEdit:focus {
            border:3px solid %(focus)s; padding:%(vpad)spx 7px }
        QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled { color:%(dim)s; border-style:dashed }
        QKeySequenceEdit QLineEdit { border:none; padding:0; background:transparent }
        QKeySequenceEdit QLineEdit:focus { border:none; padding:0 }
        QPlainTextEdit { font-family:%(mono)s; font-size:13px }
        QComboBox::drop-down { border:none; width:24px }
        QComboBox::down-arrow { image:url("%(down)s"); width:14px; height:14px }
        QSpinBox::up-button, QSpinBox::down-button { border:none; background:transparent; width:20px }
        QSpinBox::up-arrow { image:url("%(up)s"); width:12px; height:12px }
        QSpinBox::down-arrow { image:url("%(down)s"); width:12px; height:12px }
        QCheckBox::indicator { width:18px; height:18px; border:2px solid %(dim)s; border-radius:3px;
                               background:%(panel)s }
        QCheckBox::indicator:checked { background:%(accent)s; border-color:%(accent)s; image:url("%(check)s") }
        QCheckBox::indicator:disabled { border-style:dashed; border-color:%(line)s }
        QCheckBox::indicator:checked:disabled { background:%(line)s }
        QComboBox QAbstractItemView { background:%(panel)s; border:2px solid %(line)s; outline:none;
            selection-background-color:%(accent)s; selection-color:%(on)s }
        QSpinBox { padding-right:2px }
        QCheckBox { spacing:8px; background:transparent; padding:3px; border:2px solid transparent; border-radius:3px }
        QCheckBox:focus { border:2px solid %(focus)s }

        QListWidget { background:%(panel)s; border:2px solid %(line)s; border-radius:3px; outline:none }
        QListWidget:focus { border:2px solid %(focus)s }
        QListWidget::item { padding:8px 10px; border-bottom:1px dotted %(line)s }
        QListWidget::item:selected { background:%(tint)s; color:%(ink)s }
        QListWidget#shelf { background:transparent; border:none }
        QListWidget#categories { background:transparent; border:none }
        QScrollArea { background:transparent; border:none }
        QScrollArea > QWidget > QWidget { background:transparent }
        QScrollBar:vertical { width:12px; background:transparent; margin:0 }
        QScrollBar:horizontal { height:12px; background:transparent; margin:0 }
        QScrollBar::handle { background:%(line)s; border-radius:4px; min-height:36px; min-width:36px; margin:2px }
        QScrollBar::handle:hover { background:%(accent)s }
        QScrollBar::add-line, QScrollBar::sub-line { height:0; width:0 }
        QScrollBar::add-page, QScrollBar::sub-page { background:transparent }

        #setting { border:none; border-bottom:1px dashed %(line)s }
        QStatusBar { background:%(bg)s; color:%(dim)s; font-family:%(mono)s; font-size:12px; font-weight:bold }
        QStatusBar QLabel { color:%(dim)s }
        QToolTip { color:%(paper_ink)s; background:%(paper)s; border:2px solid %(red)s; padding:5px }
        QMenu { background:%(paper)s; color:%(paper_ink)s; border:2px solid %(paper_ink)s; padding:5px }
        QMenu::item { background:transparent; padding:7px 22px; font-weight:bold }
        QMenu::item:selected { background:%(seal)s; color:#ffffff }
        QMenu::separator { height:2px; background:%(red)s; margin:4px 10px }

        #letter, #letter QLabel, #letter QCheckBox { color:%(paper_ink)s }
        #letter QLabel#kicker { font-family:%(mono)s; font-size:12px; font-weight:bold; color:%(red)s }
        #letter QLabel#hint { color:%(paper_dim)s; font-family:%(mono)s; font-size:13px; font-weight:bold }
        #letter QPushButton { background:transparent; border:2px solid %(paper_ink)s; color:%(paper_ink)s }
        #letter QPushButton:hover { background:#1f1c1814 }
        #letter QPushButton:checked { background:%(paper_ink)s; color:%(paper)s }
        #letter QPushButton:focus { border:3px solid %(paper_focus)s }
        #letter QPushButton#primary { background:%(seal)s; border-color:%(seal)s; color:#ffffff;
            font-family:%(display)s; font-size:18px; font-weight:normal; padding:6px 24px }
        #letter QPushButton#primary:hover { border-color:%(paper_ink)s }
        #letter QPushButton#primary:focus { border:3px solid %(paper_focus)s; padding:6px 23px }
        #letter QPushButton#primary:disabled { background:%(paper_dim)s; border-color:%(paper_dim)s; color:#ffffff }
        """ % values
