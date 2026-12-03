"""Manage overlay tools and shared style controls."""

from dataclasses import replace
from datetime import date
from typing import TYPE_CHECKING

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QActionGroup
from PySide6.QtWidgets import QComboBox, QDoubleSpinBox

from pdf_signer.core.datefmt import format_date
from pdf_signer.core.overlay import DEFAULT_SIZE, TEXT_KINDS, Kind
from pdf_signer.core.undo import ChangeItem
from pdf_signer.i18n import tr

from .overlay_geometry import reflow

if TYPE_CHECKING:
    from .main_window import MainWindow


TOOL_KINDS = (Kind.TEXT, Kind.DATE, Kind.CHECK, Kind.CROSS, Kind.WHITEOUT)


class Tools:
    """Track armed overlay tools and selected item styles."""

    def __init__(self, window: MainWindow) -> None:
        """Create toolbar controls and connect their editing actions."""
        self.window = window
        self.kind: Kind | None = None
        self.area = False
        self.signature_id: str | None = None
        self.default_size = DEFAULT_SIZE
        self.default_color = "black"
        self.size = QDoubleSpinBox()
        self.size.setRange(4, 200)
        self.size.setDecimals(2)
        self.size.setValue(self.default_size)
        self.color = QComboBox()
        self.group = QActionGroup(window)
        self.group.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
        self.actions = {}
        for kind in TOOL_KINDS:
            action = window._action(
                f"tool.{kind}",
                lambda checked, k=kind: self.activate(k, checked=checked),
                checked=False,
            )
            self.group.addAction(action)
            self.actions[kind] = action
            window.toolbar.insertAction(window.tool_slot, action)
        self.area_action = window._action(
            "tool.area", self.activate_area, ("Ctrl+Shift+C",), checked=False
        )
        self.group.addAction(self.area_action)
        window.toolbar.insertAction(window.tool_slot, self.area_action)
        window.toolbar.insertWidget(window.tool_slot, self.size)
        window.toolbar.insertWidget(window.tool_slot, self.color)
        self.size.valueChanged.connect(lambda value: self.apply_style("size", value))
        self.color.currentIndexChanged.connect(
            lambda _: self.apply_style("color", self.color.currentData())
        )

    def activate(self, kind: Kind, *, checked: bool) -> None:
        """Activate or clear the indicated overlay tool."""
        self.clear_signature()
        self._clear_area()
        if checked and not self.window.editing.finish_edits():
            self.clear_tool()
            return
        self.kind = kind if checked else None

    def activate_area(self, checked: bool) -> None:  # noqa: FBT001  # PY-DEF-3: Qt action signal.
        """Arm the one-shot area tool after committing edits."""
        self.clear_signature()
        self._clear_area()
        self.kind = None
        if not checked:
            return
        if not self.window.editing.finish_edits():
            self.clear_tool()
            return
        self.area = True
        self.window.editing.selection.clear()
        view = self.window.pages
        for index in view.nearby_pages():
            if index >= 0:
                view.pages[index].unsetCursor()
        view.viewport().setCursor(Qt.CursorShape.CrossCursor)
        view.setFocus()

    def _clear_area(self) -> None:
        if self.area:
            view = self.window.pages
            if view.area:
                view.area.cancel()
            view.viewport().unsetCursor()
            self.area = False

    def clear_tool(self) -> None:
        """Clear the checked action and armed signature."""
        if action := self.group.checkedAction():
            action.setChecked(False)
        self.kind = None
        self.clear_signature()
        self._clear_area()

    def clear_signature(self) -> None:
        """Clear the pending signature and restore the viewer cursor."""
        if self.signature_id is not None:
            self.window.pages.viewport().unsetCursor()
            self.signature_id = None

    def arm_signature(self, image_id: str) -> bool:
        """Arm a signature after completing the current text edit."""
        if self.window.document is None or not self.window.editing.finish_edits():
            return False
        self.clear_tool()
        self.kind = Kind.SIGNATURE
        self.signature_id = image_id
        self.window.pages.viewport().setCursor(Qt.CursorShape.CrossCursor)
        self.window.pages.setFocus()
        return True

    def today(self) -> str:
        """Return today's date using the configured overlay format."""
        settings = self.window.settings
        return format_date(date.today(), settings.date_format, settings.language)

    def apply_style(self, name: str, value: float | str) -> None:
        """Apply a style to selected text overlays or store it as a default."""
        overlay = self.window.pages.editing_overlay
        if not self.window.editing.finish_edits():
            self.sync_selection()
            return
        selected = [
            graphic for graphic in overlay.selected() if graphic.item.kind in TEXT_KINDS
        ]
        if not selected:
            setattr(self, f"default_{name}", value)
            return
        changes = []
        for graphic in selected:
            item = graphic.item
            new = replace(item, **{name: value})  # type: ignore[arg-type]  # PY-TYPE-4: Style controls supply their matching field name and value.
            if name == "size":
                adjusted = reflow(new, item.frame(graphic.geometry))
                if adjusted is None:
                    overlay.message("item.no_room")
                    self.sync_selection()
                    return
                new = adjusted
            if item != new:
                changes.append((item, new))
        if not changes:
            return
        stack = self.window.undo_stack
        if len(changes) > 1:
            stack.beginMacro(tr("item.change"))
        for item, new in changes:
            stack.push(ChangeItem(overlay.model, item, new))
        if len(changes) > 1:
            stack.endMacro()

    def sync_selection(self) -> None:
        """Reflect the current selection in the style controls."""
        selected = [
            g.item
            for g in self.window.pages.editing_overlay.selected()
            if g.item.kind in TEXT_KINDS
        ]
        size, color = (
            (selected[0].size, selected[0].color)
            if selected
            else (self.default_size, self.default_color)
        )
        with QSignalBlocker(self.size), QSignalBlocker(self.color):
            self.size.setValue(size)
            self.color.setCurrentIndex(self.color.findData(color))

    def retranslate(self) -> None:
        """Translate tool labels and update control availability."""
        whiteout = self.actions[Kind.WHITEOUT]
        description = tr("whiteout.description")
        whiteout.setToolTip(description)
        whiteout.setStatusTip(description)
        area_description = tr("area.description")
        self.area_action.setToolTip(area_description)
        self.area_action.setStatusTip(area_description)
        self.size.setToolTip(tr("tool.size"))
        self.size.setAccessibleName(tr("tool.size"))
        self.color.setAccessibleName(tr("tool.color"))
        self.color.setToolTip(tr("tool.color"))
        with QSignalBlocker(self.color):
            self.color.clear()
            self.color.addItem(tr("tool.black"), "black")
            self.color.addItem(tr("tool.blue"), "blue")
        enabled = self.window.document is not None
        self.group.setEnabled(enabled)
        self.size.setEnabled(enabled)
        self.color.setEnabled(enabled)
        self.sync_selection()
