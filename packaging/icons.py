"""Render the application artwork into Windows and macOS icon containers."""

from collections.abc import Iterable, Mapping
from io import BytesIO
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QImage, QImageWriter, QPainter
from PySide6.QtSvg import QSvgRenderer


def render_pngs(svg: Path, sizes: Iterable[int]) -> dict[int, bytes]:
    """Render square PNGs indexed by pixel size."""
    renderer = QSvgRenderer(str(svg))
    if not renderer.isValid():
        raise ValueError(f"Invalid icon SVG: {svg}")
    pngs = {}
    for size in sizes:
        image = QImage(size, size, QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        try:
            renderer.render(painter)
        finally:
            painter.end()
        data = QByteArray()
        buffer = QBuffer(data)
        writer = QImageWriter(buffer, QByteArray(b"png"))
        if not buffer.open(QIODevice.OpenModeFlag.WriteOnly) or not writer.write(image):
            raise ValueError(f"Could not render {size}px icon")
        pngs[size] = bytes(data.data())
    return pngs


def write_ico(pngs: Mapping[int, bytes], path: Path) -> None:
    """Write the raster sizes into a Windows icon."""
    images = [Image.open(BytesIO(pngs[size])) for size in sorted(pngs, reverse=True)]
    largest, *others = images
    largest.save(
        path, format="ICO", sizes=[image.size for image in images], append_images=others
    )


def write_icns(pngs: Mapping[int, bytes], path: Path) -> None:
    """Write the raster sizes into a macOS icon."""
    images = [Image.open(BytesIO(pngs[size])) for size in sorted(pngs, reverse=True)]
    largest, *others = images
    largest.save(path, format="ICNS", append_images=others)
