"""Painting primitives of the stockbook: perforated stamps, postmarks and airmail edges."""

from functools import lru_cache
from math import pi, sin
import time
from zlib import crc32

from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

from .widgets import font

SHORT = {'rm2k': 'RM 2000', 'rm2k3': 'RM 2003', 'rmxp': 'RM XP', 'rmvx': 'RM VX',
         'rmvxace': 'VX ACE', 'rmmv': 'RM MV', 'rmmz': 'RM MZ'}
# Engraving colours of the definitive stamps printed for games without art.
INKS = ('#24508f', '#8f2f24', '#215e45', '#5b3a8c', '#7a5210', '#135b68', '#80264f')
MARGIN, FOOT = 8, 15


@lru_cache(maxsize=256)
def perforated(width, height):
    """Outline of a stamp with round bites along the four edges."""
    path = QPainterPath()
    path.addRect(0, 0, width, height)
    holes = QPainterPath()
    holes.setFillRule(Qt.WindingFill)
    radius = 3.2
    for length, horizontal in ((width, True), (height, False)):
        count = max(3, round(length / 11))
        for i in range(count + 1):
            at = i * length / count
            for edge in (0, height if horizontal else width):
                center = QPointF(at, edge) if horizontal else QPointF(edge, at)
                holes.addEllipse(center, radius, radius)
    return path.subtracted(holes)


@lru_cache(maxsize=96)
def blank(width, height, paper, ratio):
    """The cut and shadowed paper of a stamp, rendered once per size: tracing
    the perforations on every frame is the costly part of scrolling."""
    pix = QPixmap(round((width + 10) * ratio), round((height + 11) * ratio))
    pix.setDevicePixelRatio(ratio)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(4, 4)
    outline = perforated(width, height)
    p.fillPath(outline.translated(2, 3), QColor(0, 0, 0, 80))
    p.fillPath(outline, QColor(paper))
    p.strokePath(outline, QPen(QColor(60, 45, 25, 130), 1))
    p.end()
    return pix


def stamp_size(pix, box_w, box_h, scale=1.0):
    """Outer size of the stamp printed for `pix` inside an art box."""
    w, h = box_w, box_h
    if pix is not None and not pix.isNull():
        ratio = pix.devicePixelRatio() or 1
        k = min(box_w / (pix.width() / ratio), box_h / (pix.height() / ratio), 1.0)
        w, h = pix.width() / ratio * k, pix.height() / ratio * k
    return int(w) + 2 * MARGIN, int(h) + 2 * MARGIN + FOOT


def engraving(p, rect, game, theme):
    """A definitive issue: guilloche lines behind the first character of the title."""
    seed = crc32((game.title + game.engine).encode('utf-8', 'surrogateescape'))
    ink = QColor(INKS[seed % len(INKS)])
    if theme.name == 'contrast':
        ink = QColor('#000000')
    p.save()
    p.setClipRect(rect)
    p.fillRect(rect, ink)
    pen = QColor('#f7efd9')
    pen.setAlpha(62)
    p.setPen(QPen(pen, 1))
    p.setBrush(Qt.NoBrush)
    waves = 3 + seed % 4
    amp = rect.height() / 14
    step = max(7.0, rect.height() / 17)
    y = rect.top() - amp
    row = 0
    while y < rect.bottom() + amp:
        points = QPolygonF([
            QPointF(rect.left() + i * rect.width() / 48,
                    y + amp * sin(i / 48 * waves * 2 * pi + row * .7)) for i in range(49)])
        p.drawPolyline(points)
        y += step
        row += 1
    center = rect.center()
    radius = min(rect.width(), rect.height()) * .34
    p.setPen(Qt.NoPen)
    p.setBrush(QColor('#f7efd9'))
    p.drawEllipse(center, radius, radius)
    p.setPen(QPen(ink, 1.5))
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(center, radius - 4, radius - 4)
    p.setFont(font('display', radius * 1.05))
    p.setPen(ink)
    first = next((c for c in game.title if c.isalnum()), '?')
    p.drawText(QRectF(center.x() - radius, center.y() - radius, radius * 2, radius * 2),
               Qt.AlignCenter, first.upper())
    p.restore()


