"""Inspect and remove PDF content covered by whiteouts."""

import re
from collections import Counter, defaultdict
from collections.abc import Iterable

import pymupdf

from .save import SaveError
from .whiteout_payloads import verify_payloads
from .whiteout_raster import rasterize as rasterize

TEXT_FLAGS = pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_PRESERVE_IMAGES
REFERENCE = re.compile(r"(\d+)\s+\d+\s+R\b")


class WhiteoutFallback(SaveError):  # noqa: N818  # PY-NAME-3: Preserve the existing exception name used by the save flow.
    """Request a raster retry for pages with retained content."""

    def __init__(self, pages: set[int], key: str = "save.retained_content") -> None:
        """Record the affected pages and translated error key."""
        super().__init__(key)
        self.pages = pages


def covered_text(page: pymupdf.Page, rects: list[pymupdf.Rect]) -> set[str]:
    """Collect words and runs of text that intersect the whiteout rectangles."""
    terms = set()

    def add_run(run: str) -> None:
        words = run.split()
        if words:
            terms.update(words)
            terms.add(" ".join(words))

    for block in page.get_text("rawdict", flags=TEXT_FLAGS)["blocks"]:
        for line in block["lines"]:
            run = []
            for span in line["spans"]:
                for char in span["chars"]:
                    if any(
                        rect.intersects(pymupdf.Rect(char["bbox"])) for rect in rects
                    ):
                        run.append(char["c"])
                    elif run:
                        add_run("".join(run))
                        run.clear()
            add_run("".join(run))
    for span in page.get_texttrace():
        chars = "".join(
            chr(code)
            if 0 <= code <= 0x10FFFF
            and any(rect.intersects(pymupdf.Rect(box)) for rect in rects)
            else " "
            for code, _, _, box in span["chars"]
        )
        add_run(chars)
    return terms


def covered_annotations(page: pymupdf.Page, rects: list[pymupdf.Rect]) -> set[int]:
    """Collect intersecting annotation and widget references and their popups."""
    annotations = (
        (annot.xref, annot.rect) for annot in (*page.annots(), *page.widgets())
    )
    covered = {
        xref
        for xref, bounds in annotations
        if any(rect.intersects(bounds) for rect in rects)
    }
    links = (page.parent.xref_get_key(xref, "Popup") for xref in covered)
    popups = {int(value.split()[0]) for kind, value in links if kind == "xref"}
    return covered | popups


def _matches(text: str, terms: set[str]) -> Counter[str]:
    text = "\n".join(" ".join(line.split()) for line in text.splitlines())
    return Counter({term: count for term in terms if (count := text.count(term))})


def _trace_text(page: pymupdf.Page) -> str:
    return "".join(
        "".join(
            chr(code) if 0 <= code <= 0x10FFFF else "\ufffd"
            for code, _, _, _ in span["chars"]
        )
        + "\n"
        for span in page.get_texttrace()
    )


def _visible_text(page: pymupdf.Page, rects: Iterable[pymupdf.Rect]) -> str:
    # Structured extraction respects clipping. The trace additionally identifies
    # invisible text and text behind later opaque rectangles.
    opaque_rects = [
        (drawing["seqno"], drawing["items"][0][1])
        for drawing in page.get_drawings()
        if drawing.get("fill_opacity") == 1
        and len(drawing["items"]) == 1
        and drawing["items"][0][0] == "re"
    ]
    visible_chars = {
        (origin, code)
        for span in page.get_texttrace()
        if span["type"] != 3 and span["opacity"] > 0
        for code, _, origin, bounds in span["chars"]
        if not any(
            seq > span["seqno"] and box.contains(bounds) for seq, box in opaque_rects
        )
    }
    flags = TEXT_FLAGS | pymupdf.TEXT_IGNORE_ACTUALTEXT
    return "\n".join(
        "".join(
            char["c"]
            if (tuple(char["origin"]), ord(char["c"])) in visible_chars
            and not any(rect.intersects(pymupdf.Rect(char["bbox"])) for rect in rects)
            else " "
            for span in line["spans"]
            for char in span["chars"]
        )
        for block in page.get_text("rawdict", flags=flags)["blocks"]
        for line in block["lines"]
    )


def appearance_forms(pdf: pymupdf.Document, xrefs: Iterable[int]) -> set[int]:
    """Find stream references used by the specified annotation appearances."""
    forms = set()
    for xref in xrefs:
        for state in ("N", "R", "D"):
            kind, value = pdf.xref_get_key(xref, f"AP/{state}")
            if kind == "xref":
                forms.add(int(value.split()[0]))
            elif kind == "dict":
                forms.update(int(ref) for ref in REFERENCE.findall(value))
    return {xref for xref in forms if pdf.xref_is_stream(xref)}


