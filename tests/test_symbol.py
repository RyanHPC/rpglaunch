"""symbol.png: loading, trimming and the glitch. Every picture is made here."""
import tests  # noqa: F401  puts src/ on the path
import os
import struct
import tempfile
import time
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

from rpgrimoire import config

try:
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRect
    from PySide6.QtGui import QColor, QImage, QPainter
    from rpgrimoire.ui import symbol
except ImportError as exc:      # pragma: no cover
    symbol, missing = None, str(exc)
else:
    missing = ''


def encode(image):
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.WriteOnly)
    image.save(buffer, 'PNG')
    return bytes(data)


def canvas(width, height, colour):
    image = QImage(width, height, QImage.Format_ARGB32)
    image.fill(QColor(colour) if colour else QColor(0, 0, 0, 0))
    return image


def drawing(background='#ffffff', size=(200, 160)):
    """A teal frame holding a patch of the background colour, plus a red dot."""
    image = canvas(*size, background)
    painter = QPainter(image)
    painter.fillRect(40, 30, 100, 80, QColor('#12a594'))
    painter.fillRect(60, 50, 60, 40, QColor(background or '#ffffff'))
    painter.fillRect(150, 100, 20, 20, QColor('#e5484d'))
    painter.end()
    return image


def picture():
    return encode(drawing())


def pixels(image):
    """A copy of the pixels; the image stays referenced while it is taken."""
    return bytes(image.constBits())


def huge_header(width=60000, height=60000):
    """A few bytes claiming to be an enormous picture."""
    def chunk(name, body):
        return struct.pack('>I', len(body)) + name + body + struct.pack('>I', zlib.crc32(name + body))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(b'\0' * 64)) + chunk(b'IEND', b''))


