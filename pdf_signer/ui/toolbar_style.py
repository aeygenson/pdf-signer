"""Apply toolbar preferences and keep action icons in sync with the theme."""

from typing import TYPE_CHECKING, Final

from PySide6.QtCore import QEvent, QObject, Qt, Slot
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication

from pdf_signer.i18n import tr

from .icons import IconColors, make_icon

if TYPE_CHECKING:
    from .main_window import MainWindow

_STYLES: Final = {
    "icons": Qt.ToolButtonStyle.ToolButtonIconOnly,
    "icons_text": Qt.ToolButtonStyle.ToolButtonTextUnderIcon,
    "text": Qt.ToolButtonStyle.ToolButtonTextOnly,
}


class ToolbarStyle(QObject):
    """Coordinate the toolbar buttons and shared menu actions."""

    def __init__(self, window: MainWindow) -> None:
        """Watch the application palette and toolbar style."""
        super().__init__(window)
        self._window = window
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)
        window.toolbar.toolButtonStyleChanged.connect(self._set_signature_style)

    def apply(self) -> None:
        """Apply the current toolbar preference."""
        style = _STYLES.get(self._window.settings.toolbar_style, _STYLES["icons"])
        self._window.toolbar.setToolButtonStyle(style)
        self._set_signature_style(style)

    @Slot(Qt.ToolButtonStyle)
    def _set_signature_style(self, style: Qt.ToolButtonStyle) -> None:
        self._window.editing.signature_menu.button.setToolButtonStyle(style)

    def refresh(self) -> None:
        """Refresh palette colours, translated tooltips, and toolbar style."""
        window = self._window
        colors = IconColors.from_palette(QApplication.palette())
        for key, action in window.actions.items():
            action.setIcon(make_icon(key, colors))
            name = action.text().replace("&", "").removesuffix(" ▾").rstrip("…")
            shortcut = action.shortcut().toString(
                QKeySequence.SequenceFormat.NativeText
            )
            tooltip = f"{name} ({shortcut})" if shortcut else name
            description = action.statusTip()
            action.setToolTip(f"{tooltip}\n{description}" if description else tooltip)
        signature = window.editing.signature_menu.button
        signature.setIcon(make_icon("signature", colors))
        signature.setToolTip(tr("tool.signature"))
        zoom = window.zoom_status
        zoom.setMinimumWidth(
            zoom.fontMetrics().horizontalAdvance(tr("zoom_status", percent=9999))
        )
        self.apply()

    def eventFilter(self, _watched: QObject, event: QEvent) -> bool:  # noqa: N802  # PY-NAME-6: Qt override.
        """Refresh icons on application palette changes and pass the event on."""
        if event.type() == QEvent.Type.ApplicationPaletteChange:
            self.refresh()
        return False
