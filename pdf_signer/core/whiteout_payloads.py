"""Audit PDF objects that can survive outside the rendered page."""

import html
import re
from collections.abc import Iterable, Iterator
from typing import cast

import pymupdf

from .save import SaveError


def _is_image(pdf: pymupdf.Document, xref: int) -> bool:
    return cast(bool, pdf.xref_is_stream(xref)) and pdf.xref_get_key(
        xref, "Subtype"
    ) == (
        "name",
        "/Image",
    )


def strip_previews(pdf: pymupdf.Document, whiteout_pages: set[int]) -> set[int]:
    """Remove previews and related metadata and collect affected thumbnail xrefs."""
    previews = set()
    for page in cast(Iterable[pymupdf.Page], pdf):
        kind, value = pdf.xref_get_key(page.xref, "Thumb")
        if kind == "xref" and page.number in whiteout_pages:
            previews.add(int(value.split()[0]))
        pdf.xref_set_key(page.xref, "Thumb", "null")
        if page.number in whiteout_pages:
            pdf.xref_set_key(page.xref, "Metadata", "null")
    # PieceInfo can also be on the catalog or forms. Alternates belongs to
    # image dictionaries, which can be reached without a page XObject entry.
    for xref in range(1, pdf.xref_length()):
        for key in set(pdf.xref_get_keys(xref)) & {"Thumb", "PieceInfo", "Alternates"}:
            pdf.xref_set_key(xref, key, "null")
    return previews


def image_fingerprints(pdf: pymupdf.Document, images: set[int]) -> set[bytes]:
    """Collect pixel digests for the specified images and their masks."""
    pending = list(images)
    visited = set()
    fingerprints = set()
    while pending:
        xref = pending.pop()
        if xref in visited or not _is_image(pdf, xref):
            continue
        visited.add(xref)
        fingerprints.add(pymupdf.Pixmap(pdf, xref).digest)
        for key in ("Mask", "SMask"):
            kind, value = pdf.xref_get_key(xref, key)
            if kind == "xref":
                pending.append(int(value.split()[0]))
    return fingerprints


def verify_images(
    pdf: pymupdf.Document, originals: set[int], fingerprints: set[bytes]
) -> set[int]:
    """Find the pages that retain original, cloned, or unreferenced images."""
    # Look at all serialized image objects, even if no page interpreter can
    # discover them. Include clones with different object numbers or filters.
    page_images = {
        xref
        for page in cast(Iterable[pymupdf.Page], pdf)
        for image, mask, *_ in page.get_images()
        for xref in (image, mask)
    }
    remaining = {
        xref
        for xref in range(1, pdf.xref_length())
        if _is_image(pdf, xref)
        and (
            xref in originals
            or xref not in page_images
            or (fingerprints and pymupdf.Pixmap(pdf, xref).digest in fingerprints)
        )
    }
    if not remaining:
        return set()
    return _owner_pages(pdf, remaining, "save.retained_image")


def uses_optional_content(page: pymupdf.Page) -> bool:
    """Check whether the page or its resources use optional content."""
    pdf = page.parent
    objects = {
        page.xref,
        *(form[0] for form in page.get_xobjects()),
        *(image[0] for image in page.get_images()),
        *(xref for xref, _, _ in page.annot_xrefs()),
    }
    if any(
        pdf.xref_get_key(xref, key)[0] != "null"
        for xref in objects
        for key in ("OC", "Resources/Properties")
    ):
        return True
    # Marked content can use a direct membership dictionary or inherited
    # resources. Include Form streams, which may have their own configuration.
    return any(
        re.search(rb"/OC(?=[\x00\s/<\[])", pdf.xref_stream(xref) or b"")
        for xref in objects | set(page.get_contents())
        if pdf.xref_is_stream(xref)
    )


def _leaves(obj: pymupdf.mupdf.PdfObj) -> Iterator[pymupdf.mupdf.PdfObj]:
    mupdf = pymupdf.mupdf
    stack = [obj]
    while stack:
        value = stack.pop()
        if mupdf.pdf_is_indirect(value):
            yield value
        elif mupdf.pdf_is_array(value):
            stack.extend(
                mupdf.pdf_array_get(value, i) for i in range(mupdf.pdf_array_len(value))
            )
        elif mupdf.pdf_is_dict(value):
            stack.extend(
                mupdf.pdf_dict_get_val(value, i)
                for i in range(mupdf.pdf_dict_len(value))
            )
        else:
            yield value