@unittest.skipIf(symbol is None, missing)
class LoadTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for patcher in (patch.object(config, 'CONFIG_DIR', self.folder),
                        patch.object(config, 'PROBLEMS', []), patch('warnings.warn')):
            patcher.start()
            self.addCleanup(patcher.stop)

    def load(self, data):
        (self.folder / 'symbol.png').write_bytes(data)
        return symbol.load()

    def rejected(self, data, reason):
        self.assertIsNone(self.load(data))
        self.assertIn(reason, config.PROBLEMS[-1])

    def test_absent_is_silent(self):
        self.assertIsNone(symbol.load())
        self.assertEqual(config.PROBLEMS, [])

    def test_trim_background_and_colours(self):
        image = self.load(picture())
        # Cropped to the two shapes, nothing scaled.
        self.assertEqual((image.width(), image.height()), (130, 90))
        self.assertEqual(image.pixelColor(0, 0).name(), '#12a594')
        self.assertEqual(image.pixelColor(129, 89).name(), '#e5484d')
        self.assertEqual(image.pixelColor(129, 0).alpha(), 0)
        # White enclosed by the drawing is part of it.
        self.assertEqual(image.pixelColor(50, 40).name(), '#ffffff')
        self.assertEqual(image.pixelColor(50, 40).alpha(), 255)

    def test_transparent_picture_is_only_trimmed(self):
        image = self.load(encode(drawing(None)))
        self.assertEqual((image.width(), image.height()), (130, 90))
        self.assertEqual(image.pixelColor(0, 0).name(), '#12a594')

    def test_busy_background_is_kept(self):
        source = canvas(64, 48, '#ffffff')
        painter = QPainter(source)
        for y in range(0, 48, 4):
            painter.fillRect(0, y, 64, 2, QColor('#203060'))
        painter.end()
        image = self.load(encode(source))
        self.assertEqual(image, source)

    def test_noisy_flat_background(self):
        source = drawing('#f4f4f4')
        for x in range(0, 200, 3):
            source.setPixelColor(x, 0, QColor('#eeeeee'))
            source.setPixelColor(x, 5, QColor('#fbfbfb'))
        image = self.load(encode(source))
        self.assertEqual((image.width(), image.height()), (130, 90))

    def test_reduced_keeping_proportion(self):
        started = time.perf_counter()
        image = self.load(encode(drawing(size=(200, 160)).scaled(4000, 3200)))
        self.assertLess(time.perf_counter() - started, 8)
        self.assertEqual(max(image.width(), image.height()), symbol.KEEP_SIDE)
        self.assertAlmostEqual(image.width() / image.height(), 130 / 90, delta=.02)

    def test_corrupted(self):
        good = picture()
        self.rejected(b'', 'not a PNG')
        self.rejected(b'GIF89a whatever', 'not a PNG')
        self.rejected(good[:8] + b'garbage' * 20, 'damaged')
        self.rejected(good[:len(good) // 2], 'damaged')

    def test_gigantic(self):
        self.rejected(huge_header(), 'limit')
        self.rejected(huge_header(5000, 10), 'limit')
        self.rejected(huge_header(4096, 4096), 'limit')
        self.rejected(picture() + bytes(symbol.MAX_BYTES), 'larger than')

    def test_nothing_to_show(self):
        self.rejected(encode(canvas(40, 40, '#ffffff')), 'nothing visible')
        self.rejected(encode(canvas(40, 40, None)), 'nothing visible')
        line = canvas(400, 400, '#ffffff')
        painter = QPainter(line)
        painter.fillRect(0, 200, 400, 2, QColor('#000000'))
        painter.end()
        self.rejected(encode(line), 'thin')

    def test_not_a_file(self):
        target = self.folder / 'symbol.png'
        target.mkdir()
        self.assertIsNone(symbol.load())
        target.rmdir()
        os.mkfifo(target)           # opening it must not wait for a writer
        self.assertIsNone(symbol.load())
        target.unlink()
        target.symlink_to('/dev/zero')
        self.assertIsNone(symbol.load())
        self.assertEqual(len(config.PROBLEMS), 3)


@unittest.skipIf(symbol is None, missing)
class GlitchTests(unittest.TestCase):
    def setUp(self):
        self.clean = canvas(132, 72, None).convertToFormat(QImage.Format_ARGB32_Premultiplied)
        painter = QPainter(self.clean)
        painter.fillRect(QRect(36, 6, 60, 60), QColor('#c5a5ff'))
        painter.end()

    @staticmethod
    def alphas(image):
        return pixels(image)[3::4]

    def test_stable_and_never_looping(self):
        frames = [pixels(symbol.glitch(self.clean, n, 12)) for n in range(1, 301)]
        self.assertEqual(frames[6], pixels(symbol.glitch(self.clean, 7, 12)))
        self.assertGreater(len(set(frames)), 270)

    def test_recognisable_and_without_flashes(self):
        base = self.clean
        whole = sum(self.alphas(base))
        for seed in range(1, 401):
            frame = symbol.glitch(base, seed, 12)
            alpha = self.alphas(frame)
            # Overall weight stays steady: scan lines dim a third of the rows.
            self.assertTrue(.75 * whole < sum(alpha) < 1.2 * whole, seed)
            # Most of the symbol is still where it was.
            kept = sum(1 for y in range(6, 66) for x in range(36, 96) if alpha[y * 132 + x])
            self.assertGreater(kept, .9 * 3600, seed)
            # Nothing goes beyond the margin, and nothing is brighter than before.
            self.assertFalse(any(alpha[y * 132 + x] for y in range(72)
                                 for x in (*range(36 - 12), *range(96 + 12, 132))), seed)
            data = pixels(frame)
            for channel, most in enumerate((0xff, 0xa5, 0xc5)):
                self.assertLessEqual(max(data[channel::4]), most)

    def test_channels_separate(self):
        colours = set()
        for seed in range(1, 40):
            frame = symbol.glitch(self.clean, seed, 12)
            for x in (33, 34, 35, 96, 97, 98):
                colour = frame.pixelColor(x, 36)
                if colour.alpha():
                    colours.add((colour.red() > 0, colour.green() > 0, colour.blue() > 0))
        self.assertIn((True, False, False), colours)
        self.assertIn((False, False, True), colours)


if __name__ == '__main__':
    unittest.main()
