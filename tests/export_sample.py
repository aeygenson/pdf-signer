from pathlib import Path

import pymupdf


def export_sample(path: Path) -> None:
    """Write an ordinary text PDF with two paragraphs, an image and a ruled table."""
    with pymupdf.open() as document:
        page = document.new_page(width=420, height=620)
        page.insert_text((36, 52), "First paragraph for the export")
        page.insert_text((36, 88), "Second paragraph stays separate")
        pixmap = pymupdf.Pixmap(pymupdf.csRGB, (0, 0, 8, 8), 0)
        pixmap.clear_with(32)
        page.insert_image((36, 110, 76, 150), pixmap=pixmap)
        for x in (36, 126, 216):
            page.draw_line((x, 180), (x, 240))
        for y in (180, 210, 240):
            page.draw_line((36, y), (216, y))
        for x, y, value in (
            (45, 200, "Alpha"),
            (135, 200, "Beta"),
            (45, 230, "Gamma"),
            (135, 230, "=1+1"),
        ):
            page.insert_text((x, y), value)
        document.save(path)
