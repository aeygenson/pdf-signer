"""Apply a completed edit from the overlay text editor."""

from dataclasses import replace
from typing import TYPE_CHECKING, cast

from pdf_signer.core.undo import AddItem, ChangeItem

from .overlay_geometry import reflow
from .overlay_items import OverlayGraphic

if TYPE_CHECKING:
    from .overlay_interaction import OverlayInteraction


def finish_overlay_text(interaction: OverlayInteraction, *, commit: bool) -> bool:
    """Close the editor and apply its draft unless the text cannot fit."""
    editor = interaction.editor
    if editor is None:
        return True
    graphic = cast(OverlayGraphic, editor.parentItem())
    old = graphic.item
    new = old
    if commit:
        text = interaction.clean_text(editor.toPlainText())
        if text.strip():
            adjusted = reflow(replace(old, text=text), old.frame(graphic.geometry))
            if adjusted is None:
                interaction.message("item.no_room")
                editor.setFocus()
                return False
            new = adjusted
    interaction.editor = None
    interaction.view.scene().removeItem(editor)
    editor.deleteLater()
    graphic.editing = False
    graphic.set_selected(selected=True)
    if graphic is interaction.draft:
        interaction.draft = None
        graphic.dispose()
        if new.text:
            interaction.stack.push(AddItem(interaction.model, new))
            interaction.select(interaction.graphics[new.id])
    elif new != old:
        interaction.stack.push(ChangeItem(interaction.model, old, new))
    return True
