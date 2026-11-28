from html import escape
from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF, QUrl
from PySide6.QtGui import QDesktopServices

from ..core.links import PageLink
from ..i18n import tr

if TYPE_CHECKING:
    from .page_view import PageView


class PageLinks:
    def __init__(self, view: "PageView", index: int) -> None:
        self.view = view
        self.index = index
        self.links: list[PageLink] | None = None

    def at(self, point: QPointF) -> PageLink | None:
        document = self.view.document
        if document is None:
            return None
        if self.links is None:
            self.links = document.links(self.index)
        x, y = document.geometry(self.index).to_canonical(point.x(), point.y())
        for link in self.links:
            left, top, right, bottom = link.rect
            if left <= x <= right and top <= y <= bottom:
                return link
        return None

    @staticmethod
    def tooltip(link: PageLink) -> str:
        return f"<qt>{escape(link.address)}</qt>" if link.address else ""

    def activate(self, link: PageLink) -> None:
        if link.destination is not None:
            self.view.go_to(link.destination)
            return
        url = QUrl(link.address or "", QUrl.ParsingMode.StrictMode)
        scheme = url.scheme()
        valid_target = (bool(url.host()) if scheme in ("http", "https")
                        else scheme == "mailto")
        if not url.isValid() or not valid_target:
            self.view.link_message.emit(tr("link.blocked"))
        elif not QDesktopServices.openUrl(url):
            self.view.link_message.emit(tr("link.failed"))
