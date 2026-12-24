"""The delegate only looks up memory and submits jobs. QPixmap stays in Qt's GUI thread."""
from collections import OrderedDict
from hashlib import sha256
from pathlib import Path
from PySide6.QtCore import QObject, Signal, QRunnable, QThreadPool, Qt, QSaveFile, QIODevice
from PySide6.QtGui import QImage, QImageReader, QPixmap
from .. import config


def generated(path, image):
    """True for the plain gradient that covers.extract writes when a game has no art."""
    if Path(path).parent != config.COVER_DIR or image.width() != 180 or image.height() != 240:
        return False
    rows = (0, 60, 120, 180, 239)
    if any(image.pixel(x, y) != image.pixel(0, y) for y in rows for x in (45, 90, 179)):
        return False
    lights = [sum(image.pixelColor(0, y).getRgb()[:3]) for y in rows]
    return lights == sorted(lights) and lights[0] < lights[-1]


def decode(path, width, height, fit=False):
    """Load a cover scaled for a `width` x `height` box, through a disk cache.

    `fit` keeps the whole picture (and returns a null image for generated
    placeholders); otherwise the box is filled and the overflow cropped.
    Enlarged pixel art keeps hard edges.
    """
    stat = Path(path).stat()
    token = repr((path, stat.st_mtime_ns, stat.st_size, width, height, fit))
    dest = config.CACHE_DIR / 'thumbs-v2' / (sha256(token.encode()).hexdigest()+'.png')
    image = QImage(str(dest))
    if not image.isNull():
        return image
    reader = QImageReader(path)
    native = reader.size()
    if not native.isValid() or native.width()*native.height() > 16000000:
        return QImage()
    size = native.scaled(width, height, Qt.KeepAspectRatio if fit else Qt.KeepAspectRatioByExpanding)
    if size.width() > native.width():
        image = reader.read()
        if image.isNull() or (fit and generated(path, image)):
            return QImage()
        whole = size.width() // native.width()
        if fit and whole * native.width() >= size.width() * .7:
            size = native * whole
        image = image.scaled(size, Qt.IgnoreAspectRatio, Qt.FastTransformation)
    else:
        if fit and native.width() == 180 and native.height() == 240:
            if generated(path, QImage(path)):
                return QImage()
        reader.setScaledSize(size)
        image = reader.read()
    if image.isNull():
        return image
    if not fit:
        image = image.copy((image.width()-width)//2, (image.height()-height)//2, width, height)
    try:
        dest.parent.mkdir(parents=True,exist_ok=True)
        file = QSaveFile(str(dest))
        if file.open(QIODevice.WriteOnly) and image.save(file,'PNG'):
            file.commit()
    except OSError:
        pass
    return image


class Job(QRunnable):
    def __init__(self, cache, key):
        super().__init__()
        self.cache, self.key = cache, key

    def run(self):
        try:
            image = decode(*self.key[1:], fit=True)
        except (OSError, ValueError, OverflowError):
            image = QImage()
        try:
            self.cache.ready.emit(self.key, image)
        except RuntimeError:  # window closed
            pass


class Thumbs(QObject):
    ready = Signal(object, QImage)
    changed = Signal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self.pending = set()
        self.memory = OrderedDict()
        self.generation = 0
        self.ready.connect(self.store, Qt.QueuedConnection)

    def clear(self):
        self.memory.clear()
        self.generation += 1

    def get(self, path, width, height):
        if not path or path == '-':
            return QPixmap()
        key = self.generation, path, width, height
        if key in self.memory:
            self.memory.move_to_end(key)
            return self.memory[key]
        if key not in self.pending and len(self.pending)<6:
            self.pending.add(key)
            QThreadPool.globalInstance().start(Job(self,key))
        return None

    def store(self, key, image):
        self.pending.discard(key)
        if key[0] == self.generation:
            self.memory[key] = QPixmap.fromImage(image)
            while len(self.memory)>128 or (len(self.memory)>1 and sum(p.width()*p.height() for p in self.memory.values())>32000000):
                self.memory.popitem(last=False)
        self.changed.emit(key[1])
