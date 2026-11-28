from pathlib import Path
from typing import cast

import pymupdf
import pytest
from conftest import PdfFactory
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter
from scan_factory import RECTS, scanned_sheet

from pdf_signer.core.bake import bake
from pdf_signer.core.document import PdfDocument
from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.save import SaveError, save_pdf
from pdf_signer.library.from_scan import cut_png
from pdf_signer.library.hand_fonts import FONTS
from pdf_signer.library.imaging import make_png
from pdf_signer.library.render_typed import render_typed


def _item(doc: PdfDocument, page: int, image: str, item_id: int = 1) -> OverlayItem:
    geometry = doc.geometry(page)
    rect = geometry.rect_to_canonical((90, 150, 210, 210))
    return OverlayItem(
        item_id,
        Kind.SIGNATURE,
        doc.source_index(page),
        rect,
        geometry.rotation,
        image=image,
    )


def _point(
    page: pymupdf.Page, pix: pymupdf.Pixmap, x: float, y: float
) -> tuple[int, ...]:
    pixel = pix.pixel(
        round(pix.width * x / page.rect.width), round(pix.height * y / page.rect.height)
    )
    return cast(tuple[int, ...], pixel)


def _compare_ink(page: pymupdf.Page, original: pymupdf.Page, image: QImage) -> float:
    matrix = pymupdf.Matrix(4, 4)
    clip = pymupdf.Rect(90, 150, 210, 210)
    actual = page.get_pixmap(matrix=matrix, clip=clip)
    unsigned = original.get_pixmap(matrix=matrix, clip=clip)
    scaled = image.scaled(
        actual.width,
        actual.height,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    expected = QImage(actual.width, actual.height, QImage.Format.Format_RGB888)
    expected.fill(QColor(*unsigned.pixel(0, 0)))
    painter = QPainter(expected)
    painter.drawImage(0, 0, scaled)
    painter.end()
    expected_data = bytes(expected.constBits())
    actual_data = actual.samples
    assert len(actual_data) == len(expected_data)
    mae = sum(
        abs(a - b) for a, b in zip(actual_data, expected_data, strict=False)
    ) / len(actual_data)
    rgba = scaled.convertToFormat(QImage.Format.Format_RGBA8888)
    alpha = bytes(rgba.constBits())[3::4]
    background = unsigned.samples
    for y in range(4, actual.height - 4, 4):
        for x in range(4, actual.width - 4, 4):
            if not any(
                any(alpha[row * actual.width + x - 3 : row * actual.width + x + 4])
                for row in range(y - 3, y + 4)
            ):
                i = (y * actual.width + x) * 3
                assert actual_data[i : i + 3] == background[i : i + 3]
    return mae


@pytest.mark.parametrize("source_kind", ["typed", "scan"])
def test_bake_displayed_rect_alpha_and_image_reuse(
    pdf_factory: PdfFactory, tmp_path: Path, source_kind: str
) -> None:
    path = pdf_factory()
    with pymupdf.open(path) as source:
        for page in source:
            rot = page.rotation
            page.set_rotation(0)
            page.draw_rect(
                page.rect, color=None, fill=(0.82, 0.86, 0.90), overlay=False
            )
            page.set_rotation(rot)
        source.saveIncr()
    original = path.read_bytes()
    doc = PdfDocument.open(path)
    if source_kind == "scan":
        sheet, _ = scanned_sheet()
        candidates = {
            f"s_{i}": cut_png(sheet, rect, -4, 0, "keep")
            for i, rect in enumerate(RECTS[:2])
        }
    else:
        names = ("Alex Eygenson", "А.Э.")  # noqa: RUF001  # PY-PRJ-3: Preserve the Cyrillic or typographic test data.
        candidates = {
            f"s_{i}": render_typed(name, FONTS[0], "blue")
            for i, name in enumerate(names)
        }
    images: dict[str, bytes] = {}
    for key, png in candidates.items():
        assert png is not None
        images[key] = png
    items = [_item(doc, row, f"s_{row % 2}", row + 1) for row in range(doc.page_count)]
    output = tmp_path / "signed.pdf"
    signed = bake(doc, items, images=images)
    second = bake(doc, items, images=images)
    save_pdf(signed, output, source=path, expected_pages=5, overwrite=False)
    assert path.read_bytes() == original
    xrefs: dict[str, int] = {}
    with (
        pymupdf.open(output) as pdf,
        pymupdf.open(path) as orig,
        pymupdf.open("pdf", second) as again,
    ):
        for row, item in enumerate(items):
            page = pdf[row]
            (info,) = page.get_image_info()
            display = pymupdf.Rect(info["bbox"]) * page.rotation_matrix
            assert tuple(display) == pytest.approx((90, 150, 210, 210), abs=2)
            ((xref, soft_mask, w, h, *_),) = page.get_images(full=True)
            assert soft_mask
            assert xrefs.setdefault(item.image, xref) == xref
            img = QImage.fromData(images[item.image], "PNG")  # type: ignore[arg-type]  # PY-TYPE-4: Qt accepts str for the PNG format.
            assert (w, h) == (img.width(), img.height())
            assert w >= 600
            pix = page.get_pixmap(matrix=pymupdf.Matrix(2, 2))
            assert (
                pix.digest == again[row].get_pixmap(matrix=pymupdf.Matrix(2, 2)).digest
            )
            old = orig[row].get_pixmap(matrix=pymupdf.Matrix(2, 2))
            assert _point(page, pix, 90, 150) == _point(page, old, 90, 150)
            assert any(
                _point(page, pix, x, y) != _point(page, old, x, y)
                for x in range(94, 208, 2)
                for y in range(154, 208, 2)
            )
            assert _compare_ink(page, orig[row], img) < 3
    assert len(set(xrefs.values())) == 2
    assert len(signed) < 600_000
    save_pdf(signed, path, source=path, expected_pages=5, overwrite=True)
    with pymupdf.open(path) as saved:
        assert saved.page_count == 5


def test_corner_colors_prove_orientation_at_every_rotation(
    pdf_factory: PdfFactory,
) -> None:
    doc = PdfDocument.open(pdf_factory())
    colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)]
    with pymupdf.open() as source:
        page = source.new_page(width=120, height=60)
        for i, color in enumerate(colors):
            x, y = (i % 2) * 60, (i // 2) * 30
            page.draw_rect(
                (x, y, x + 60, y + 30),
                color=None,
                fill=tuple(channel / 255 for channel in color),
            )
        png = page.get_pixmap(alpha=True).tobytes("png")
    items = [_item(doc, row, "s_test", row + 1) for row in range(doc.page_count)]
    with pymupdf.open("pdf", bake(doc, items, images={"s_test": png})) as result:
        for page in result:
            pix = page.get_pixmap()
            for xy, color in zip(
                ((115, 165), (185, 165), (115, 195), (185, 195)), colors, strict=False
            ):
                assert _point(page, pix, *xy) == color


@pytest.mark.parametrize("raster", [False, True])
def test_signature_with_whiteout(pdf_factory: PdfFactory, *, raster: bool) -> None:
    doc = PdfDocument.open(pdf_factory(count=1))
    png = make_png(bytes([255, 0]) * 300, 600, 1, (5, 23, 70))
    overlay = _item(doc, 0, "s_test")
    whiteout = OverlayItem(2, Kind.WHITEOUT, 0, (46, 56, 145, 76))
    data = bake(
        doc,
        [overlay, whiteout],
        images={"s_test": png},
        raster_pages=frozenset({0}) if raster else frozenset(),
    )
    with pymupdf.open("pdf", data) as result:
        assert "Signing sample" not in result[0].get_text()
        assert any(mask for _, mask, *_ in result[0].get_images())
    with pytest.raises(SaveError, match=r"save.failed"):
        bake(doc, [overlay])
