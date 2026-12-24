"""Pictures for the Qt Quick library, rendered with QImage only.

QML asks for `image://lumen/<kind>/<width>x<height>/<key>`, always in device
pixels, so covers are shown 1:1 and are never resampled a second time:

* `art`     the whole cover, crisp (nearest, or "sharp bilinear" between
            whole multiples) for pixel art and smooth for large images;
* `tile`    the whole cover inside a grid cell, over its own blurred colours;
* `ambient` a heavily blurred, darkened copy used as the window background.

A game without a usable cover gets a drawn "signal" card instead. Nothing here
writes to disk or changes the library.
"""
import base64
import json
import os
import random
import re
import zlib
from pathlib import Path

from PySide6.QtCore import Qt, QRectF, QPointF, QSize
from PySide6.QtGui import (QImage, QImageReader, QPainter, QColor, QFont, QFontDatabase,
    QLinearGradient, QPainterPath, QPen)
from PySide6.QtQuick import QQuickImageProvider

from .. import covers

# Longest side up to which a cover is treated as pixel art (RPG Maker title
# screens are 320x240 to 816x624).
PIXEL_ART_LIMIT = 960
CARD_SIZE = (640, 480)
MAX_PIXELS = 40_000_000
_probes = {}


def probe(path, folder_name):
    """(width, height, mtime) of a real cover, or None.

    The plain gradient written by covers.extract() when a game has no title
    image counts as "no cover". The file itself is left alone.
    """
    if not path or path == '-':
        return None
    try:
        stat = os.stat(path)
    except (OSError, ValueError):
        return None
    token = (path, stat.st_mtime_ns, stat.st_size)
    if token not in _probes:
        try:
            size = QImageReader(path).size()
        except UnicodeError:
            return None
        result = None
        if size.isValid() and 0 < size.width() * size.height() <= MAX_PIXELS:
            result = (size.width(), size.height(), stat.st_mtime_ns)
            if (size.width(), size.height()) == (180, 240) and _is_placeholder(path, folder_name):
                result = None
        _probes[token] = result
    return _probes[token]


def _is_placeholder(path, folder_name):
    try:
        if Path(path).read_bytes() == covers.placeholder(folder_name):
            return True
    except (OSError, ValueError, zlib.error):
        return False
    # A renamed folder changes the colours: accept any vertical-only gradient.
    image = QImage(path)
    return not image.isNull() and all(
        len({image.pixel(x, y) for x in range(0, image.width(), 7)}) == 1
        for y in range(0, image.height(), 11))


def key(path, mtime, title, engine):
    """URL-safe description of a picture; mtime defeats Qt's pixmap cache."""
    raw = json.dumps([path, mtime, title, engine]).encode('ascii')
    return base64.urlsafe_b64encode(raw).decode('ascii')


