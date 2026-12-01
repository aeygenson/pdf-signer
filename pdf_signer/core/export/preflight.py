"""Check PDF resources on the GUI thread before MuPDF can decode pixels."""

import re
import zlib
from collections.abc import Mapping, Sequence
from io import BytesIO
from typing import Final

import pymupdf
from PIL import Image

from .limits import MAX_IMAGE_BYTES, MAX_IMAGES, MAX_PAGES, Guard
from .verify import ExportError

_MAX_PIXELS: Final = 50_000_000
_MAX_PAGE_AREA_PT2: Final = 50_000_000
_MAX_OBJECTS: Final = 200_000
_MAX_CONTENT: Final = 32 * 1024 * 1024
_TOKEN: Final = re.compile(rb"%[^\r\n]*|/[^\s\x00()<>{}\[\]/%]*|\(|\bBI\b")
_LITERAL: Final = re.compile(rb"\\[\s\S]|[()]")


def _contains_inline(content: bytes) -> bool:
    offset = 0
    while (token := _TOKEN.search(content, offset)) is not None:
        offset = token.end()
        if token.group() == b"BI":
            return True
        if token.group() == b"(":
            depth = 1
            for mark in _LITERAL.finditer(content, offset):
                depth += (mark.group() == b"(") - (mark.group() == b")")
                if depth == 0:
                    offset = mark.end()
                    break
            else:
                raise ExportError("export.failed")
    return False


def _integer(pdf: pymupdf.Document, xref: int, key: str) -> int:
    kind, value = pdf.xref_get_key(xref, key)
    if kind != "int" or not value.isdecimal() or len(value) > 10:
        raise ExportError("export.image_preflight")
    return int(value)


def check_pixels(width: int, height: int, bits: int) -> int:
    """Return a conservative byte budget for a decoded image."""
    if min(width, height) <= 0 or bits not in (1, 2, 4, 8, 16):
        raise ExportError("export.image_preflight")
    pixels = width * height
    if pixels > _MAX_PIXELS:
        raise ExportError("export.too_large")
    return pixels * (8 if bits == 16 else 4)


def _check_color_space(space: pymupdf.mupdf.PdfObj, depth: int = 0) -> None:
    if depth >= 6:
        raise ExportError("export.image_preflight")
    if space.pdf_to_name() in ("DeviceGray", "DeviceRGB", "DeviceCMYK"):
        return
    family = space.pdf_array_get(0).pdf_to_name()
    if family in ("CalGray", "CalRGB", "Lab"):
        return
    if family == "ICCBased":
        channels = space.pdf_array_get(1).pdf_dict_gets("N").pdf_to_int()
        if channels in (1, 3, 4):
            return
    if family in ("Indexed", "Separation"):
        base = space.pdf_array_get(1 if family == "Indexed" else 2)
        _check_color_space(base, depth + 1)
        return
    raise ExportError("export.image_preflight")


def _image_bytes(
    pdf: pymupdf.Document, native: pymupdf.mupdf.PdfDocument, xref: int
) -> int:
    width = _integer(pdf, xref, "Width")
    height = _integer(pdf, xref, "Height")
    stencil = pdf.xref_get_key(xref, "ImageMask") == ("bool", "true")
    bits = 1 if stencil else _integer(pdf, xref, "BitsPerComponent")
    size = check_pixels(width, height, bits)
    if not stencil:
        _check_color_space(native.pdf_load_object(xref).pdf_dict_gets("ColorSpace"))
    _check_image_encoding(pdf, xref, width, height)
    for key in ("SMask", "Mask"):
        kind, value = pdf.xref_get_key(xref, key)
        if kind == "xref":
            mask = int(value.split()[0])
            if pdf.xref_get_key(mask, "Subtype") != ("name", "/Image"):
                raise ExportError("export.image_preflight")
        elif (
            kind != "null"
            and (key, kind) != ("Mask", "array")
            and (kind, value) != ("name", "/None")
        ):
            raise ExportError("export.image_preflight")
    return size


def _check_image_encoding(
    pdf: pymupdf.Document, xref: int, width: int, height: int
) -> None:
    kind, value = pdf.xref_get_key(xref, "Filter")
    if kind == "null":
        return
    filters = re.findall(r"/[A-Za-z0-9]+", value)
    if filters == ["/DCTDecode"]:
        # JPEG carries its own dimensions, which can disagree with the PDF object.
        raw = pdf.xref_stream_raw(xref)
        if raw is None:
            raise ExportError("export.image_preflight")
        try:
            with Image.open(BytesIO(raw), formats=["JPEG"]) as jpeg:
                check_pixels(*jpeg.size, 8)
                if jpeg.size != (width, height):
                    raise ExportError("export.image_preflight")
        except Image.DecompressionBombError as error:
            raise ExportError("export.too_large") from error
        except OSError as error:
            raise ExportError("export.image_preflight") from error
        return
    if filters == ["/CCITTFaxDecode"]:
        columns = pdf.xref_get_key(xref, "DecodeParms/Columns")
        rows = pdf.xref_get_key(xref, "DecodeParms/Rows")
        if columns not in (("int", str(width)), ("null", "null")) or rows not in (
            ("int", str(height)),
            ("int", "0"),
            ("null", "null"),
        ):
            raise ExportError("export.image_preflight")
        if columns[0] == "null" and width != 1728:
            raise ExportError("export.image_preflight")
        return
    if not filters or any(
        name
        not in (
            "/FlateDecode",
            "/LZWDecode",
            "/RunLengthDecode",
            "/ASCII85Decode",
            "/ASCIIHexDecode",
        )
        for name in filters
    ):
        raise ExportError("export.image_preflight")
    _check_predictor(pdf, xref, width)


