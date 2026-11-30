from collections.abc import Callable

import pytest
from PySide6.QtGui import QAction, QKeySequence
from pytestqt.qtbot import QtBot

from pdf_signer.settings import Settings
from pdf_signer.ui.main_window import MainWindow
from pdf_signer.ui.shortcuts import _STANDARD, sequences


@pytest.mark.usefixtures("qapp")
def test_open_includes_standard_bindings_and_literal() -> None:
    bindings = sequences("open", ("Ctrl+O",))
    assert QKeySequence("Ctrl+O") in bindings
    assert all(
        binding in bindings
        for binding in QKeySequence.keyBindings(QKeySequence.StandardKey.Open)
    )


@pytest.mark.usefixtures("qapp")
def test_standard_bindings_come_first_and_keep_distinct_literals(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def bindings(key: QKeySequence.StandardKey) -> list[QKeySequence]:
        if key == QKeySequence.StandardKey.Open:
            return [QKeySequence("Meta+O"), QKeySequence("Meta+O")]
        return [QKeySequence("Ctrl+Shift+Z")]

    monkeypatch.setattr(QKeySequence, "keyBindings", bindings)
    assert sequences("open", ("Ctrl+O",)) == [
        QKeySequence("Meta+O"),
        QKeySequence("Ctrl+O"),
    ]
    assert sequences("redo", ("Ctrl+Y", "Ctrl+Shift+Z")) == [
        QKeySequence("Ctrl+Shift+Z"),
        QKeySequence("Ctrl+Y"),
    ]
    assert sequences("other", ("F8", "")) == [QKeySequence("F8")]
    assert sequences("other", ()) == []


def test_window_actions_cover_standard_keys_and_keep_literals(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    literals: dict[str, tuple[str, ...]] = {}
    original = MainWindow._action

    def record(
        window: MainWindow,
        key: str,
        handler: Callable[..., object],
        shortcuts: tuple[str, ...] = (),
        *,
        checked: bool | None = None,
    ) -> QAction:
        literals[key] = shortcuts
        return original(window, key, handler, shortcuts, checked=checked)

    monkeypatch.setattr(MainWindow, "_action", record)
    window = MainWindow(Settings(language="en"))
    qtbot.addWidget(window)
    assert _STANDARD.keys() <= window.actions.keys()
    for key, shortcuts in literals.items():
        assert all(
            QKeySequence(shortcut) in window.actions[key].shortcuts()
            for shortcut in shortcuts
        ), key
