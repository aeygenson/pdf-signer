"""Combine Qt platform bindings with the existing shortcut literals."""

from typing import Final

from PySide6.QtGui import QKeySequence

_STANDARD: Final[dict[str, QKeySequence.StandardKey]] = {
    "open": QKeySequence.StandardKey.Open,
    "copy": QKeySequence.StandardKey.Copy,
    "quit": QKeySequence.StandardKey.Quit,
    "save": QKeySequence.StandardKey.Save,
    "save.as": QKeySequence.StandardKey.SaveAs,
    "undo": QKeySequence.StandardKey.Undo,
    "redo": QKeySequence.StandardKey.Redo,
    "find": QKeySequence.StandardKey.Find,
    "find_next": QKeySequence.StandardKey.FindNext,
    "find_previous": QKeySequence.StandardKey.FindPrevious,
    "zoom_in": QKeySequence.StandardKey.ZoomIn,
    "zoom_out": QKeySequence.StandardKey.ZoomOut,
}


def sequences(key: str, literals: tuple[str, ...]) -> list[QKeySequence]:
    """Return distinct bindings with platform shortcuts first."""
    standard = _STANDARD.get(key)
    bindings = QKeySequence.keyBindings(standard) if standard is not None else []
    unique: dict[str, QKeySequence] = {}
    for binding in (*bindings, *(QKeySequence(literal) for literal in literals)):
        text = binding.toString(QKeySequence.SequenceFormat.PortableText)
        if text:
            unique.setdefault(text, binding)
    return list(unique.values())
