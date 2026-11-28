from random import Random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen

RECTS = [
    QRectF(25, 50, 480, 135),
    QRectF(540, 50, 480, 135),
    QRectF(25, 240, 480, 135),
    QRectF(540, 240, 480, 135),
]


def scanned_sheet(angle: float = 4, *, photo: bool = True) -> tuple[QImage, QImage]:
    image = QImage(1060, 420, QImage.Format.Format_RGB32)
    image.fill(QColor(150, 150, 150) if photo else QColor(232, 228, 214))
    truth = QImage(image.size(), QImage.Format.Format_RGB32)
    truth.fill(Qt.GlobalColor.black)
    painter, mask = QPainter(image), QPainter(truth)
    for target in (painter, mask):
        target.setRenderHint(QPainter.RenderHint.Antialiasing)
        target.translate(530, 210)
        target.rotate(angle)
        target.translate(-530, -210)
    paper = QLinearGradient(30, 20, 1020, 390)
    paper.setColorAt(0, QColor(160, 157, 150))
    paper.setColorAt(1, QColor(232, 228, 214))
    paper_rect = QRectF(43, 22, 974, 376) if photo else QRectF(-40, -50, 1140, 520)
    painter.fillRect(paper_rect, paper)
    random = Random(29)  # noqa: S311  # PY-SEC-1: Use a fixed seed for reproducible paper texture in tests.
    for color in (QColor(255, 255, 255, 20), QColor(0, 0, 0, 20)):
        painter.setPen(color)
        painter.drawPoints(
            [
                QPointF(random.uniform(47, 1012), random.uniform(26, 394))
                for _ in range(2800)
            ]
        )
    for i, rect in enumerate(RECTS):
        x, y = rect.x() + 53, rect.center().y()
        stroke = QPainterPath(QPointF(x, y + 12))
        stroke.cubicTo(x + 50, y - 84, x + 152, y + 76, x + 330, y - 10)
        for target, color in (
            (painter, QColor(30, 50, 160) if i % 2 == 0 else QColor(12, 12, 13)),
            (mask, QColor("white")),
        ):
            target.setPen(QPen(color, 7))
            target.drawPath(stroke)
            target.setPen(QPen(color, 4))
            target.drawLine(QPointF(x + 34, y + 44), QPointF(x + 275, y + 44))
    painter.end()
    mask.end()
    return image, truth
