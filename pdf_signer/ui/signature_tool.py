"""Arm library signatures and place them on PDF pages."""

from typing import TYPE_CHECKING, cast

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QKeyEvent

from pdf_signer.core.document import PdfDocument
from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.undo import AddItem
from pdf_signer.i18n import tr
from pdf_signer.library.model import HOTKEYS, INITIALS, LibraryError
from pdf_signer.library.store import Library

from .overlay_geometry import bounded, in_frame

if TYPE_CHECKING:
    from .overlay_interaction import OverlayInteraction
    from .page_item import PageItem


class SignatureTool:
    """Handle signature shortcuts and overlay placement."""

    def __init__(self, interaction: OverlayInteraction, library: Library) -> None:
        """Connect the placement tool to the overlay controller and library."""
        self.overlay, self.library = interaction, library

    def arm(self, item_id: str) -> None:
        """Validate and arm the requested library image for placement."""
        overlay = self.overlay
        try:
            item = self.library.get(item_id)
            self.library.png_bytes(item_id)
        except LibraryError as error:
            overlay.tools.clear_tool()
            overlay.message(error.key)
            return
        if overlay.tools.arm_signature(item_id):
            overlay.view.link_message.emit(tr("sig.click_to_place", label=item.label))

    def hotkey(self, event: QKeyEvent) -> bool:
        """Arm a signature for an eligible digit shortcut."""
        blocked = (
            Qt.KeyboardModifier.ControlModifier
            | Qt.KeyboardModifier.ShiftModifier
            | Qt.KeyboardModifier.AltModifier
            | Qt.KeyboardModifier.MetaModifier
        )
        if (
            self.overlay.editor
            or self.overlay.view.document is None
            or event.modifiers() & blocked
            or event.text() not in HOTKEYS
        ):
            return False
        item = self.library.by_hotkey(event.text())
        if item is None:
            return False
        self.arm(item.id)
        return True

    def place(self, page: PageItem, point: QPointF) -> None:
        """Place the armed signature within the current page bounds."""
        overlay = self.overlay
        item_id = cast(str, overlay.tools.signature_id)
        overlay.tools.clear_tool()
        try:
            item = self.library.get(item_id)
            png = self.library.png_bytes(item_id)
        except LibraryError as error:
            overlay.message(error.key)
            return
        document = cast(PdfDocument, overlay.view.document)
        geometry = document.geometry(page.index)
        pw, ph = geometry.display_size
        mw, mh = (60, 40) if item.kind == INITIALS else (150, 70)
        scale = min(
            mw / item.width,
            mh / item.height,
            0.9 * pw / item.width,
            0.9 * ph / item.height,
        )
        w, h = item.width * scale, item.height * scale
        if item.kind == INITIALS and w < 12:
            w, h = 12, 12 * item.height / item.width
        box = bounded(QRectF(point.x() - w / 2, point.y() - h / 2, w, h), pw, ph)
        if w < 12 or box is None:
            overlay.message("item.no_room")
            return
        overlay.model.register_image(item_id, png)
        placed = OverlayItem(
            overlay.model.next_id(),
            Kind.SIGNATURE,
            document.source_index(page.index),
            (0, 0, 1, 1),
            geometry.rotation,
            image=item_id,
        )
        overlay.stack.push(AddItem(overlay.model, in_frame(placed, geometry, box)))
        overlay.select(overlay.graphics[placed.id])
