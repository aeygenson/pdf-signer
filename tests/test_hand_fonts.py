from importlib.resources import files
from pathlib import Path

import pymupdf

from pdf_signer.library.hand_fonts import CYRILLIC, FONTS, clean_typed, fonts_for


def test_font_resources_and_coverage() -> None:
    assert 8 <= len(FONTS) <= 10
    assert len(set(CYRILLIC)) == 66
    assert sum(font.cyrillic for font in FONTS) >= 4
    root = files("pdf_signer") / "resources" / "fonts" / "handwriting"
    notices = (Path(__file__).parents[1] / "THIRD_PARTY.md").read_text()
    for font in FONTS:
        assert (root / font.family / font.path.name).is_file()
        assert "SIL OPEN FONT LICENSE" in (root / font.family / "OFL.txt").read_text()
        assert f"| {font.family} |" in notices
        face = pymupdf.Font(fontfile=str(font.path))
        assert font.cyrillic == all(
            face.has_glyph(ord(c), fallback=False) for c in CYRILLIC
        )


def test_font_filtering() -> None:
    russian = [font for font in FONTS if font.cyrillic]
    for name in ("", "Alex", "A.E."):
        assert fonts_for(name) == list(FONTS)
    for name in ("Алекс", "Alex Алекс", "А.Э.", "Ёлкина-Щукина", "Е\u0308лкина"):  # noqa: RUF001  # PY-PRJ-3: Preserve the Cyrillic or typographic test data.
        assert fonts_for(name) == russian
    assert fonts_for("日本") == []
    assert clean_typed(" Е\u0308лкина\r\n\tА.\x00 ") == "Ёлкина  А."  # noqa: RUF001  # PY-PRJ-3: Preserve the Cyrillic or typographic test data.
