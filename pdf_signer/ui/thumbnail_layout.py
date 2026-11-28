"""Size the main window's thumbnail pane and track its saved width."""

from typing import TYPE_CHECKING

from pdf_signer.settings import THUMBNAIL_MAX, THUMBNAIL_MIN

if TYPE_CHECKING:
    from .main_window import MainWindow


def preferred_thumbnail_width(window: MainWindow) -> int:
    """Return the saved pane width or derive it from the icon size."""
    return window.settings.thumbnail_width or window.thumbnails.width_for_edge(
        window.settings.thumbnail_size
    )


def set_thumbnail_width(window: MainWindow, width: int) -> None:
    """Apply a pane width while keeping the document pane visible."""
    window.splitter.setSizes([width, max(1, window.splitter.width() - width)])


def remember_thumbnail_width(window: MainWindow) -> None:
    """Record the current pane visibility and thumbnail size."""
    width = window.splitter.sizes()[0]
    window.settings.thumbnails_visible = width > 0
    window.actions["thumbnails"].setChecked(width > 0)
    if width:
        window.settings.thumbnail_width = width
        window.settings.thumbnail_size = window.thumbnails.view.iconSize().width()


def toggle_thumbnails(window: MainWindow, *, enabled: bool) -> None:
    """Show or hide the thumbnail pane and save its state."""
    set_thumbnail_width(window, preferred_thumbnail_width(window) if enabled else 0)
    remember_thumbnail_width(window)
    window.save_settings()


def resize_thumbnails(window: MainWindow, delta: int) -> None:
    """Resize the thumbnail pane within the supported limits."""
    size = max(
        THUMBNAIL_MIN, min(THUMBNAIL_MAX, window.settings.thumbnail_size + delta)
    )
    set_thumbnail_width(window, window.thumbnails.width_for_edge(size))
    remember_thumbnail_width(window)
    window.save_settings()
