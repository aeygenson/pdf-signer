"""Show and activate PDF links from the page scene."""

from html import escape
from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF, QUrl
from PySide6.QtGui import QDesktopServices

from pdf_signer.core.links import PageLink
from pdf_signer.i18n import tr

if TYPE_CHECKING:
    from .page_view import PageView


class PageLinks:
    """Resolve links within one displayed PDF page."""

    def __init__(self, view: PageView, index: int) -> None:
        """Associate the link handler with a view and display page."""
        self.view = view
        self.index = index
        self.links: list[PageLink] | None = None

    def at(self, point: QPointF) -> PageLink | None:
        """Find the page link at the local point."""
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
        """Return the escaped external address for the tooltip."""
        return f"<qt>{escape(link.address)}</qt>" if link.address else ""

    def activate(self, link: PageLink) -> None:
        """Follow an internal destination or open an allowed external URL."""
        if link.destination is not None:
            self.view.go_to(link.destination)
            return
        url = QUrl(link.address or "", QUrl.ParsingMode.StrictMode)
        scheme = url.scheme()
        valid_target = (
            bool(url.host()) if scheme in ("http", "https") else scheme == "mailto"
        )
        if not url.isValid() or not valid_target:
            self.view.link_message.emit(tr("link.blocked"))
        elif not QDesktopServices.openUrl(url):
            self.view.link_message.emit(tr("link.failed"))
