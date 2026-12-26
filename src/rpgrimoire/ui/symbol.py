"""The corner symbol: the user's symbol.png and the glitch applied to it.

The picture is never redrawn: a flat background is made transparent, empty
borders are trimmed and it is only ever reduced, keeping its proportions and
colours. Anything wrong with the file means the built-in grimoire stays.
"""
import os
import random
import re
import stat
from bisect import bisect_right

from PySide6.QtCore import Qt, QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QImage, QImageReader

from .. import config

NAME = 'symbol.png'
MAX_BYTES = 8 << 20
MAX_SIDE = 4096
MAX_PIXELS = 16_000_000
WORK_SIDE = 1024        # the background is searched at most at this size
KEEP_SIDE = 512         # and this is all the screen could ever need
FLAT_TOLERANCE = 18     # per channel: exported "flat" colours carry some noise
_DIM = bytes(v * 3 // 4 for v in range(256))


def path():
    return config.CONFIG_DIR / NAME


def _read(file):
    """The file's bytes. O_NONBLOCK: a pipe with this name must not hang us."""
    handle = os.open(file, os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(handle, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('not a regular file')
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f'larger than {MAX_BYTES >> 20} MB')
    return data


def _decode(data):
    if not data.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('not a PNG file')
    raw = QByteArray(data)
    buffer = QBuffer(raw)
    buffer.open(QIODevice.ReadOnly)
    reader = QImageReader(buffer, b'png')
    size = reader.size()        # from the header, before any pixel is decoded
    if not size.isValid():
        raise ValueError('damaged PNG header')
    if max(size.width(), size.height()) > MAX_SIDE or size.width() * size.height() > MAX_PIXELS:
        raise ValueError(f'{size.width()}x{size.height()} pixels; the limit is '
                         f'{MAX_SIDE} per side and {MAX_PIXELS // 1_000_000} million in all')
    image = reader.read()
    if image.isNull():
        raise ValueError('damaged PNG: ' + reader.errorString())
    return image


def _image(pixels, width, height, layout):
    """An image owning a copy of 32-bit `pixels`."""
    # QImage only borrows the buffer: it must stay alive until copy() is done.
    raw = bytes(pixels)
    return QImage(raw, width, height, width * 4, layout).copy()


def _reduce(image, side):
    if max(image.width(), image.height()) <= side:
        return image
    return image.scaled(side, side, Qt.KeepAspectRatio, Qt.SmoothTransformation)


def _flat_colour(data, width, height):
    """(b, g, r) of an opaque, single-colour outer border, or None."""
    row = width * 4
    edge = [data[i:i + 4] for i in range(0, row, 4)]
    edge += [data[i:i + 4] for i in range((height - 1) * row, height * row, 4)]
    for y in range(1, height - 1):
        edge += (data[y * row:y * row + 4], data[(y + 1) * row - 4:(y + 1) * row])
    if any(p[3] < 250 for p in edge):
        return None
    colour = tuple(sorted(p[c] for p in edge)[len(edge) // 2] for c in range(3))
    near = sum(all(abs(p[c] - colour[c]) <= FLAT_TOLERANCE for c in range(3)) for p in edge)
    return colour if near >= .95 * len(edge) else None


def _clear_background(data, width, height, colour):
    """Make the background transparent, only where it connects to the border.

    The same colour enclosed by the drawing belongs to the drawing. Works on
    horizontal runs, so even a large picture takes a fraction of a second.
    """
    tables = [bytes(abs(v - colour[c]) <= FLAT_TOLERANCE for v in range(256)) for c in range(3)]
    row = width * 4
    runs = []
    for y in range(height):
        line = data[y * row:(y + 1) * row]
        both = -1
        for c in range(3):
            both &= int.from_bytes(line[c::4].translate(tables[c]), 'little')
        runs.append([m.span() for m in re.finditer(rb'\x01+', both.to_bytes(width, 'little'))])
    ends = [[end for _, end in line] for line in runs]
    todo = [(y, i) for y, line in enumerate(runs) for i, (a, b) in enumerate(line)
            if y in (0, height - 1) or a == 0 or b == width]
    seen = set(todo)
    while todo:
        y, i = todo.pop()
        a, b = runs[y][i]
        data[y * row + a * 4:y * row + b * 4] = bytes((b - a) * 4)
        for other in (y - 1, y + 1):
            if 0 <= other < height:
                j = bisect_right(ends[other], a)
                while j < len(runs[other]) and runs[other][j][0] < b:
                    if (other, j) not in seen:
                        seen.add((other, j))
                        todo.append((other, j))
                    j += 1


def _content(data, width, height):
    """Bounding box of what is visibly there, or None."""
    visible = bytes(v > 8 for v in range(256))
    row = width * 4
    left, right, rows = width, 0, []
    for y in range(height):
        alpha = data[y * row + 3:(y + 1) * row:4].translate(visible)
        first = alpha.find(1)
        if first >= 0:
            rows.append(y)
            left, right = min(left, first), max(right, alpha.rfind(1) + 1)
    return (left, rows[0], right - left, rows[-1] + 1 - rows[0]) if rows else None


def prepare(image):
    """Trim, drop a flat background and reduce; None when nothing is left."""
    image = _reduce(image.convertToFormat(QImage.Format_ARGB32), WORK_SIDE)
    image = image.convertToFormat(QImage.Format_ARGB32)
    width, height = image.width(), image.height()
    data = bytearray(image.constBits())
    colour = _flat_colour(data, width, height)
    if colour:
        _clear_background(data, width, height, colour)
    box = _content(data, width, height)
    if not box:
        return None
    image = _image(data, width, height, QImage.Format_ARGB32).copy(*box)
    return _reduce(image, KEEP_SIDE)


def load(file=None):
    """The user's symbol ready to draw, or None for the built-in grimoire."""
    file = file or path()
    try:
        image = prepare(_decode(_read(file)))
        if image is None:
            raise ValueError('nothing visible is left after trimming the background')
        # A sliver (a 4096x1 line) would reduce to nothing on screen.
        if not .125 <= image.width() / image.height() <= 8:
            raise ValueError('too long and thin (the limit is 8:1)')
        return image
    except FileNotFoundError:
        return None
    except Exception as exc:        # a bad picture must never stop the launcher
        config.warn(file, f'symbol not used, keeping the grimoire: {exc}')
        return None


def _shifted(line, shift):
    """A row of one channel moved sideways by `shift` pixels, zero filled."""
    if shift > 0:
        return bytes(shift) + line[:-shift]
    return line[-shift:] + bytes(-shift) if shift else line


def glitch(clean, seed, margin, pixel=1):
    """A broken-signal version of `clean` (premultiplied), stable per seed.

    Red and blue drift apart, horizontal slices slip and scan lines roll. No
    pixel is brightened and nothing moves further than `margin`, so the symbol
    stays readable and never flashes.
    """
    width, height = clean.width(), clean.height()
    row = width * 4
    rng = random.Random(seed)
    # The mood holds for about half a second; most of the time it is mild.
    mood = random.Random(seed // 5 * 7919).random()
    level = 0 if mood < .6 else 1 if mood < .9 else 2
    unit = max(1.0, height / 36)
    limit = max(1, int(margin))
    split = max(1, min(limit // 2 or 1, round(unit * (.7, 1.4, 2.4)[level])))
    red = rng.choice((-1, 1)) * max(1, split - rng.randrange(2))
    blue = -red if rng.random() < .8 else red // 2
    source = bytes(clean.constBits())
    out = bytearray(source)
    for y in range(height):
        a, b = y * row, (y + 1) * row
        line = source[a:b]
        alpha = line[3::4]
        if not any(alpha):
            continue
        r, bl = _shifted(line[2::4], red), _shifted(line[0::4], blue)
        out[a + 2:b:4], out[a:b:4] = r, bl
        # OR is never below either alpha, so colours stay validly premultiplied.
        union = (int.from_bytes(alpha, 'little') | int.from_bytes(_shifted(alpha, red), 'little')
                 | int.from_bytes(_shifted(alpha, blue), 'little'))
        out[a + 3:b:4] = union.to_bytes(width, 'little')
    slips = {}      # row -> shift; overlapping slices replace, never add up
    most = max(1, min(limit - abs(red), round(unit * (1.5, 3, 5)[level])))
    for _ in range(rng.randrange(*((1, 3), (2, 4), (3, 5))[level])):
        tall = max(1, round(unit * rng.uniform(1, 2 + level)))
        top = rng.randrange(max(1, height - tall))
        shift = rng.choice((-1, 1)) * rng.randint(1, most) * 4
        slips.update((y, shift) for y in range(top, min(height, top + tall)))
    for y, shift in slips.items():
        a, b = y * row, (y + 1) * row
        line = bytes(out[a:b])
        out[a:b] = bytes(shift) + line[:-shift] if shift > 0 else line[-shift:] + bytes(-shift)
    thick = max(1, round(pixel))
    for y in range(height):
        if (y + seed // 2 * thick) // thick % 3 == 0:
            out[y * row:(y + 1) * row] = out[y * row:(y + 1) * row].translate(_DIM)
    return _image(out, width, height, QImage.Format_ARGB32_Premultiplied)
