from dataclasses import replace
from datetime import date

import pytest
from PySide6.QtGui import QUndoStack

from pdf_signer.core.datefmt import PRESETS, format_date, validate_pattern
from pdf_signer.core.fonts import has_glyph, overlay_font_path, text_width
from pdf_signer.core.geometry import PageGeometry
from pdf_signer.core.overlay import (
    Kind,
    OverlayItem,
    OverlayModel,
    line_height,
    sanitize_text,
    text_size,
)
from pdf_signer.core.undo import AddItem, ChangeItem, RemoveItems


def test_date_presets() -> None:
    day = date(2026, 11, 28)
    assert [format_date(day, key, "en") for key in PRESETS] == [
        "2026-11-28",
        "28.11.2026",
        "11/28/2026",
        "28 ноября 2026",
        "November 28, 2026",
    ]
    day = date(2026, 1, 5)
    assert format_date(day, "iso", "en") == "2026-01-05"
    assert format_date(day, "long_ru", "en") == "5 января 2026"
    assert format_date(day, "long_en", "ru") == "January 5, 2026"


@pytest.mark.parametrize(
    ("pattern", "language", "expected"),
    [
        ("DD/MM/YY", "en", "28/11/26"),
        ("ДД/ММ/ГГ", "ru", "28/11/26"),  # noqa: RUF001  # PY-PRJ-3: Preserve the Cyrillic or typographic test data.
        ("YYYY.MM.DD", "en", "2026.11.28"),
        ("MMMM", "en", "November"),
        ("ММММ", "ru", "ноября"),  # noqa: RUF001  # PY-PRJ-3: Preserve the Cyrillic or typographic test data.
    ],
)
def test_custom_date(pattern: str, language: str, expected: str) -> None:
    assert validate_pattern(pattern)
    assert format_date(date(2026, 11, 28), f"custom:{pattern}", language) == expected


@pytest.mark.parametrize("pattern", ["", "no tokens", "x" * 39 + "DD"])
def test_invalid_date_pattern(pattern: str) -> None:
    assert not validate_pattern(pattern)
    for fmt in ("unknown", f"custom:{pattern}"):
        assert format_date(date(2026, 11, 28), fmt, "en") == "2026-11-28"


def test_font_metrics_and_sanitizing() -> None:
    assert overlay_font_path().is_file()
    assert all(has_glyph(ch) for ch in "Привет")
    assert text_size("Hi\nПривет", 14) == (  # noqa: RUF001  # PY-PRJ-3: Preserve the Cyrillic or typographic test data.
        text_width("Привет", 14),
        2 * line_height(14),
    )
    assert sanitize_text("e\u0301\nПривет\t\U0010ffff") == ("é\nПривет", True)  # noqa: RUF001  # PY-PRJ-3: Preserve the Cyrillic or typographic test data.
    assert sanitize_text("a" * 501) == ("a" * 500, True)
    assert sanitize_text("a\n" * 20 + "b") == ("\n".join(["a"] * 20), True)


@pytest.mark.parametrize("turn", [0, 90, 180, 270])
def test_item_frame(turn: int) -> None:
    page = PageGeometry(410, 625, 90)
    item = OverlayItem(1, Kind.WHITEOUT, 0, (40, 123, 60, 260), turn)
    frame = item.frame(page)
    assert frame.rect_to_canonical(frame.rect_to_display(item.rect)) == item.rect


def test_item_commands() -> None:
    model = OverlayModel()
    stack = QUndoStack()
    old = OverlayItem(model.next_id(), Kind.TEXT, 0, (10, 20, 50, 45), text="Hello")
    other = replace(old, id=model.next_id())
    add = AddItem(model, old)
    add.redo()
    add.redo()
    assert model.items_on(0) == [old]
    add.undo()
    add.undo()
    stack.push(add)
    stack.push(AddItem(model, other))
    stack.setClean()
    changes = [
        replace(old, rect=(20, 30, 60, 55)),
        replace(old, size=20, rect=(10, 20, 80, 60)),
        replace(old, text="Hello\nПривет", rect=(10, 20, 90, 70)),  # noqa: RUF001  # PY-PRJ-3: Preserve the Cyrillic or typographic test data.
        replace(old, color="blue"),
    ]
    for new in changes:
        stack.push(ChangeItem(model, old, new))
        assert model.get(old.id) == new
        assert not stack.isClean()
        stack.undo()
        assert model.get(old.id) == old
        assert stack.isClean()
        stack.redo()
        assert model.get(old.id) == new
        stack.undo()
    index = stack.index()
    stack.push(ChangeItem(model, old, old))
    assert stack.index() == index
    stack.push(RemoveItems(model, [other.id, old.id]))
    assert model.items_on(0) == []
    stack.undo()
    assert model.items_on(0) == [old, other]
    stack.redo()
    assert model.items_on(0) == []
    model.clear()
    assert model.next_id() > other.id


def test_model_rejects_bad_data() -> None:
    model = OverlayModel()
    item = OverlayItem(model.next_id(), Kind.WHITEOUT, 0, (0, 0, 4, 4))
    model.add(item)
    with pytest.raises(ValueError, match="Duplicate overlay id"):
        model.add(item)
    with pytest.raises(ValueError, match="Invalid overlay item"):
        model.replace(replace(item, rect=(0, 0, 0, 4)))
    assert model.get(item.id) == item
