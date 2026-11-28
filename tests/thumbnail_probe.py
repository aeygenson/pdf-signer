import json
import sys
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractItemView, QApplication

from pdf_signer.settings import Settings
from pdf_signer.ui.main_window import MainWindow


def measure(
    window: MainWindow, page: int, aspect: float, name: str
) -> dict[str, object]:
    panel = window.thumbnails
    view, model = panel.view, panel.model
    for _ in range(200):
        QApplication.processEvents()
        if (
            page in model.pixmaps
            and view.indexAt(QPoint(view.viewport().width() // 2, 8)).row() == page
        ):
            break
        QTest.qWait(5)
    else:
        raise AssertionError(
            f"Thumbnail {page} not ready at top of viewport for {name}"
        )
    shot = panel.grab()
    image, dpr = shot.toImage(), shot.devicePixelRatio()
    edge = view.iconSize().width()
    viewport = view.viewport()
    origin = viewport.mapTo(panel, QPoint())
    bounds = view.visualRect(model.index(page))
    x0 = round(origin.x() * dpr)
    x1 = round((origin.x() + viewport.width()) * dpr)
    y0 = round((origin.y() + max(0, bounds.y())) * dpr)
    y1 = y0 + round((edge + 5) * dpr)
    palette = view.palette()
    base, highlight = palette.base().color().rgba(), palette.highlight().color().rgba()
    xs, ys, frame = [], [], False
    for y in range(y0, y1):
        for x in range(x0, x1):
            pixel = image.pixel(x, y)
            frame |= pixel == highlight
            if pixel not in (base, highlight):
                xs.append(x)
                ys.append(y)
    label = any(
        image.pixel(x, y) != base
        for y in range(y1 + round(2 * dpr), y1 + round(15 * dpr))
        for x in range((x0 + x1) // 2 - 8, (x0 + x1) // 2 + 8)
    )
    return {
        "name": name,
        "dpr": dpr,
        "edge": edge,
        "aspect": aspect,
        "highlight": frame,
        "label": label,
        "height": max(ys) - min(ys) + 1 if ys else 0,
        "width": max(xs) - min(xs) + 1 if xs else 0,
        "offset": (max(xs) + min(xs) - x0 - x1 + 1) / 2 if xs else 0,
    }


def main(path: Path) -> None:
    app = QApplication([])
    window = MainWindow(Settings())
    window.resize(1100, 800)
    window.show()
    assert window.open_pdf(path)
    samples = []

    def portrait(name: str) -> None:
        samples.append(measure(window, 0, 420 / 620, name))

    for width in (260, 420):
        window.splitter.setSizes([width, window.width() - width])
        window._thumbnail_divider_moved()
        portrait(str(width))
    QTest.keyClick(window, Qt.Key.Key_F4)
    assert window.thumbnails.isHidden() or window.splitter.sizes()[0] == 0
    QTest.keyClick(window, Qt.Key.Key_F4)
    portrait("show")
    viewport = window.thumbnails.view.viewport()
    pos = viewport.rect().center()
    for delta in (120, -120):
        wheel = QWheelEvent(
            QPointF(pos),
            QPointF(viewport.mapToGlobal(pos)),
            QPoint(),
            QPoint(0, delta),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.ControlModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,  # noqa: FBT003  # PY-DEF-3: Qt receives the wheel inversion flag positionally.
        )
        app.sendEvent(viewport, wheel)
        portrait(f"wheel {delta}")
    window.resize(900, 600)
    portrait("resize")
    for action in ("larger_thumbnails", "smaller_thumbnails"):
        window.actions[action].trigger()
        portrait(action)
    window.pages.zoom_by(2)
    portrait("page zoom")
    window.pages.go_to(1)
    view = window.thumbnails.view
    view.scrollTo(
        window.thumbnails.model.index(1), QAbstractItemView.ScrollHint.PositionAtTop
    )
    samples.append(measure(window, 1, 620 / 420, "landscape"))
    window.close()
    print(json.dumps(samples))  # noqa: T201  # PY-LOG-1: JSON on stdout is the thumbnail probe output consumed by pytest.


if __name__ == "__main__":
    main(Path(sys.argv[1]))
