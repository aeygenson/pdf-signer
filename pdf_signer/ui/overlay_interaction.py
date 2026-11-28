from dataclasses import replace
from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent, QUndoStack

from ..core.overlay import DEFAULT_SIZE, MARK_SIZE, TEXT_KINDS, Kind, OverlayItem, OverlayModel
from ..core.overlay import sanitize_text, text_size
from ..core.undo import AddItem, ChangeItem, RemoveItems
from ..i18n import tr
from .overlay_geometry import bounded, frame_box, in_frame, reflow, resize
from .overlay_items import CornerHandle, OverlayGraphic, corners, overlay_font
from .signature_paint import ImageStore
from .signature_tool import SignatureTool
from .text_editor import TextEditor

if TYPE_CHECKING:
    from .page_item import PageItem
    from .page_view import PageView
    from .tools import Tools
    from ..library.store import Library


class OverlayInteraction(QObject):
    def __init__(self, view: "PageView", model: OverlayModel, stack: QUndoStack,
                 tools: "Tools", library: "Library") -> None:
        super().__init__(view)
        self.view, self.model, self.stack, self.tools = view, model, stack, tools
        self.font = overlay_font()
        self.images = ImageStore(model.images)
        self.signatures = SignatureTool(self, library)
        self.graphics: dict[int, OverlayGraphic] = {}
        self.editor: TextEditor | None = None
        self.draft: OverlayGraphic | None = None
        self.drag = None
        self.whiteout = None
        model.item_added.connect(self.add)
        model.item_removed.connect(self.remove)
        model.item_changed.connect(self.changed)

    def rebuild(self) -> None:
        self.graphics.clear()
        self.drag = self.whiteout = None
        for item in self.model.items():
            self.add(item)

    def add(self, item: OverlayItem) -> None:
        document = self.view.document
        index = document.display_index(item.page) if document else None
        if index is not None:
            self.graphics[item.id] = OverlayGraphic(self.view.pages[index], document.geometry(index),
                                                     item, self.font, self.images.get(item.image) if item.image else None)

    def remove(self, item_id: int) -> None:
        graphic = self.graphics.pop(item_id, None)
        if graphic is not None:
            graphic.dispose()

    def changed(self, item: OverlayItem) -> None:
        if item.id in self.graphics:
            self.graphics[item.id].update_item(item)

    def selected(self) -> list[OverlayGraphic]:
        return [graphic for graphic in self.graphics.values() if graphic.selected]

    def select(self, graphic: OverlayGraphic | None, extend: bool = False) -> None:
        if not extend:
            for selected in self.selected():
                selected.set_selected(False)
        if graphic:
            graphic.set_selected(not graphic.selected)
        self.tools.sync_selection()

    def _graphic_at(self, event: QMouseEvent) -> OverlayGraphic | None:
        for item in self.view.items(event.position().toPoint()):
            if isinstance(item, OverlayGraphic):
                return item
            if isinstance(item, CornerHandle):
                return item.owner
        return None

    def _page_at(self, scene_pos: QPointF) -> "PageItem | None":
        for index in self.view.nearby_pages():
            page = self.view.pages[index]
            if page.rect.contains(page.mapFromScene(scene_pos)):
                return page
        return None

    def press(self, event: QMouseEvent) -> bool:
        if event.button() != Qt.MouseButton.LeftButton or not self.view.document:
            return False
        scene_pos = self.view.mapToScene(event.position().toPoint())
        if self.editor:
            if self.editor.contains(self.editor.mapFromScene(scene_pos)):
                return False
            if not self.finish_text(True):
                return True
        graphic = self._graphic_at(event)
        if self.tools.kind is not None:
            page = self._page_at(scene_pos)
            if page:
                self.select(None)
                point = page.mapFromScene(scene_pos)
                if self.tools.kind is Kind.WHITEOUT:
                    self.whiteout = page, point
                elif self.tools.kind is Kind.SIGNATURE:
                    self.signatures.place(page, point)
                else:
                    self.place(page, point)
            return True
        if graphic is None:
            self.select(None)
            return False
        extend = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        if extend or not graphic.selected:
            self.select(graphic, extend)
        if graphic.selected:
            cursor = event.position()
            corner = next((i for i, point in enumerate(corners(graphic.box))
                           if (QPointF(self.view.mapFromScene(graphic.mapToScene(point))) - cursor)
                           .manhattanLength() <= 8), None)
            self.drag = graphic, graphic.item, scene_pos, corner
        return True

    def move(self, event: QMouseEvent) -> bool:
        if self.whiteout:
            return True
        if not self.drag:
            return False
        graphic, old, origin, corner = self.drag
        page = graphic.parentItem()
        geometry = graphic.geometry
        frame = old.frame(geometry)
        scene_pos = self.view.mapToScene(event.position().toPoint())
        start = QPointF(*frame.to_display(*geometry.to_canonical(*page.mapFromScene(origin).toTuple())))
        point = QPointF(*frame.to_display(*geometry.to_canonical(*page.mapFromScene(scene_pos).toTuple())))
        if point == start:
            new = old
        elif corner is None:
            rect = bounded(frame_box(old, frame).translated(point - start), *frame.display_size)
            new = in_frame(old, frame, rect) if rect is not None else old
        else:
            anchor = corners(frame_box(old, frame))[corner]
            new = resize(old, frame, anchor + point - start, corner)
        graphic.update_item(new)
        return True

    def release(self, event: QMouseEvent) -> bool:
        if event.button() != Qt.MouseButton.LeftButton:
            return False
        if self.whiteout:
            page, start = self.whiteout
            self.whiteout = None
            end = page.mapFromScene(self.view.mapToScene(event.position().toPoint()))
            end = QPointF(min(page.rect.width(), max(0, end.x())),
                          min(page.rect.height(), max(0, end.y())))
            box = QRectF(start, end).normalized()
            if min(box.width(), box.height()) >= 4:
                self.place(page, start, box)
            return True
        if self.drag:
            self.move(event)
            graphic, old, _, _ = self.drag
            self.drag = None
            if old != graphic.item:
                self.stack.push(ChangeItem(self.model, old, graphic.item))
            return True
        return False

    def double_click(self, event: QMouseEvent) -> bool:
        graphic = self._graphic_at(event)
        if (event.button() == Qt.MouseButton.LeftButton and self.tools.kind is None
                and self.editor is None and graphic and graphic.item.kind in TEXT_KINDS):
            self.drag = None
            self.select(graphic)
            self.edit_text(graphic)
            return True
        return False

    def key(self, event: QKeyEvent) -> bool:
        if self.editor:
            return False
        if self.signatures.hotkey(event):
            return True
        if event.key() == Qt.Key.Key_Escape:
            if self.drag:
                graphic, old, _, _ = self.drag
                graphic.update_item(old)
            self.drag = self.whiteout = None
            self.tools.clear_tool()
            self.select(None)
            return True
        if event.key() == Qt.Key.Key_Delete and self.selected():
            self.stack.push(RemoveItems(self.model, [graphic.item.id for graphic in self.selected()]))
            self.tools.sync_selection()
            return True
        return False

    def shortcut_override(self, event: QEvent) -> bool:
        if self.editor is not None and event.key() in (Qt.Key.Key_Z, Qt.Key.Key_Y):
            event.accept()
            return True
        return False

    def place(self, page: "PageItem", point: QPointF, box: QRectF | None = None) -> None:
        document = self.view.document
        geometry = document.geometry(page.index)
        kind = self.tools.kind
        size, color = self.tools.default_size, self.tools.default_color
        text = self.tools.today() if kind is Kind.DATE else ""
        text = self.clean_text(text)
        if box is None:
            if kind in TEXT_KINDS:
                w, h = text_size(text, size)
                box = QRectF(point.x(), point.y() - h / 2, w, h)
            else:
                box = QRectF(point.x() - MARK_SIZE / 2, point.y() - MARK_SIZE / 2, MARK_SIZE, MARK_SIZE)
        box = bounded(box, *geometry.display_size)
        if box is None or (kind is Kind.DATE and not text.strip()):
            self.message("item.no_room")
            return
        item = in_frame(OverlayItem(self.model.next_id(), kind, document.source_index(page.index),
                                    (0, 0, 1, 1), geometry.rotation, text, size, color), geometry, box)
        self.tools.clear_tool()
        if kind is Kind.TEXT:
            self.draft = OverlayGraphic(page, geometry, item, self.font)
            self.edit_text(self.draft)
        else:
            self.stack.push(AddItem(self.model, item))
            self.select(self.graphics[item.id])

    def edit_text(self, graphic: OverlayGraphic) -> None:
        graphic.editing = True
        graphic.set_selected(True)
        self.editor = TextEditor(graphic, self.finish_text)
        self.editor.setFocus()

    def finish_text(self, commit: bool) -> bool:
        editor = self.editor
        if editor is None:
            return True
        graphic = editor.parentItem()
        old = graphic.item
        new = old
        if commit:
            text = self.clean_text(editor.toPlainText())
            if text.strip():
                new = reflow(replace(old, text=text), old.frame(graphic.geometry))
                if new is None:
                    self.message("item.no_room")
                    editor.setFocus()
                    return False
        self.editor = None
        self.view.scene().removeItem(editor)
        editor.deleteLater()
        graphic.editing = False
        graphic.set_selected(True)
        if graphic is self.draft:
            self.draft = None
            graphic.dispose()
            if new.text:
                self.stack.push(AddItem(self.model, new))
                self.select(self.graphics[new.id])
        elif new != old:
            self.stack.push(ChangeItem(self.model, old, new))
        return True

    def clean_text(self, text: str) -> str:
        text, dropped = sanitize_text(text)
        if dropped:
            self.message("item.unsupported_char")
        return text

    def message(self, key: str) -> None:
        self.view.link_message.emit(tr(key))
