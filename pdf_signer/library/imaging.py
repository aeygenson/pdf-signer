"""Build signature images and manipulate their alpha masks."""

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage


def ink_image(alpha: bytes, w: int, h: int, rgb: tuple[int, int, int]) -> QImage:
    """Build an RGBA image from an ink color and alpha mask."""
    rgba = bytearray(bytes((*rgb, 0)) * (w * h))
    rgba[3::4] = alpha
    return QImage(rgba, w, h, 4 * w, QImage.Format.Format_RGBA8888)


def make_png(alpha: bytes, w: int, h: int, rgb: tuple[int, int, int]) -> bytes:
    """Encode the colored ink mask as a PNG."""
    image = ink_image(alpha, w, h, rgb)
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer, "PNG"):  # type: ignore[call-overload]  # PY-TYPE-4: Qt accepts str and rejects the stub's bytes on this overload.
        raise ValueError("PNG encoding failed")
    return bytes(buffer.data().data())


def alpha_bbox(
    alpha: bytes, w: int, h: int, threshold: int = 8
) -> tuple[int, int, int, int] | None:
    """Find the bounds of ink above the threshold."""
    mask = alpha.translate(bytes(int(value > threshold) for value in range(256)))
    x0, y0, x1, y1 = w, h, 0, 0
    for row in range(h):
        pixels = mask[row * w : (row + 1) * w]
        left = pixels.find(b"\1")
        if left >= 0:
            x0, y0 = min(x0, left), min(y0, row)
            x1, y1 = max(x1, pixels.rfind(b"\1") + 1), row + 1
    return (x0, y0, x1, y1) if y1 else None


def crop_alpha(
    alpha: bytes, w: int, h: int, margin: int = 4
) -> tuple[bytes, int, int] | None:
    """Crop the alpha mask around its ink and add a margin."""
    box = alpha_bbox(alpha, w, h)
    if box is None:
        return None
    x0, y0, x1, y1 = box
    width, height = x1 - x0, y1 - y0
    cropped = b"".join(alpha[y * w + x0 : y * w + x1] for y in range(y0, y1))
    return (
        pad_alpha(cropped, width, height, margin)
        if margin
        else (cropped, width, height)
    )


def pad_alpha(alpha: bytes, w: int, h: int, margin: int = 4) -> tuple[bytes, int, int]:
    """Pad the alpha mask with transparent pixels."""
    w_out, h_out = w + 2 * margin, h + 2 * margin
    edge = bytes(margin)
    rows = (edge + alpha[y * w : (y + 1) * w] + edge for y in range(h))
    top = bytes(w_out * margin)
    return top + b"".join(rows) + top, w_out, h_out


def rescale_alpha(alpha: bytes, w: int, h: int, width: int) -> tuple[bytes, int, int]:
    """Resize the alpha mask to the given width."""
    height = max(1, round(h * width / w))
    image = QImage(alpha, w, h, w, QImage.Format.Format_Grayscale8)
    scaled = image.scaled(
        width,
        height,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    data, stride = scaled.constBits(), scaled.bytesPerLine()
    return (
        b"".join(data[y * stride : y * stride + width] for y in range(height)),
        width,
        height,
    )


def png_info(png: bytes) -> tuple[int, int, bool, bool]:
    """Return PNG dimensions, alpha presence, and ink presence."""
    image = QImage.fromData(png, "PNG")  # type: ignore[arg-type]  # PY-TYPE-4: Qt accepts str for the format in this binding.
    if image.isNull():
        return 0, 0, False, False
    ink = False
    if image.hasAlphaChannel():
        rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)
        ink = bool(bytes(rgba.constBits())[3::4].strip(b"\0"))
    return image.width(), image.height(), image.hasAlphaChannel(), ink