def postmark(p, center, radius, stamp, color='#1c1814', scale=1.0):
    """Circular date cancel with its wavy killer lines."""
    p.save()
    p.translate(center)
    p.rotate(-13)
    p.scale(scale, scale)
    halo = QColor('#fbf4e2')
    halo.setAlpha(170)
    p.setPen(Qt.NoPen)
    p.setBrush(halo)
    p.drawEllipse(QPointF(), radius, radius)
    ink = QColor(color)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(ink, 1.8))
    p.drawEllipse(QPointF(), radius, radius)
    p.setPen(QPen(ink, 1))
    p.drawEllipse(QPointF(), radius * .72, radius * .72)
    for k in (-1, 0, 1):
        points = QPolygonF([QPointF(radius + i * 3, k * radius * .42 + 2.2 * sin(i * .9))
                            for i in range(int(radius / 2.2))])
        p.drawPolyline(points)
    when = time.localtime(stamp)
    p.setPen(ink)
    p.setFont(font('mono', radius * .46, True))
    p.drawText(QRectF(-radius, -radius * .6, radius * 2, radius * .7), Qt.AlignCenter,
               time.strftime('%d.%m', when))
    p.drawText(QRectF(-radius, radius * -.02, radius * 2, radius * .6), Qt.AlignCenter,
               time.strftime('%Y', when))
    p.restore()


def seal(p, center, radius, color):
    """The vermilion seal that marks a favorite."""
    p.save()
    p.setPen(QPen(QColor('#fbf4e2'), 2))
    p.setBrush(QColor(color))
    p.drawEllipse(center, radius, radius)
    p.setPen(QColor('#ffffff'))
    p.setFont(font('text', radius * 1.3, True))
    p.drawText(QRectF(center.x() - radius, center.y() - radius - 1, radius * 2, radius * 2),
               Qt.AlignCenter, '★')
    p.restore()


def stamp(p, x, y, size, pix, game, theme, mark=1.0):
    """Paint a whole stamp with its top-left corner at (x, y).

    `pix` is None while loading, null when the game has no art. `mark` scales
    the postmark, which is animated on the letter.
    """
    width, height = size
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(x, y)
    p.drawPixmap(-4, -4, blank(width, height, theme.paper, p.device().devicePixelRatioF()))
    art = QRectF(MARGIN, MARGIN, width - 2 * MARGIN, height - 2 * MARGIN - FOOT)
    if pix is None:
        p.fillRect(art, QColor('#d8cdb2'))
        p.setPen(QColor('#3b3328'))
        p.setFont(font('mono', 18, True))
        p.drawText(art, Qt.AlignCenter, '· · ·')
    elif pix.isNull():
        engraving(p, art, game, theme)
    else:
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        p.drawPixmap(art, pix, QRectF(pix.rect()))
    p.setPen(QPen(QColor(theme.paper_ink), 1))
    p.setBrush(Qt.NoBrush)
    p.drawRect(art)
    foot = QRectF(MARGIN, art.bottom() + 1, art.width(), FOOT + 2)
    p.setFont(font('mono', 11, True))
    p.setPen(QColor(theme.paper_ink))
    count = f'×{game.play_count}'
    space = foot.width() - p.fontMetrics().horizontalAdvance(count) - 4
    p.drawText(foot, Qt.AlignLeft | Qt.AlignVCenter,
               p.fontMetrics().elidedText(SHORT.get(game.engine, '???'), Qt.ElideRight, int(space)))
    p.drawText(foot, Qt.AlignRight | Qt.AlignVCenter, count)
    radius = max(17, min(29, width * .15))
    if game.last_played and width > 70:
        postmark(p, QPointF(width - radius * 1.25, radius * .8), radius, game.last_played, scale=mark)
    if game.favorite:
        seal(p, QPointF(MARGIN + 5, MARGIN + 5), 11 if width > 90 else 8, theme.red)
    p.restore()


def airmail(p, rect, theme, width=9, phase=0.0):
    """The red and blue diagonal edge of an airmail envelope."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    ring = QPainterPath()
    ring.addRect(QRectF(rect))
    inner = QPainterPath()
    inner.addRect(QRectF(rect).adjusted(width, width, -width, -width))
    p.setClipPath(ring.subtracted(inner))
    p.fillRect(rect, QColor(theme.paper))
    period = 44.0
    height = rect.height()
    x = rect.left() - height - period + phase % period
    p.setPen(Qt.NoPen)
    while x < rect.right() + period:
        for offset, color in ((0, theme.red), (period / 2, theme.blue)):
            left = x + offset
            p.setBrush(QColor(color))
            p.drawPolygon(QPolygonF([
                QPointF(left, rect.bottom() + 1), QPointF(left + 12, rect.bottom() + 1),
                QPointF(left + 12 + height, rect.top()), QPointF(left + height, rect.top())]))
        x += period
    p.restore()
