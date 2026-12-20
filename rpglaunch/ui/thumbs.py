"""The delegate only looks up memory and submits jobs. QPixmap stays in Qt's GUI thread."""
from collections import OrderedDict
from hashlib import sha256
from pathlib import Path
from PySide6.QtCore import QObject, Signal, QRunnable, QThreadPool, Qt, QSize, QSaveFile, QIODevice
from PySide6.QtGui import QImage, QImageReader, QPixmap, QPainter, QPainterPath
from .. import config


def decode(path, width, height):
    stat = Path(path).stat()
    token = repr((path, stat.st_mtime_ns, stat.st_size, width, height))
    dest = config.CACHE_DIR / 'thumbs-v1' / (sha256(token.encode()).hexdigest()+'.png')
    image = QImage(str(dest))
    if not image.isNull():
        return image
    reader = QImageReader(path)
    size = reader.size().scaled(width, height, Qt.KeepAspectRatioByExpanding)
    if not size.isValid() or size.width()*size.height() > 16000000:
        return QImage()
    reader.setScaledSize(size)
    image = reader.read()
    if image.isNull():
        return image
    image = image.copy((image.width()-width)//2, (image.height()-height)//2, width, height)
    canvas = QImage(width,height,QImage.Format_ARGB32_Premultiplied)
    canvas.fill(0)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.Antialiasing)
    mask=QPainterPath()
    radius=min(width/12, height/18)
    mask.addRoundedRect(0,0,width,height,radius,radius)
    painter.setClipPath(mask)
    painter.drawImage(0,0,image)
    painter.end()
    image=canvas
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
            image = decode(*self.key[1:])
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
