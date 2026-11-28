import pytest
from PySide6.QtCore import QPointF, Qt
from pytestqt.qtbot import QtBot
from test_signature_ui import signing_window as signing_window

from pdf_signer.library.imaging import make_png
from pdf_signer.library.model import INITIALS
from pdf_signer.ui.main_window import MainWindow
from pdf_signer.ui.overlay_geometry import frame_box


def test_place_tall_initials_with_maximum_library_id(
    signing_window: MainWindow, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    window = signing_window
    library = window.editing.library
    item_id = "s_" + "a" * 40
    monkeypatch.setattr("pdf_signer.library.store.token_hex", lambda _: "a" * 40)
    png = make_png(bytes([255]) * (600 * 4000), 600, 4000, (0, 0, 0))
    item = library.add_item(
        library.people()[0].id, INITIALS, png, label="A", source="scan"
    )
    assert item.id == item_id
    window.editing.signature_menu.tool.arm(item_id)
    view = window.pages
    point = view.mapFromScene(view.pages[0].mapToScene(QPointF(100, 100)))
    qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=point)
    (placed,) = view.editing_overlay.model.items()
    assert window.document is not None
    box = frame_box(placed, window.document.geometry(0))
    assert (box.width(), box.height()) == pytest.approx((12, 80))
