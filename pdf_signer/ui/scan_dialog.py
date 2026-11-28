"""Select and save an ink cutout from an image or PDF page."""

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QSignalBlocker, Qt, QTimer
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from pdf_signer.core.document import PdfDocument
from pdf_signer.i18n import tr, translator
from pdf_signer.library.from_scan import Cutout, cut_png
from pdf_signer.library.imaging import ink_image
from pdf_signer.library.model import INITIALS, SIGNATURE, LibraryError, clean_name
from pdf_signer.library.scan_source import (
    OpenDocumentSheet,
    ScanError,
    image_file_patterns,
    load_sheet,
    pdf_page_count,
)
from pdf_signer.library.store import Library

from .scan_controls import build_scan_footer, build_scan_form, build_scan_previews
from .scan_preview import ScanPreview
from .scan_view import ScanView


class ScanDialog(QDialog):
    """Preview extracted ink and add it to the signature library."""

    angle: QDoubleSpinBox
    angle_slider: QSlider
    sensitivity: QSlider
    ink: QButtonGroup
    kind: QButtonGroup
    person: QComboBox
    name: QLineEdit
    checkerboard: ScanPreview
    white: ScanPreview
    count: QLabel
    add_button: QPushButton

    def __init__(
        self, library: Library, person_id: str, parent: QWidget | None = None
    ) -> None:
        """Build the scan controls and initialize the preview timer."""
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
        self._scroll_area = QScrollArea()
        self._scroll_area.setWidget(self.view)
        self._scroll_area.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._scroll_area.setMinimumSize(360, 245)
        self.view.selection_changed.connect(self.invalidate)
        self.view.zoom_requested.connect(self.zoom_by)

        self.page = QSpinBox(minimum=1)
        self.page.valueChanged.connect(self.change_page)
        self.page_label = self._label("scan.page")
        self.page.hide()
        self.page_label.hide()
        source = QHBoxLayout()
        for widget in (
            self._button("scan.open", self.open_sheet),
            self.page_label,
            self.page,
        ):
            source.addWidget(widget)
        source.addStretch()
        for key, callback in (
            ("scan.zoom_out", lambda: self.zoom_by(0.8)),
            ("scan.zoom_in", lambda: self.zoom_by(1.25)),
            ("scan.fit", self.fit),
            ("scan.reset", self.view.reset_selection),
        ):
            source.addWidget(self._button(key, callback))

        form = build_scan_form(self, person_id)
        previews = build_scan_previews(self)

        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.hint = self._label("scan.hint")
        self.hint.setWordWrap(True)
        footer = build_scan_footer(self)

        layout = QVBoxLayout(self)
        layout.addLayout(source)
        layout.addWidget(self._scroll_area, 1)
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

    def _button(self, key: str, callback: Callable[[], None]) -> QPushButton:
        button = QPushButton()
        button.clicked.connect(callback)
        self._labels.append((button, key))
        return button

    def retranslate(self) -> None:
        """Refresh scan controls and person labels in the current language."""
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
        """Choose a scan file and load its initial page."""
        filename, _ = QFileDialog.getOpenFileName(
            self,
            tr("scan.open"),
            "",
            tr("scan.filter", images=image_file_patterns()),
            options=QFileDialog.Option.DontUseNativeDialog,
        )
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
        """Use the current PDF page as the cutout source."""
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
        """Load another source page and update the selection."""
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
        """Fit the scan inside the available viewport."""
        self.view.fit(self._scroll_area.maximumViewportSize())

    def zoom_by(self, factor: float) -> None:
        """Scale the scan view by the supplied factor."""
        self.view.set_zoom(self.view.zoom * factor)

    def angle_changed(self, value: float) -> None:
        """Synchronize rotation controls and refresh the cutout."""
        with QSignalBlocker(self.angle_slider):
            self.angle_slider.setValue(round(value * 2))
        self.invalidate()

    def invalidate(self) -> None:
        """Discard the cached selection and schedule a preview refresh."""
        self._cut = None
        self.schedule()

    def schedule(self) -> None:
        """Queue a preview refresh after the current input settles."""
        self._timer.start()
        self.add_button.setEnabled(False)

    def _ink(self) -> str:
        return ("keep", "black", "blue")[self.ink.checkedId()]

    def refresh_preview(self) -> None:
        """Show the current processed ink against both preview backgrounds."""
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
        """Enable adding when the current selection and label are valid."""
        self.add_button.setEnabled(
            not self._timer.isActive()
            and not self.white.image.isNull()
            and bool(clean_name(self.name.text()))
        )

    def warn(self, key: str) -> None:
        """Display the translated scan warning."""
        QMessageBox.warning(self, tr("scan.title"), tr(key))

    def add_item(self) -> None:
        """Encode the selected ink and save it to the chosen library group."""
        if not self.add_button.isEnabled():
            return
        try:
            sheet, rect = self.view.sheet, self.view.selection
            if self._document_sheet is not None:
                sheet, rect = self._document_sheet.selection(self._page, rect)
            png = cut_png(
                sheet, rect, self.angle.value(), self.sensitivity.value(), self._ink()
            )
            if png is None:
                raise ScanError("scan.no_ink")  # noqa: TRY301  # PY-ERR-8: Reuse the existing translated dialog warning path.
            kind = INITIALS if self.kind.checkedId() == 1 else SIGNATURE
            self.library.add_item(
                self.person.currentData(),
                kind,
                png,
                label=self.name.text(),
                source="scan",
            )
        except (LibraryError, ScanError) as error:
            self.warn(error.key)
            return
        self._added += 1
        self.count.setText(tr("scan.added", count=self._added))
