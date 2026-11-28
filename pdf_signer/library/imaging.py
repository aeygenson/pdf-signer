from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage


def make_png(alpha: bytes, w: int, h: int, rgb: tuple[int, int, int]) -> bytes:
    rgba = bytearray(bytes((*rgb, 0)) * (w * h))
    rgba[3::4] = alpha
    image = QImage(rgba, w, h, 4 * w, QImage.Format.Format_RGBA8888)
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer, "PNG"):
        raise ValueError("PNG encoding failed")
    return bytes(buffer.data())


def alpha_bbox(alpha: bytes, w: int, h: int, threshold: int = 8) -> tuple[int, int, int, int] | None:
    mask = alpha.translate(bytes(int(value > threshold) for value in range(256)))
    x0, y0, x1, y1 = w, h, 0, 0
    for row in range(h):
        pixels = mask[row * w:(row + 1) * w]
        left = pixels.find(b"\1")
        if left >= 0:
            x0, y0 = min(x0, left), min(y0, row)
            x1, y1 = max(x1, pixels.rfind(b"\1") + 1), row + 1
    return (x0, y0, x1, y1) if y1 else None


def crop_alpha(alpha: bytes, w: int, h: int, margin: int = 4) -> tuple[bytes, int, int] | None:
    box = alpha_bbox(alpha, w, h)
    if box is None:
        return None
    x0, y0, x1, y1 = box
    # Pad beyond the ink bounds even when they touch the source edge.
    w_out, h_out = x1 - x0 + 2 * margin, y1 - y0 + 2 * margin
    edge = bytes(margin)
    rows = (edge + alpha[y * w + x0:y * w + x1] + edge for y in range(y0, y1))
    top = bytes(w_out * margin)
    return top + b"".join(rows) + top, w_out, h_out


def rescale_alpha(alpha: bytes, w: int, h: int, width: int) -> tuple[bytes, int, int]:
    height = max(1, round(h * width / w))
    image = QImage(alpha, w, h, w, QImage.Format.Format_Grayscale8)
    scaled = image.scaled(width, height, Qt.AspectRatioMode.IgnoreAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
    data, stride = scaled.constBits(), scaled.bytesPerLine()
    return b"".join(data[y * stride:y * stride + width] for y in range(height)), width, height


def png_info(png: bytes) -> tuple[int, int, bool, bool]:
    image = QImage.fromData(png, "PNG")
    if image.isNull():
        return 0, 0, False, False
    ink = False
    if image.hasAlphaChannel():
        rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)
        ink = bool(bytes(rgba.constBits())[3::4].strip(b"\0"))
    return image.width(), image.height(), image.hasAlphaChannel(), ink