def _check_predictor(pdf: pymupdf.Document, xref: int, width: int) -> None:
    kind, _ = pdf.xref_get_key(xref, "DecodeParms")
    if kind == "null":
        return
    if kind not in ("dict", "xref"):
        raise ExportError("export.image_preflight")
    for key, limit in (("Columns", width), ("Colors", 4), ("BitsPerComponent", 16)):
        kind, _ = pdf.xref_get_key(xref, f"DecodeParms/{key}")
        if (
            kind != "null"
            and not 0 < _integer(pdf, xref, f"DecodeParms/{key}") <= limit
        ):
            raise ExportError("export.image_preflight")


def _check_content(pdf: pymupdf.Document, xref: int, remaining: int) -> int:
    raw = pdf.xref_stream_raw(xref)
    if raw is None:
        raise ExportError("export.failed")
    stream_filter = pdf.xref_get_key(xref, "Filter")
    if stream_filter in (("name", "/FlateDecode"), ("array", "[/FlateDecode]")):
        if pdf.xref_get_key(xref, "DecodeParms")[0] != "null":
            raise ExportError("export.failed")
        decoder = zlib.decompressobj()
        raw = decoder.decompress(raw, remaining + 1)
        if len(raw) <= remaining and not decoder.eof:
            raise ExportError("export.failed")
    elif stream_filter[0] != "null":
        raise ExportError("export.failed")
    if len(raw) > remaining:
        raise ExportError("export.too_large")
    # Inline images lack separate xrefs. Fail closed without invoking the PDF renderer.
    if _contains_inline(raw):
        raise ExportError("export.image_preflight")
    return len(raw)


def preflight(
    pdf: pymupdf.Document, guard: Guard, *, source_order: Sequence[int] | None = None
) -> None:
    """Validate image and mask metadata and bound executable PDF stream reads."""
    if not pdf.is_pdf or pdf.is_encrypted or pdf.is_repaired:
        raise ExportError("export.failed")
    order = range(pdf.page_count) if source_order is None else source_order
    if len(order) > MAX_PAGES:
        raise ExportError("export.too_many_pages")
    if pdf.xref_length() > _MAX_OBJECTS:
        raise ExportError("export.too_large")
    streams: set[int] = set()
    for index in order:
        guard.check()
        page = pdf[index]
        bounds = page.rect
        # MuPDF table headers can render a region at 72 DPI (one pixel per point).
        if (
            bounds.is_empty
            or bounds.is_infinite
            or bounds.get_area() > _MAX_PAGE_AREA_PT2
        ):
            raise ExportError("export.too_large")
        streams.update(page.get_contents())
    native = pymupdf.mupdf.pdf_document_from_fz_document(pdf.this)
    count = total = 0
    for xref in range(1, pdf.xref_length()):
        guard.check()
        subtype = pdf.xref_get_key(xref, "Subtype")
        if subtype == ("name", "/Image"):
            count += 1
            total += _image_bytes(pdf, native, xref)
            if count > MAX_IMAGES or total > MAX_IMAGE_BYTES:
                raise ExportError("export.too_large")
        elif subtype == ("name", "/Form") or pdf.xref_get_key(xref, "PatternType") == (
            "int",
            "1",
        ):
            streams.add(xref)
        elif subtype == ("name", "/Type3"):
            procs = native.pdf_load_object(xref).pdf_dict_gets("CharProcs")
            streams.update(
                int(procs.pdf_dict_get_val(i).pdf_to_num())
                for i in range(procs.pdf_dict_len())
            )
    remaining = _MAX_CONTENT
    for xref in streams:
        guard.check()
        remaining -= _check_content(pdf, xref, remaining)


def check_overlay_images(images: Mapping[str, bytes], guard: Guard) -> None:
    """Bound the PNGs the overlay model will pass to bake."""
    total = 0
    if len(images) > MAX_IMAGES:
        raise ExportError("export.too_large")
    for png in images.values():
        guard.check()
        if len(png) < 29 or not png.startswith(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR"):
            raise ExportError("export.image_preflight")
        width = int.from_bytes(png[16:20], "big")
        height = int.from_bytes(png[20:24], "big")
        total += max(len(png), check_pixels(width, height, png[24]))
        if total > MAX_IMAGE_BYTES:
            raise ExportError("export.too_large")