def scaled(image, width, height):
    """Resize keeping pixel art crisp at any factor."""
    if width >= image.width() and max(image.width(), image.height()) <= PIXEL_ART_LIMIT:
        # Nearest to the next whole multiple, then a slight smooth reduction:
        # pixels stay the same size and only their edges are blended.
        factor = -(-width // image.width())
        image = image.scaled(image.width() * factor, image.height() * factor,
                             Qt.IgnoreAspectRatio, Qt.FastTransformation)
    if image.width() == width and image.height() == height:
        return image
    return image.scaled(width, height, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


def blurred(image, width, height, target_luma):
    """Cheap wide blur (shrink, then double repeatedly) with a brightness cap."""
    small = image.scaled(48, 36, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    small = small.scaled(16, 12, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    total = 0
    for y in range(small.height()):
        for x in range(small.width()):
            color = small.pixelColor(x, y)
            total += .2126 * color.red() + .7152 * color.green() + .0722 * color.blue()
    mean = total / (small.width() * small.height())
    for factor in (2, 4, 8, 16):
        small = small.scaled(16 * factor, 12 * factor, Qt.IgnoreAspectRatio,
                             Qt.SmoothTransformation)
    result = small.scaled(width, height, Qt.IgnoreAspectRatio,
                          Qt.SmoothTransformation).convertToFormat(QImage.Format_RGB32)
    shade = QColor(9, 8, 17)
    shade.setAlphaF(max(.28, min(.9, 1 - target_luma / max(mean, 1))))
    painter = QPainter(result)
    painter.fillRect(result.rect(), shade)
    painter.end()
    return result


def initials(title):
    words = [w for w in re.split(r'[\W_]+', title) if w]
    if not words:
        return '?'
    if not words[0].isascii():
        return words[0][:2]
    skip = {'the', 'of', 'a', 'an', 'and', 'to'}
    useful = [w for w in words if w.lower() not in skip] or words
    return ''.join(w[0] for w in useful[:2]).upper()


class Art(QQuickImageProvider):
    def __init__(self, font_path):
        super().__init__(QQuickImageProvider.Image)
        font = QFontDatabase.addApplicationFont(str(font_path))
        families = QFontDatabase.applicationFontFamilies(font)
        self.family = families[0] if families else 'DejaVu Sans'
        self.sources = {}

    def source(self, path):
        if path not in self.sources:
            image = QImage()
            if path:
                reader = QImageReader(path)
                size = reader.size()
                if size.isValid() and size.width() * size.height() <= MAX_PIXELS:
                    image = reader.read()
            if not image.isNull():
                # Transparent covers sit on the window colour.
                flat = QImage(image.size(), QImage.Format_RGB32)
                flat.fill(QColor(14, 11, 26))
                painter = QPainter(flat)
                painter.drawImage(0, 0, image)
                painter.end()
                image = flat
            self.sources[path] = image
            # Keep the decoded originals within 64 MB.
            while len(self.sources) > 1 and sum(i.sizeInBytes() for i in self.sources.values()) > 64 << 20:
                self.sources.pop(next(iter(self.sources)))
        return self.sources.get(path, QImage())

    def card(self, width, height, title, caption=False):
        """Drawn stand-in: poles, sagging wires and initials, stable per title.

        The grid has no text under its covers, so there the card names itself.
        """
        rng = random.Random(zlib.crc32(title.encode('utf-8', 'surrogatepass')))
        image = QImage(width, height, QImage.Format_RGB32)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        hue = rng.randrange(225, 325)
        sky = QLinearGradient(0, 0, 0, height)
        sky.setColorAt(0, QColor.fromHsv(hue, 170, 34))
        sky.setColorAt(.72, QColor.fromHsv((hue + 18) % 360, 135, 92))
        sky.setColorAt(1, QColor.fromHsv(hue, 160, 30))
        painter.fillRect(image.rect(), sky)
        painter.scale(width / 320, height / 240)
        ink = QColor(10, 8, 20)
        left = rng.random() < .5
        pole = rng.randrange(34, 70) if left else rng.randrange(250, 286)
        top = rng.randrange(22, 62)
        painter.setPen(QPen(QColor(10, 8, 20, 215), 1))
        painter.setBrush(Qt.NoBrush)
        for i in range(7):
            y = top + 6 + i * 7
            for end in (-10, 330):
                path = QPainterPath(QPointF(pole + (i - 3) * 3, y))
                path.quadTo((pole + end) / 2, y + rng.randrange(40, 105),
                            end, rng.randrange(10, 150))
                painter.drawPath(path)
        painter.fillRect(QRectF(pole - 3, top, 6, 240), ink)
        for i in range(3):
            painter.fillRect(QRectF(pole - 19, top + 6 + i * 14, 38, 3), ink)
        painter.fillRect(QRectF(pole - 1, top - 3, 2, 2), QColor('#ff6b85'))
        x = 0
        while x < 320:
            w, h = rng.randrange(14, 38), rng.randrange(14, 46)
            painter.fillRect(QRectF(x, 240 - h, w + 1, h), ink)
            if rng.random() < .6:
                painter.fillRect(QRectF(x + 4, 240 - h + 5, 2, 3), QColor('#d59ab8'))
            x += w
        text = initials(title)
        font = QFont(self.family)
        font.setPixelSize(80 if len(text) > 2 else 112 if text.isascii() else 88)
        painter.setFont(font)
        box = QRectF(0, 16 if caption else 40, 320, 140)
        painter.setPen(QColor(10, 8, 20, 200))
        painter.drawText(box.translated(4, 4), Qt.AlignCenter, text)
        painter.setPen(QColor('#e6d9ff'))
        painter.drawText(box, Qt.AlignCenter, text)
        if caption:
            font.setPixelSize(30)
            painter.setFont(font)
            area = QRectF(16, 150, 288, 76)
            flags = Qt.AlignHCenter | Qt.AlignVCenter | Qt.TextWrapAnywhere
            if title.isascii():
                flags = Qt.AlignHCenter | Qt.AlignVCenter | Qt.TextWordWrap
            shown = title
            while len(shown) > 4:
                need = painter.fontMetrics().boundingRect(area.toRect(), flags, shown)
                if need.height() <= area.height() and need.width() <= area.width():
                    break
                shown = shown.rstrip('…')[:-2].rstrip() + '…'
            painter.fillRect(QRectF(0, 148, 320, 80), QColor(10, 8, 20, 150))
            painter.setPen(QColor('#f4f1ff'))
            painter.drawText(area, flags, shown)
        painter.end()
        return image

    def requestImage(self, ident, size, requested):
        try:
            kind, shape, token = ident.split('/', 2)
            width, height = (max(1, min(4096, int(v))) for v in shape.split('x'))
            path, _, title, _ = json.loads(base64.urlsafe_b64decode(token))
            result = self.render(kind, width, height, path, title)
        except (ValueError, TypeError, OSError, OverflowError):
            result = QImage(1, 1, QImage.Format_RGB32)
            result.fill(QColor(14, 11, 26))
        if isinstance(size, QSize):
            size.setWidth(result.width())
            size.setHeight(result.height())
        return result

    def render(self, kind, width, height, path, title):
        source = self.source(path)
        if kind == 'ambient':
            if source.isNull():
                source = self.card(*CARD_SIZE, title)
            return blurred(source, width, height, 54)
        if kind == 'art':
            if source.isNull():
                return self.card(width, height, title)
            return scaled(source, width, height)
        if source.isNull():
            return self.card(width, height, title, caption=True)
        ratio = min(width / source.width(), height / source.height())
        fit_w, fit_h = max(1, round(source.width() * ratio)), max(1, round(source.height() * ratio))
        if width - fit_w <= 1 and height - fit_h <= 1:
            return scaled(source, width, height)
        result = blurred(source, width, height, 46)
        painter = QPainter(result)
        painter.drawImage((width - fit_w) // 2, (height - fit_h) // 2,
                          scaled(source, fit_w, fit_h))
        painter.end()
        return result
