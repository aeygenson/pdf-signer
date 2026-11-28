from pathlib import Path

from PySide6.QtCore import QSignalBlocker, QTimer, Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPushButton, QRadioButton, QScrollArea, QSlider, QSpinBox, QVBoxLayout,
)

from ..core.document import PdfDocument
from ..i18n import tr, translator
from ..library.from_scan import Cutout, cut_png
from ..library.imaging import ink_image
from ..library.model import INITIALS, SIGNATURE, LibraryError, clean_name
from ..library.scan_source import OpenDocumentSheet, ScanError, image_file_patterns, load_sheet, pdf_page_count
from ..library.store import Library
from .scan_preview import ScanPreview
from .scan_view import ScanView


class ScanDialog(QDialog):
    def __init__(self, library: Library, person_id: str, parent=None) -> None:
        super().__init__(parent)
        self.library = library
        self._path: Path | None = None
        self._document_sheet: OpenDocumentSheet | None = None
        self._page = 0
        self._added = 0
        self._cut: Cutout | None = None
        self._labels: list[tuple[QLabel | QPushButton | QRadioButton, str]] = []
        self._timer = QTimer(self, interval=45, singleShot=True)
        self._timer.timeout.connect(self.refresh_preview)
        self.setWindowTitle(tr("scan.title"))

        self.view = ScanView()
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.view)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll.setMinimumSize(360, 245)
        self.view.selection_changed.connect(self.invalidate)
        self.view.zoom_requested.connect(self.zoom_by)

        self.page = QSpinBox(minimum=1)
        self.page.valueChanged.connect(self.change_page)
        self.page_label = self._label("scan.page")
        self.page.hide()
        self.page_label.hide()
        source = QHBoxLayout()
        for widget in (self._button("scan.open", self.open_sheet), self.page_label, self.page):
            source.addWidget(widget)
        source.addStretch()
        for key, callback in (("scan.zoom_out", lambda: self.zoom_by(.8)),
                              ("scan.zoom_in", lambda: self.zoom_by(1.25)),
                              ("scan.fit", self.fit), ("scan.reset", self.view.reset_selection)):
            source.addWidget(self._button(key, callback))

        self.angle = QDoubleSpinBox(minimum=-15, maximum=15, singleStep=.5, decimals=1, suffix="°")
        self.angle_slider = self._slider(-30, 30)
        self.angle_slider.valueChanged.connect(lambda value: self.angle.setValue(value / 2))
        self.angle.valueChanged.connect(self.angle_changed)
        self.sensitivity = self._slider(-50, 50)
        self.sensitivity.valueChanged.connect(self.schedule)
        self.ink = QButtonGroup(self)
        self.kind = QButtonGroup(self)
        colors = self._choices(self.ink, ("scan.keep", "tool.black", "tool.blue"))
        kinds = self._choices(self.kind, ("sig.signature", "sig.initials"))
        self.ink.idToggled.connect(lambda _, checked: self.schedule() if checked else None)
        self.person = QComboBox()
        for person in library.people():
            self.person.addItem(library.person_name(person), person.id)
        self.person.setCurrentIndex(self.person.findData(person_id))
        self.name = QLineEdit(tr("scan.default_label"), maxLength=60)
        self.name.textChanged.connect(self.check_add)
        form = QFormLayout()
        form.addRow(self._label("scan.angle"), self._row(self.angle_slider, self.angle))
        form.addRow(self._label("scan.background"), self._row(
            self.sensitivity, self._button("scan.auto", lambda: self.sensitivity.setValue(0))))
        form.addRow(self._label("tool.color"), colors)
        form.addRow(self._label("typed.kind"), kinds)
        form.addRow(self._label("typed.person"), self.person)
        form.addRow(self._label("typed.name"), self.name)

        self.checkerboard, self.white = ScanPreview(True), ScanPreview(False)
        previews = QHBoxLayout()
        for key, preview in (("scan.checkerboard", self.checkerboard), ("scan.white", self.white)):
            column = QVBoxLayout()
            column.addWidget(self._label(key))
            column.addWidget(preview)
            previews.addLayout(column, 1)

        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.count = QLabel()
        self.hint = self._label("scan.hint")
        self.hint.setWordWrap(True)
        self.add_button = self._button("typed.add", self.add_item)
        self.add_button.setEnabled(False)
        footer = QHBoxLayout()
        footer.addWidget(self.count)
        footer.addStretch()
        footer.addWidget(self.add_button)
        footer.addWidget(self._button("library.close", self.reject))

        layout = QVBoxLayout(self)
        layout.addLayout(source)
        layout.addWidget(self.scroll, 1)
        layout.addLayout(form)
        layout.addLayout(previews)
        layout.addWidget(self.hint)
        layout.addWidget(self.notice)
        layout.addLayout(footer)
        self.resize(790, 700)
        translator.changed.connect(self.retranslate)
        self.retranslate()

    def _label(self, key: str) -> QLabel:
        label = QLabel()
        self._labels.append((label, key))
        return label

    def _button(self, key: str, callback) -> QPushButton:
        button = QPushButton()
        button.clicked.connect(callback)
        self._labels.append((button, key))
        return button

    @staticmethod
    def _slider(low: int, high: int) -> QSlider:
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(low, high)
        slider.setValue(0)
        return slider

    @staticmethod
    def _row(*widgets) -> QHBoxLayout:
        row = QHBoxLayout()
        for widget in widgets:
            row.addWidget(widget)
        return row

    def _choices(self, group: QButtonGroup, keys: tuple[str, ...]) -> QHBoxLayout:
        row = QHBoxLayout()
        for index, key in enumerate(keys):
            button = QRadioButton()
            group.addButton(button, index)
            row.addWidget(button)
            self._labels.append((button, key))
        group.button(0).setChecked(True)
        return row

    def retranslate(self) -> None:
        self.setWindowTitle(tr("scan.title"))
        for widget, key in self._labels:
            widget.setText(tr(key))
        for index in range(self.person.count()):
            person_id = self.person.itemData(index)
            person = next((p for p in self.library.people() if p.id == person_id), None)
            if person:
                self.person.setItemText(index, self.library.person_name(person))
        self.count.setText(tr("scan.added", count=self._added))
        self.refresh_preview()

    def open_sheet(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self, tr("scan.open"), "", tr("scan.filter", images=image_file_patterns()),
            options=QFileDialog.Option.DontUseNativeDialog)
        if not filename:
            return
        path = Path(filename)
        try:
            count = pdf_page_count(path) if path.suffix.lower() == ".pdf" else 1
            sheet = load_sheet(path)
        except ScanError as error:
            self.warn(error.key)
            return
        self._path, self._document_sheet = path, None
        self._set_source(sheet, count, 0)

    def open_document(self, document: PdfDocument, index: int) -> bool:
        source = OpenDocumentSheet(document)
        try:
            sheet = source.preview(index)
        except ScanError as error:
            self.warn(error.key)
            return False
        self._path, self._document_sheet = None, source
        self._set_source(sheet, document.page_count, index)
        return True

    def _set_source(self, sheet: QImage, count: int, index: int) -> None:
        self._page = index
        with QSignalBlocker(self.page):
            self.page.setRange(1, count)
            self.page.setValue(index + 1)
        self.page.setVisible(count > 1)
        self.page_label.setVisible(count > 1)
        self.view.set_sheet(sheet)
        self.fit()

    def change_page(self, value: int) -> None:
        try:
            if self._document_sheet is not None:
                sheet = self._document_sheet.preview(value - 1)
            elif self._path is not None:
                sheet = load_sheet(self._path, value - 1)
            else:
                return
        except ScanError as error:
            with QSignalBlocker(self.page):
                self.page.setValue(self._page + 1)
            self.warn(error.key)
            return
        self._page = value - 1
        self.view.set_sheet(sheet)
        self.fit()

    def fit(self) -> None:
        self.view.fit(self.scroll.maximumViewportSize())

    def zoom_by(self, factor: float) -> None:
        self.view.set_zoom(self.view.zoom * factor)

    def angle_changed(self, value: float) -> None:
        with QSignalBlocker(self.angle_slider):
            self.angle_slider.setValue(round(value * 2))
        self.invalidate()

    def invalidate(self) -> None:
        self._cut = None
        self.schedule()

    def schedule(self) -> None:
        self._timer.start()
        self.add_button.setEnabled(False)

    def _ink(self) -> str:
        return ("keep", "black", "blue")[self.ink.checkedId()]

    def refresh_preview(self) -> None:
        self._timer.stop()
        rect = self.view.selection
        image, notice = QImage(), ""
        if not rect.isEmpty():
            if rect.width() < 20 or rect.height() < 20:
                notice = tr("scan.small_selection")
            else:
                if self._cut is None:
                    self._cut = Cutout(self.view.sheet, rect, self.angle.value())
                result = self._cut.cropped(self.sensitivity.value(), self._ink())
                if result:
                    image = ink_image(*result)
                    if self._cut.source_width(image.width()) < 400:
                        notice = tr("scan.low_res")
                else:
                    notice = tr("scan.no_ink")
        self.notice.setText(notice)
        self.checkerboard.set_image(image)
        self.white.set_image(image)
        self.check_add()

    def check_add(self) -> None:
        self.add_button.setEnabled(not self._timer.isActive() and not self.white.image.isNull()
                                   and bool(clean_name(self.name.text())))

    def warn(self, key: str) -> None:
        QMessageBox.warning(self, tr("scan.title"), tr(key))

    def add_item(self) -> None:
        if not self.add_button.isEnabled():
            return
        try:
            sheet, rect = self.view.sheet, self.view.selection
            if self._document_sheet is not None:
                sheet, rect = self._document_sheet.selection(self._page, rect)
            png = cut_png(sheet, rect, self.angle.value(), self.sensitivity.value(), self._ink())
            if png is None:
                raise ScanError("scan.no_ink")
            kind = INITIALS if self.kind.checkedId() == 1 else SIGNATURE
            self.library.add_item(self.person.currentData(), kind, png, label=self.name.text(), source="scan")
        except (LibraryError, ScanError) as error:
            self.warn(error.key)
            return
        self._added += 1
        self.count.setText(tr("scan.added", count=self._added))
