from io import BytesIO
from threading import Event

import pymupdf
from PIL import Image

from pdf_signer.core.export import ExportFormat, Guard
from pdf_signer.core.export.extract import Extractor
from pdf_signer.core.export.model import ExportJob, ImageBlock


def test_export_preserves_distinct_masks_on_identical_color_pixels() -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((30, 35), "Enough text for the image export")
        colors = pymupdf.Pixmap(pymupdf.csRGB, (0, 0, 8, 8), 0)
        colors.clear_with(30)
        for index, alpha in enumerate((100, 200)):
            mask = pymupdf.Pixmap(pymupdf.csGRAY, (0, 0, 8, 8), 0)
            mask.clear_with(alpha)
            top = 50 + index * 30
            page.insert_image(
                (30, top, 50, top + 20),
                stream=colors.tobytes("png"),
                mask=mask.tobytes("png"),
            )
        job = ExportJob(
            pdf.tobytes(),
            (),
            had_whiteouts=False,
            fmt=ExportFormat.DOCX,
            sheet_prefix="Page {n}",
        )
    extractor = Extractor(job, Guard(Event()))
    try:
        assert extractor.step()
        blocks = extractor.content().pages[0].blocks
    finally:
        extractor.close()
    pixels = []
    for block in blocks:
        if isinstance(block, ImageBlock):
            with Image.open(BytesIO(block.data)) as image:
                pixels.append(image.getpixel((0, 0)))
    assert pixels == [(30, 30, 30, 100), (30, 30, 30, 200)]