def verify_stream_text(  # noqa: C901, PLR0915  # PY-DEF-2: Preserve the whiteout audit pending a security-reviewed rewrite.
    data: bytes,
    terms: set[str],
    whiteouts: dict[int, list[pymupdf.Rect]],
) -> tuple[bytes, set[int]]:
    """Audit retained text and return the candidate PDF and pages needing fallback."""
    if not terms:
        if whiteouts:
            with pymupdf.open("pdf", data) as pdf:
                interpreted = {xref for page in pdf for xref in page.get_contents()}
                for page in pdf:
                    interpreted.update(form[0] for form in page.get_xobjects())
                    interpreted.update(
                        appearance_forms(
                            pdf, (xref for xref, _, _ in page.annot_xrefs())
                        )
                    )
                return data, verify_payloads(pdf, terms, interpreted)
        return data, set()
    with pymupdf.open("pdf", data) as pdf:
        visible: Counter[str] = Counter()
        visible_by_page = {}
        for page in pdf:
            index = page.number
            page.set_rotation(0)
            visible_by_page[index] = _matches(
                _visible_text(page, whiteouts.get(index, ())), terms
            )
            visible.update(visible_by_page[index])
        layers = pdf.get_ocgs()
        if layers:
            pdf.set_layer(-1, basestate="ON", on=list(layers), off=[])
        audit_data = pdf.tobytes() if layers else data

    with pymupdf.open("pdf", audit_data) as pdf:
        owners = defaultdict(set)
        for page in pdf:
            appearances = appearance_forms(
                pdf, (xref for xref, _, _ in page.annot_xrefs())
            )
            for xref in {obj[0] for obj in page.get_xobjects()} | appearances:
                owners[xref].add(page.number)

        forms = {
            xref
            for xref in range(1, pdf.xref_length())
            if pdf.xref_is_stream(xref)
            and pdf.xref_get_key(xref, "Subtype") == ("name", "/Form")
        } | owners.keys()
        resources = {xref: pdf.xref_get_key(xref, "Resources") for xref in forms}
        streams = {xref: pdf.xref_stream(xref) for xref in forms}
        for xref in forms:
            pdf.update_stream(xref, b" ")

        occurrences: dict[int | tuple[int, ...], Counter[str]] = {}
        by_contents = defaultdict(set)
        for page in pdf:
            key = tuple(page.get_contents())
            if not key:
                continue
            if key not in by_contents:
                occurrences[key] = _matches(_trace_text(page), terms)
            by_contents[key].add(page.number)

        probe = pdf.new_page()
        stream = pdf.get_new_xref()
        pdf.update_object(stream, "<<>>")
        pdf.xref_set_key(probe.xref, "Contents", f"{stream} 0 R")
        for xref, content in streams.items():
            inherited = {
                pdf.xref_get_key(pdf.page_xref(index), "Resources")
                for index in owners[xref]
            }
            contexts = {resources[xref]} if resources[xref][0] != "null" else inherited
            counts: Counter[str] = Counter()
            for kind, value in contexts or {("dict", "<<>>")}:
                pdf.xref_set_key(
                    probe.xref,
                    "Resources",
                    value if kind in ("dict", "xref") else "<<>>",
                )
                pdf.update_stream(stream, content)
                # Reload the page so updated resource dictionaries are used.
                probe = pdf.reload_page(probe)
                counts |= _matches(_trace_text(probe), terms)
            occurrences[xref] = counts

        retained: Counter[str] = Counter()
        for counts in occurrences.values():
            retained.update(counts)
        with pymupdf.open("pdf", data) as original:
            payload_pages = verify_payloads(
                original, terms, forms | {xref for key in by_contents for xref in key}
            )
        excess = retained - visible
        if not excess:
            return data, payload_pages

        page_counts: defaultdict[int, Counter[str]] = defaultdict(Counter)
        removable_forms: dict[int, set[int]] = {}
        for reference, counts in occurrences.items():
            indices = (
                owners[reference]
                if isinstance(reference, int)
                else by_contents[reference]
            )
            if counts.keys() & excess.keys() and not indices:
                raise SaveError("save.retained_content")
            for index in indices:
                page_counts[index].update(counts)
            if (
                isinstance(reference, int)
                and counts.keys() & excess.keys()
                and any(
                    visible_by_page[index].keys() & counts.keys() for index in indices
                )
            ):
                removable_forms[reference] = indices

    if removable_forms:
        cleaned = _discard_clipped_forms(data, removable_forms)
        if cleaned is not None:
            return verify_stream_text(cleaned, terms, whiteouts)
    pages = {
        index
        for index, counts in page_counts.items()
        if (counts - visible_by_page[index]).keys() & excess.keys()
    }
    if not pages:
        raise SaveError("save.retained_content")
    if any(visible_by_page[index].keys() & excess.keys() for index in pages):
        # The approved image fallback must preserve legitimate repeated text.
        raise SaveError("save.retained_content")
    return data, pages | payload_pages


def _discard_clipped_forms(
    data: bytes, candidates: dict[int, set[int]]
) -> bytes | None:
    with pymupdf.open("pdf", data) as pdf:

        def snapshot(indices: set[int]) -> list[tuple[str, bytes]]:
            return [
                (pdf[index].get_text(), pdf[index].get_pixmap(dpi=200).digest)
                for index in sorted(indices)
            ]

        changed = False
        for xref, indices in candidates.items():
            before = snapshot(indices)
            old = pdf.xref_stream(xref)
            pdf.update_stream(xref, b" ")
            if snapshot(indices) == before:
                changed = True
            else:
                pdf.update_stream(xref, old)
        if changed:
            return pdf.tobytes(  # type: ignore[no-any-return]  # PY-TYPE-4: PyMuPDF leaves the serialized bytes return untyped.
                garbage=1, deflate=True, encryption=pymupdf.PDF_ENCRYPT_NONE
            )
    return None
