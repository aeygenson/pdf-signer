import pytest
from PySide6.QtGui import QImage

from pdf_signer.library.hand_fonts import FONTS, fonts_for
from pdf_signer.library.imaging import alpha_bbox
from pdf_signer.library.render_typed import render_typed


@pytest.mark.parametrize(
    "name",
    ["Alex Eygenson", "A.E.", "Алекс Эйгенсон", "А.Э.", "Ёлкина-Щукина"],  # noqa: RUF001  # PY-PRJ-3: Preserve the Cyrillic or typographic test data.
)
def test_typed_render(name: str) -> None:
    for font in fonts_for(name):
        for color, rgb in (("black", (0, 0, 0)), ("blue", (10, 33, 115))):
            png = render_typed(name, font, color)
            assert png is not None
            decoded = QImage.fromData(png, "PNG")  # type: ignore[arg-type]  # PY-TYPE-4: Qt accepts str for the PNG format.
            image = decoded.convertToFormat(QImage.Format.Format_RGBA8888)
            w, h = image.width(), image.height()
            assert 600 <= w <= 4000
            data = bytes(image.constBits())
            assert alpha_bbox(data[3::4], w, h) == (4, 4, w - 4, h - 4)
            for channel, value in enumerate(rgb):
                assert data[channel::4] == bytes([value]) * (w * h)
            for char in set(name) - {" "}:
                assert render_typed(char, font, color, width=420)
            assert render_typed("\ue000", font, color) is None


def test_render_empty_and_preview() -> None:
    for font in FONTS:
        assert render_typed(" \t", font, "black") is None
        png = render_typed("Alex", font, "black", width=420)
        assert png is not None
        preview = QImage.fromData(png, "PNG")  # type: ignore[arg-type]  # PY-TYPE-4: Qt accepts str for the PNG format.
        assert 400 <= preview.width() <= 445
        png = render_typed(".", font, "black")
        assert png is not None
        dot = QImage.fromData(png, "PNG")  # type: ignore[arg-type]  # PY-TYPE-4: Qt accepts str for the PNG format.
        assert dot.width() >= 600
