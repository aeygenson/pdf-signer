from pathlib import Path

import pymupdf
from scan_factory import RECTS, scanned_sheet

from pdf_signer.core.bake import bake
from pdf_signer.core.document import PdfDocument
from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.save import save_pdf
from pdf_signer.library.from_scan import cut_png
from pdf_signer.library.hand_fonts import fonts_for
from pdf_signer.library.model import SIGNATURE
from pdf_signer.library.render_typed import render_typed
from pdf_signer.library.store import Library


def _store_signatures() -> Library:
    library = Library()
    for text in ("Alex Smith", "Иван Петров"):
        font, *_ = fonts_for(text)
        png = render_typed(text, font, "blue")
        assert png is not None
        library.add_item("p_me", SIGNATURE, png, label=text, source="typed")
    sheet, _ = scanned_sheet()
    scan = cut_png(sheet, RECTS[0], 4, 0, "blue")
    assert scan is not None
    library.add_item("p_me", SIGNATURE, scan, label="Scanned", source="scan")
    return library


def test_reopened_signatures_bake_with_transparent_paper(tmp_path: Path) -> None:
    library = _store_signatures()
    reopened = Library()
    assert len(reopened.items()) == 3
    assert reopened.items() == library.items()
    images = {item.id: reopened.png_bytes(item.id) for item in reopened.items()}
    assert images == {item.id: library.png_bytes(item.id) for item in library.items()}

    with pymupdf.open() as pdf:
        page = pdf.new_page(width=320, height=300)
        page.draw_rect(page.rect, fill=(0.8, 0.7, 0.6), color=None)
        background = page.get_pixmap()
        items = [
            OverlayItem(
                i, Kind.SIGNATURE, 0, (40, 80 * i - 50, 240, 80 * i), image=item_id
            )
            for i, item_id in enumerate(images, start=1)
        ]
        data = bake(PdfDocument(pdf), items, images=images)
    target = tmp_path / "signatures.pdf"
    save_pdf(data, target, source=None, expected_pages=1, overwrite=False)
    with pymupdf.open(target) as saved:
        page = saved[0]
        assert len(page.get_images()) == 3
        assert all(mask for _, mask, *_ in page.get_images())
        pix = page.get_pixmap()
        for item in items:
            x0, y0, x1, y1 = map(int, item.rect)
            assert pix.pixel(x0 + 1, y0 + 1) == background.pixel(x0 + 1, y0 + 1)
            assert any(
                pix.pixel(x, y) != background.pixel(x, y)
                for y in range(y0, y1)
                for x in range(x0, x1)
            )