def _owner_pages(pdf: pymupdf.Document, xrefs: set[int], error_key: str) -> set[int]:
    """Find page-local routes through private dictionaries as well as resources."""
    mupdf = pymupdf.mupdf
    document = mupdf.pdf_document_from_fz_document(pdf.this)
    page_xrefs = {page.xref: page.number for page in cast(Iterable[pymupdf.Page], pdf)}
    pages = set()
    found = set()
    references: dict[int, set[int]] = {}
    for root, index in page_xrefs.items():
        pending = [root]
        visited = set()
        while pending:
            xref = pending.pop()
            if xref in visited or (xref != root and xref in page_xrefs):
                continue
            visited.add(xref)
            if xref not in references:
                obj = mupdf.pdf_load_object(document, xref)
                if pdf.xref_get_key(xref, "Type")[1] in ("/Pages", "/Catalog"):
                    references[xref] = set()
                else:
                    references[xref] = {
                        mupdf.pdf_to_num(leaf)
                        for leaf in _leaves(obj)
                        if mupdf.pdf_is_indirect(leaf)
                    }
            pending.extend(references[xref] - visited)
        if matched := visited & xrefs:
            found.update(matched)
            pages.add(index)
    if xrefs - found:
        raise SaveError(error_key)
    return pages


def _font_streams(pdf: pymupdf.Document) -> set[int]:
    streams = set()
    fonts = {
        font[0]
        for page in cast(Iterable[pymupdf.Page], pdf)
        for font in page.get_fonts()
        if font[0]
    }
    for font in fonts:
        kind, value = pdf.xref_get_key(font, "DescendantFonts")
        descendants = (
            {int(xref) for xref in re.findall(r"(\d+)\s+\d+\s+R\b", value)}
            if kind == "array"
            else set()
        )
        for xref in descendants | {font}:
            for key in (
                "ToUnicode",
                "CIDToGIDMap",
                "FontDescriptor/FontFile",
                "FontDescriptor/FontFile2",
                "FontDescriptor/FontFile3",
            ):
                kind, value = pdf.xref_get_key(xref, key)
                if kind == "xref":
                    streams.add(int(value.split()[0]))
    return streams


def _color_profiles(pdf: pymupdf.Document) -> set[int]:
    references = re.compile(r"/ICCBased\s+(\d+)\s+\d+\s+R\b")
    candidates = {
        int(match)
        for xref in range(1, pdf.xref_length())
        for key in ("ColorSpace", "Resources/ColorSpace")
        for kind, value in (pdf.xref_get_key(xref, key),)
        if kind in ("array", "dict")
        for match in references.findall(value)
    }
    candidates.update(
        int(match)
        for xref in range(1, pdf.xref_length())
        if (value := pdf.xref_object(xref)).startswith("[")
        for match in references.findall(value)
    )
    return {
        xref
        for xref in candidates
        if pdf.xref_is_stream(xref) and pdf.xref_stream(xref)[36:40] == b"acsp"
    }


def verify_payloads(
    pdf: pymupdf.Document, terms: set[str], interpreted: set[int]
) -> set[int]:
    """A text copy outside page operators cannot count as a visible repeat."""
    mupdf = pymupdf.mupdf
    document = mupdf.pdf_document_from_fz_document(pdf.this)
    encodings = ("utf-8", "utf-16-be", "utf-16-le", "latin-1")
    pattern = (
        re.compile(
            r"(?<!\w)(?:"
            + "|".join(re.escape(term) for term in sorted(terms))
            + r")(?!\w)"
        )
        if terms
        else None
    )
    resources = _font_streams(pdf) | _color_profiles(pdf)
    retained = set()
    for xref in range(1, pdf.xref_length()):
        if not pdf.xref_object(xref):
            continue
        obj = mupdf.pdf_load_object(document, xref)
        if pattern and any(
            pattern.search(" ".join(mupdf.pdf_to_text_string(leaf).split()))
            for leaf in _leaves(obj)
            if not mupdf.pdf_is_indirect(leaf) and mupdf.pdf_is_string(leaf)
        ):
            retained.add(xref)
        if pdf.xref_get_key(xref, "EF")[0] != "null":
            retained.add(xref)
        if not pdf.xref_is_stream(xref):
            continue
        # Embedded files can contain an entire original PDF, ZIP, or image.
        # Page rasterization cannot verify or remove catalog-level attachments.
        if pdf.xref_get_key(xref, "Type")[1] == "/EmbeddedFile":
            retained.add(xref)
        if xref in interpreted or xref in resources or _is_image(pdf, xref):
            continue
        if pdf.xref_get_key(xref, "Type")[1] != "/Metadata":
            # The interpreter never reads private or unclassified streams.
            # Even a decoded PDF stream can wrap an opaque second file.
            retained.add(xref)
            continue
        if not pattern:
            continue
        stream = pdf.xref_stream(xref)
        if any(
            pattern.search(
                " ".join(
                    html.unescape(stream.decode(encoding, errors="replace")).split()
                )
            )
            for encoding in encodings
        ):
            retained.add(xref)
    return _owner_pages(pdf, retained, "save.retained_content") if retained else set()
