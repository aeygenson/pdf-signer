"""Replace a PDF page with its rasterized whiteout result."""

import pymupdf


def rasterize(page: pymupdf.Page, rects: list[pymupdf.Rect]) -> pymupdf.Page:
    """Replace page content with a raster image and apply the whiteout regions."""
    pixmap = page.get_pixmap(dpi=200)
    scale = pymupdf.Matrix(
        pixmap.width / page.rect.width, pixmap.height / page.rect.height
    )
    for rect in rects:
        pixmap.set_rect((rect * scale).irect, (255, 255, 255))
    pdf = page.parent
    index = page.number
    # Preserve page geometry and identity only. Extra dictionaries may still
    # refer to the original content, including through private extension keys.
    geometry = {
        "Type",
        "Parent",
        "MediaBox",
        "CropBox",
        "BleedBox",
        "TrimBox",
        "ArtBox",
        "Rotate",
        "UserUnit",
    }
    for key in set(pdf.xref_get_keys(page.xref)) - geometry:
        pdf.xref_set_key(page.xref, key, "null")
    pdf.xref_set_key(page.xref, "Resources", "<<>>")
    page = pdf.load_page(index)
    page.insert_image(page.rect, pixmap=pixmap)
    return page
