"""Paints the glitching symbol without touching the Qt Quick scene.

With a GPU backend, changing anything in the scene renders the whole window
again. The animated frames are therefore painted by this small transparent
widget laid over the symbol's place, and the scene underneath stays as it is.
"""
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QWidget


class SymbolLayer(QWidget):
    def __init__(self, view, mark, art):
        super().__init__(view)
        self.mark, self.art = mark, art
        self.picture, self.target = None, QRectF()
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.NoFocus)
        self.hide()
        mark.frameChanged.connect(self.sync)
        mark.directChanged.connect(self.sync)

    def sync(self):
        mark = self.mark
        frame = mark.property('frame')
        # Stopped, or under a menu: the scene draws the symbol itself.
        if not frame or not mark.property('direct'):
            self.hide()
            return
        area = QRectF(mark.mapToScene(QPointF(0, 0)),
                      mark.mapToScene(QPointF(mark.width(), mark.height())))
        pixel = mark.property('pixel')
        self.picture = self.art.requestImage('mark/%dx%d/%d-%s' % (
            round(mark.width() * pixel), round(mark.height() * pixel), frame,
            mark.property('accent').name()[1:]), None, None)
        bounds = area.toAlignedRect()
        self.target = area.translated(-bounds.topLeft())
        if self.geometry() != bounds:
            self.setGeometry(bounds)
        self.show()
        self.update()

    def paintEvent(self, event):
        if self.picture is not None:
            QPainter(self).drawImage(self.target, self.picture)
