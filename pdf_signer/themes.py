"""Apply the application's light, dark, or system Qt palette."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication


def _update_palette(app: QApplication, scheme: Qt.ColorScheme) -> None:
    palette = app.style().standardPalette()
    dark = scheme == Qt.ColorScheme.Dark
    colors = {
        "Window": ("#f0f1f3", "#25272a"),
        "Base": ("#ffffff", "#191b1e"),
        "AlternateBase": ("#e5e7eb", "#303337"),
        "Button": ("#f0f1f3", "#303337"),
        "Text": ("#1d2025", "#f1f2f4"),
        "WindowText": ("#1d2025", "#f1f2f4"),
        "ButtonText": ("#1d2025", "#f1f2f4"),
        "PlaceholderText": ("#626974", "#aaafb6"),
        "Highlight": ("#225eaa", "#225eaa"),
        "HighlightedText": ("#ffffff", "#ffffff"),
        "ToolTipBase": ("#ffffff", "#303337"),
        "ToolTipText": ("#1d2025", "#f1f2f4"),
    }
    for role, pair in colors.items():
        palette.setColor(getattr(QPalette.ColorRole, role), QColor(pair[dark]))
    for role in ("Text", "WindowText", "ButtonText"):
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            getattr(QPalette.ColorRole, role),
            QColor("#8d9199" if dark else "#707783"),
        )
    app.setPalette(palette)


def apply_theme(app: QApplication, mode: str) -> None:
    """Set the application palette and track system palette changes."""
    hints = app.styleHints()
    if not app.property("pdfSignerThemeConnected"):
        app.setStyle("Fusion")
        hints.colorSchemeChanged.connect(lambda scheme: _update_palette(app, scheme))
        app.setProperty("pdfSignerThemeConnected", True)  # noqa: FBT003  # PY-DEF-3: Qt's property value is positional-only.
    if mode == "system":
        hints.unsetColorScheme()
        scheme = hints.colorScheme()
    else:
        scheme = Qt.ColorScheme.Dark if mode == "dark" else Qt.ColorScheme.Light
        hints.setColorScheme(scheme)
    _update_palette(app, scheme)
