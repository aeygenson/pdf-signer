"""Build the scan dialog's slider and radio controls."""

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from pdf_signer.i18n import tr

from .scan_preview import ScanPreview

if TYPE_CHECKING:
    from .scan_dialog import ScanDialog

type ScanLabels = list[tuple[QLabel | QPushButton | QRadioButton, str]]


def scan_slider(low: int, high: int) -> QSlider:
    """Build a horizontal slider with a zero starting value."""
    slider = QSlider(Qt.Orientation.Horizontal)
    slider.setRange(low, high)
    slider.setValue(0)
    return slider


def control_row(*widgets: QWidget) -> QHBoxLayout:
    """Lay out the widgets in order."""
    row = QHBoxLayout()
    for widget in widgets:
        row.addWidget(widget)
    return row


def build_scan_form(dialog: ScanDialog, person_id: str) -> QFormLayout:
    """Build the ink extraction and library destination controls."""
    dialog.angle = QDoubleSpinBox(
        minimum=-15, maximum=15, singleStep=0.5, decimals=1, suffix=tr("scan.degrees")
    )
    dialog.angle_slider = scan_slider(-30, 30)
    dialog.angle_slider.valueChanged.connect(
        lambda value: dialog.angle.setValue(value / 2)
    )
    dialog.angle.valueChanged.connect(dialog.angle_changed)
    dialog.sensitivity = scan_slider(-50, 50)
    dialog.sensitivity.valueChanged.connect(dialog.schedule)
    dialog.ink = QButtonGroup(dialog)
    dialog.kind = QButtonGroup(dialog)
    colors = choice_row(
        dialog.ink, ("scan.keep", "tool.black", "tool.blue"), dialog._labels
    )
    kinds = choice_row(dialog.kind, ("sig.signature", "sig.initials"), dialog._labels)
    dialog.ink.idToggled.connect(
        lambda _, checked: dialog.schedule() if checked else None
    )
    dialog.person = QComboBox()
    for person in dialog.library.people():
        dialog.person.addItem(dialog.library.person_name(person), person.id)
    dialog.person.setCurrentIndex(dialog.person.findData(person_id))
    dialog.name = QLineEdit(tr("scan.default_label"), maxLength=60)
    dialog.name.textChanged.connect(dialog.check_add)
    form = QFormLayout()
    form.addRow(
        dialog._label("scan.angle"), control_row(dialog.angle_slider, dialog.angle)
    )
    form.addRow(
        dialog._label("scan.background"),
        control_row(
            dialog.sensitivity,
            dialog._button("scan.auto", lambda: dialog.sensitivity.setValue(0)),
        ),
    )
    form.addRow(dialog._label("tool.color"), colors)
    form.addRow(dialog._label("typed.kind"), kinds)
    form.addRow(dialog._label("typed.person"), dialog.person)
    form.addRow(dialog._label("typed.name"), dialog.name)
    return form


def build_scan_previews(dialog: ScanDialog) -> QHBoxLayout:
    """Build the checkerboard and white cutout previews."""
    dialog.checkerboard = ScanPreview(checkerboard=True)
    dialog.white = ScanPreview(checkerboard=False)
    previews = QHBoxLayout()
    for key, preview in (
        ("scan.checkerboard", dialog.checkerboard),
        ("scan.white", dialog.white),
    ):
        column = QVBoxLayout()
        column.addWidget(dialog._label(key))
        column.addWidget(preview)
        previews.addLayout(column, 1)
    return previews


def build_scan_footer(dialog: ScanDialog) -> QHBoxLayout:
    """Build the item counter and add or close controls."""
    dialog.count = QLabel()
    dialog.add_button = dialog._button("typed.add", dialog.add_item)
    dialog.add_button.setEnabled(False)
    footer = QHBoxLayout()
    footer.addWidget(dialog.count)
    footer.addStretch()
    footer.addWidget(dialog.add_button)
    footer.addWidget(dialog._button("library.close", dialog.reject))
    return footer


def choice_row(
    group: QButtonGroup, keys: tuple[str, ...], labels: ScanLabels
) -> QHBoxLayout:
    """Build a radio group and register its labels for translation."""
    row = QHBoxLayout()
    for index, key in enumerate(keys):
        button = QRadioButton()
        group.addButton(button, index)
        row.addWidget(button)
        labels.append((button, key))
    group.button(0).setChecked(True)
    return row
