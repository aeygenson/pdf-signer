from collections.abc import Callable

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QWidget

from ..core.search import SearchHit
from ..i18n import tr, translator
from .page_view import PageView


class SearchBar(QWidget):
    def __init__(self, pages: PageView, search: Callable[[str], list[SearchHit]]) -> None:
        super().__init__()
        self.pages = pages
        self.search = search
        self.results: list[tuple[int, QRectF]] = []
        self.current = -1
        self.query = ""
        layout = QHBoxLayout(self)
        self.input = QLineEdit()
        self.count = QLabel()
        self.previous = QPushButton("↑")
        self.next = QPushButton("↓")
        self.dismiss = QPushButton("×")
        for widget in (self.input, self.count, self.previous, self.next, self.dismiss):
            layout.addWidget(widget)
        for button in (self.previous, self.next, self.dismiss):
            button.setAutoDefault(False)
            button.setDefault(False)
        self.input.returnPressed.connect(lambda: self.move(1))
        self.previous.clicked.connect(lambda: self.move(-1))
        self.next.clicked.connect(lambda: self.move(1))
        self.dismiss.clicked.connect(self.clear_and_hide)
        self.escape = QShortcut("Esc", self, self.clear_and_hide,
                                context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        translator.changed.connect(self.retranslate)
        self.retranslate()
        self.hide()

    def retranslate(self) -> None:
        self.input.setPlaceholderText(tr("find_hint"))
        self.input.setAccessibleName(tr("find_hint"))
        for button, label in ((self.previous, tr("find_previous")), (self.next, tr("find_next")),
                              (self.dismiss, tr("close"))):
            button.setToolTip(label)
            button.setAccessibleName(label)
        if self.results:
            text = tr("find_count", current=self.current + 1, total=len(self.results))
        else:
            text = tr("find_empty") if self.query.strip() else ""
        self.count.setText(text)

    def activate(self) -> None:
        self.show()
        self.input.setFocus()
        self.input.selectAll()

    def clear(self) -> None:
        self.pages.show_hits([])
        self.results.clear()
        self.query = ""
        self.current = -1
        self.retranslate()

    def clear_and_hide(self) -> None:
        self.clear()
        self.hide()
        self.pages.setFocus()

    def move(self, step: int) -> None:
        if not self.isVisible():
            self.activate()
            return
        query = self.input.text()
        if query != self.query:
            self.query = query
            self.results = self.pages.show_hits(self.search(query))
            self.current = 0 if step < 0 else -1
        if self.results:
            self.current = (self.current + step) % len(self.results)
            self.pages.go_to(*self.results[self.current])
        self.retranslate()
