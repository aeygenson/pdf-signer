"""Render bundled Lucide icons using the application palette."""

from pathlib import Path
from typing import Final, NamedTuple

from PySide6.QtCore import QByteArray, QRect, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QIconEngine,
    QImage,
    QPainter,
    QPalette,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer

ICON_DIR: Final = Path(__file__).resolve().parents[1] / "resources" / "icons"
ICON_FILES: Final[dict[str, str]] = {
    "open": "folder-open",
    "save": "save",
    "save.as": "save-all",
    "export": "save-all",
    "share": "share-2",
    "form.flatten": "layers",
    "quit": "log-out",
    "zoom_in": "zoom-in",
    "zoom_out": "zoom-out",
    "fit_width": "move-horizontal",
    "fit_page": "maximize",
    "tool.text": "type",
    "tool.date": "calendar",
    "tool.check": "check",
    "tool.cross": "x",
    "tool.whiteout": "eraser",
    "tool.area": "select-area",
    "copy": "copy",
    "library.manage": "contact",
    "signature": "signature",
    "undo": "undo-2",
    "redo": "redo-2",
    "find": "search",
    "find_next": "chevron-down",
    "find_previous": "chevron-up",
    "settings": "settings",
    "thumbnails": "panel-left",
    "larger_thumbnails": "square-plus",
    "smaller_thumbnails": "square-minus",
    "dark_pages": "moon",
    "form.highlight": "text-cursor-input",
    "form.next": "arrow-down",
    "form.prev": "arrow-up",
    "page.left": "rotate-ccw",
    "page.right": "rotate-cw",
    "page.delete": "trash",
}


def load_svg(name: str) -> bytes:
    """Read an SVG from the bundled icon directory."""
    return (ICON_DIR / f"{name}.svg").read_bytes()


class IconColors(NamedTuple):
    """Store the palette colours used for icon modes."""

    normal: QColor
    disabled: QColor
    selected: QColor

    @classmethod
    def from_palette(cls, palette: QPalette) -> IconColors:
        """Read the foreground colours for the palette's icon modes."""
        return cls(
            palette.color(QPalette.ColorRole.WindowText),
            palette.color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText),
            palette.color(QPalette.ColorRole.HighlightedText),
        )


class SvgIconEngine(QIconEngine):
    """Render SVG strokes at the requested device pixel size."""

    def __init__(
        self, name: str, svg: bytes, colors: IconColors, *, menu: bool = False
    ) -> None:
        """Validate the source and keep a cache for this palette."""
        super().__init__()
        if not QSvgRenderer(QByteArray(svg)).isValid():
            raise ValueError(name)
        self._name = name
        self._svg = svg
        self._colors = colors
        self._menu = menu
        self._cache: dict[tuple[str, int, int], QPixmap] = {}

    def _color(self, mode: QIcon.Mode) -> str:
        if mode == QIcon.Mode.Disabled:
            return self._colors.disabled.name()
        if mode == QIcon.Mode.Selected or (mode == QIcon.Mode.Active and self._menu):
            return self._colors.selected.name()
        return self._colors.normal.name()

    def _renderer(self, color: str) -> QSvgRenderer:
        return QSvgRenderer(
            QByteArray(self._svg.replace(b"currentColor", color.encode()))
        )

    def pixmap(self, size: QSize, mode: QIcon.Mode, _state: QIcon.State) -> QPixmap:
        """Rasterize at the device pixel size supplied by Qt."""
        color = self._color(mode)
        key = (color, size.width(), size.height())
        if key not in self._cache:
            image = QImage(size, QImage.Format.Format_ARGB32_Premultiplied)
            image.fill(Qt.GlobalColor.transparent)
            with QPainter(image) as painter:
                self._renderer(color).render(painter)
            self._cache[key] = QPixmap.fromImage(image)
        return QPixmap(self._cache[key])

    def paint(
        self, painter: QPainter, rect: QRect, mode: QIcon.Mode, _state: QIcon.State
    ) -> None:
        """Render directly to the target paint device."""
        self._renderer(self._color(mode)).render(painter, QRectF(rect))

    def clone(self) -> SvgIconEngine:
        """Copy the source and colours for Qt's implicit sharing."""
        return SvgIconEngine(self._name, self._svg, self._colors, menu=self._menu)

    def actualSize(  # noqa: N802  # PY-NAME-6: Qt override.
        self, size: QSize, _mode: QIcon.Mode, _state: QIcon.State
    ) -> QSize:
        """Return the requested size because the source is vector."""
        return size


def make_icon(key: str, colors: IconColors, *, menu: bool = False) -> QIcon:
    """Build a palette-aware icon for the given action key."""
    name = ICON_FILES[key]
    return QIcon(SvgIconEngine(name, load_svg(name), colors, menu=menu))
