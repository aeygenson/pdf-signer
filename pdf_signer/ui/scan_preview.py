from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QWidget


class ScanPreview(QWidget):
    def __init__(self, checkerboard: bool) -> None:
        super().__init__()
        self.checkerboard = checkerboard
        self.image = QImage()
        self.setMinimumSize(140, 100)

    def set_image(self, image: QImage) -> None:
        self.image = image
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.GlobalColor.white)
        if self.checkerboard:
            for y in range(0, self.height(), 10):
                for x in range((y // 10 % 2) * 10, self.width(), 20):
                    painter.fillRect(x, y, 10, 10, QColor("#dddddd"))
        if not self.image.isNull():
            scale = min((self.width() - 16) / self.image.width(), (self.height() - 16) / self.image.height())
            w, h = self.image.width() * scale, self.image.height() * scale
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawImage(QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h), self.image)
