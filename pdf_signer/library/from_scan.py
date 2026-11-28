"""Extract signature images from selected scan regions."""

from PySide6.QtCore import QPoint, QRectF, QSize, Qt
from PySide6.QtGui import QImage, QPainter, QTransform

from pdf_signer.core.overlay import COLORS

from .imaging import crop_alpha, make_png, pad_alpha, rescale_alpha
from .model import MAX_SIDE, MIN_WIDTH
from .scan_source import ScanError

_GRAY = QImage.Format.Format_Grayscale8
_RGB = QImage.Format.Format_RGB32


def _gray_bytes(image: QImage) -> bytes:
    data, stride = image.constBits(), image.bytesPerLine()
    return b"".join(
        data[y * stride : y * stride + image.width()] for y in range(image.height())
    )


def _paper(gray: QImage) -> QImage:
    paper = gray.convertToFormat(_RGB)
    # Bright samples on both sides of a stroke bridge it. A straight edge
    # has paper on only one side, even when the surrounding table is grey.
    gap = max(8, round(max(gray.width(), gray.height()) / 120))
    painter = QPainter(paper)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Lighten)
    for dx, dy in ((gap, 0), (0, gap), (gap, gap), (gap, -gap)):
        step = QPoint(dx, dy)
        overlap = (
            gray.rect()
            .translated(step)
            .intersected(gray.rect().translated(-step))
            .intersected(gray.rect())
        )
        if overlap.isEmpty():
            continue
        pair = QImage(overlap.size(), _RGB)
        blend = QPainter(pair)
        blend.drawImage(pair.rect(), gray, overlap.translated(step))
        blend.setCompositionMode(QPainter.CompositionMode.CompositionMode_Darken)
        blend.drawImage(pair.rect(), gray, overlap.translated(-step))
        blend.end()
        painter.drawImage(overlap.topLeft(), pair)
    painter.end()
    return paper


def _bounds(rect: QRectF, angle: float) -> QRectF:
    return QTransform().rotate(max(-15.0, min(15.0, angle))).mapRect(rect)


def _render(
    sheet: QImage, rect: QRectF, angle: float, limit: int, *, selection: bool = False
) -> QImage:
    angle = max(-15.0, min(15.0, angle))
    bounds = _bounds(rect, angle)
    scale = min(1.0, limit / max(bounds.width(), bounds.height()))
    output = QImage(
        QSize(
            max(1, round(bounds.width() * scale)),
            max(1, round(bounds.height() * scale)),
        ),
        _RGB,
    )
    # Pixels outside the sheet cannot supply bright samples to the estimator.
    output.fill(Qt.GlobalColor.black)
    painter = QPainter(output)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.translate(output.width() / 2, output.height() / 2)
    painter.scale(scale, scale)
    painter.rotate(angle)
    painter.translate(-rect.center())
    if selection:
        painter.fillRect(rect.intersected(QRectF(sheet.rect())), Qt.GlobalColor.white)
    else:
        painter.drawImage(QRectF(sheet.rect()), sheet, QRectF(sheet.rect()))
    painter.end()
    return output


class Cutout:
    """Hold a scan selection and its computed ink mask."""

    def __init__(
        self, sheet: QImage, rect: QRectF, angle: float, *, max_width: int | None = 900
    ) -> None:
        """Render the selection and estimate its paper background."""
        self._image = QImage()
        self._strength = b""
        self._cutoff = 12
        self._source_scale = 1.0
        if (
            rect.width() < 20
            or rect.height() < 20
            or not rect.intersects(QRectF(sheet.rect()))
        ):
            return
        self._image = _render(sheet, rect, angle, max_width or 3000).convertToFormat(
            QImage.Format.Format_RGBA8888
        )
        self._source_scale = _bounds(rect, angle).width() / self._image.width()
        gray = self._image.convertToFormat(_GRAY)
        paper = _paper(gray)
        strength = gray.convertToFormat(_RGB)
        painter = QPainter(strength)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Darken)
        painter.drawImage(0, 0, paper)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Difference)
        painter.drawImage(0, 0, paper)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply)
        painter.drawImage(
            0, 0, _render(sheet, rect, angle, max_width or 3000, selection=True)
        )
        painter.end()
        self._strength = _gray_bytes(strength.convertToFormat(_GRAY))
        sample = self._strength[::7]
        target = max(1, len(sample) // 100)
        count = total = 0
        for value in range(255, 11, -1):
            n = min(target - count, sample.count(value))
            total += n * value
            count += n
            if count == target:
                break
        if count:
            self._cutoff = max(12, round(0.45 * total / count))

    def auto_cut(self) -> int:
        """Return the automatically selected cutoff."""
        return self._cutoff

    def source_width(self, width: int) -> float:
        """Convert a processed width to source coordinates."""
        return width * self._source_scale

    def alpha(self, sensitivity: int = 0) -> tuple[bytes, int, int]:
        """Return the ink alpha mask and its dimensions."""
        sensitivity = max(-50, min(50, sensitivity))
        cutoff = max(20, min(250, self.auto_cut() - sensitivity))
        table = bytes(
            max(0, min(255, round(255 * (value / cutoff - 0.5))))
            for value in range(256)
        )
        return (
            self._strength.translate(table),
            self._image.width(),
            self._image.height(),
        )

    def ink_color(self, alpha: bytes) -> tuple[int, int, int]:
        """Estimate the scan ink color using the alpha mask."""
        if not alpha:
            return 0, 0, 0
        # The high-strength samples avoid averaging antialiased paper into the pen.
        peak = max(alpha)
        threshold = min(peak, max(230, peak - 12))
        pixels = self._image.constBits()
        mask = alpha[::4].translate(bytes(int(a >= threshold) for a in range(256)))
        red = green = blue = count = 0
        pos = mask.find(b"\1")
        while pos != -1:
            offset = pos * 16
            red += pixels[offset]
            green += pixels[offset + 1]
            blue += pixels[offset + 2]
            count += 1
            pos = mask.find(b"\1", pos + 1)
        if not count:
            offset = alpha.index(peak) * 4
            return pixels[offset], pixels[offset + 1], pixels[offset + 2]
        return round(red / count), round(green / count), round(blue / count)

    def cropped(
        self,
        sensitivity: int,
        ink: str,
        *,
        margin: int = 4,
    ) -> tuple[bytes, int, int, tuple[int, int, int]] | None:
        """Return the cropped ink mask and selected color, if ink remains."""
        alpha, w, h = self.alpha(sensitivity)
        result = crop_alpha(alpha, w, h, margin)
        if result is None:
            return None
        if ink == "keep":
            rgb = self.ink_color(alpha)
        else:
            red, green, blue = COLORS[ink]
            rgb = round(red * 255), round(green * 255), round(blue * 255)
        return *result, rgb


def cut_png(
    sheet: QImage, rect: QRectF, angle: float, sensitivity: int, ink: str
) -> bytes | None:
    """Encode the selected scan ink as a PNG."""
    result = Cutout(sheet, rect, angle, max_width=None).cropped(
        sensitivity, ink, margin=0
    )
    if result is None:
        return None
    alpha, w, h, rgb = result
    # Add the transparent margin after resizing to keep it four output pixels.
    width = min(max(MIN_WIDTH - 8, min(3000 - 8, w)), (MAX_SIDE - 8) * w // h)
    if width < MIN_WIDTH - 8:
        raise ScanError("scan.aspect")
    if width != w:
        alpha, w, h = rescale_alpha(alpha, w, h, width)
    return make_png(*pad_alpha(alpha, w, h), rgb)
