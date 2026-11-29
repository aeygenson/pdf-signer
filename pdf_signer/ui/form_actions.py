"""Connect form navigation, visibility, and save options to the window."""

from typing import TYPE_CHECKING, cast

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QMenu

from pdf_signer.i18n import tr

from .form_layer import FormInteraction

if TYPE_CHECKING:
    from .main_window import MainWindow
    from .save_actions import SaveActions


class FormActions:
    """Expose form actions and document-wide notices."""

    def __init__(self, window: MainWindow, saving: SaveActions) -> None:
        """Install form actions alongside the existing document commands."""
        self.window = window
        self.menu = QMenu(window)
        window.menuBar().insertMenu(window.view_menu.menuAction(), self.menu)
        for key, step, shortcut in (
            ("form.next", 1, "Tab"),
            ("form.prev", -1, "Shift+Tab"),
        ):
            action = window._action(
                key,
                lambda _checked=False, direction=step: self.forms.step(direction),
                (shortcut,),
            )
            action.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
            window.pages.addAction(action)
            self.menu.addAction(action)
        toggle = window._action(
            "form.highlight", self.toggle, checked=window.settings.form_highlight
        )
        window.view_menu.addAction(toggle)
        window.toolbar.insertAction(window.file_slot, toggle)
        flatten = window._action("form.flatten", lambda: saving.save_as(flatten=True))
        window.file_menu.insertAction(window.recent_menu.menuAction(), flatten)
        self.notice = QLabel()
        window.statusBar().addPermanentWidget(self.notice)

    @property
    def forms(self) -> FormInteraction:
        """Return the controller installed in the page view."""
        return cast(FormInteraction, self.window.pages.forms)

    def toggle(self, enabled: bool) -> None:  # noqa: FBT001  # PY-DEF-3: Qt delivers the checked state positionally.
        """Store the highlight preference and update existing items."""
        self.window.settings.form_highlight = enabled
        self.forms.restyle()
        self.window.save_settings()

    def retranslate(self) -> None:
        """Refresh labels and availability for the active document."""
        document = self.window.document
        forms = document.forms if document else None
        available = forms is not None and forms.has_fields()
        self.menu.setTitle(tr("form.menu"))
        for key in ("form.next", "form.prev", "form.highlight"):
            action = self.window.actions[key]
            action.setEnabled(available)
        self.window.actions["form.flatten"].setEnabled(
            forms is not None and (available or forms.xfa)
        )
        notice = forms.notice if forms else None
        self.notice.setText(tr(notice) if notice else "")
        self.notice.setVisible(bool(notice))
        self.forms.restyle()
