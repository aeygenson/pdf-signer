"""Inspect and remove PDF content covered by whiteouts."""

import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import cast

import pymupdf

from .save import SaveError
from .whiteout_coverage import covered_annotations as covered_annotations
from .whiteout_coverage import covered_text as covered_text
from .whiteout_coverage import visible_text
from .whiteout_payloads import verify_payloads
from .whiteout_raster import rasterize as rasterize

REFERENCE = re.compile(r"(\d+)\s+\d+\s+R\b")


class WhiteoutFallback(SaveError):  # noqa: N818  # PY-NAME-3: Preserve the existing exception name used by the save flow.
    """Request a raster retry for pages with retained content."""

    def __init__(self, pages: set[int], key: str = "save.retained_content") -> None:
        """Record the affected pages and translated error key."""
        super().__init__(key)
        self.pages = pages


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


@dataclass(slots=True)
class _StreamAudit:
    page_counts: dict[int, Counter[str]]
    removable_forms: dict[int, set[int]]
    visible_by_page: dict[int, Counter[str]]
    excess: Counter[str]
    payload_pages: set[int]


def verify_stream_text(
    data: bytes,
    terms: set[str],
    whiteouts: dict[int, list[pymupdf.Rect]],
) -> tuple[bytes, set[int]]:
    """Audit retained text and return the candidate PDF and pages needing fallback."""
    if not terms:
        return _payload_pages_without_terms(data, terms, whiteouts)
    visible, visible_by_page, audit_data = _collect_visible(data, terms, whiteouts)
    with pymupdf.open("pdf", audit_data) as pdf:
        owners = _page_owners(pdf)
        forms = _form_streams(pdf, owners)
        resources, streams = _blank_forms(pdf, forms)
        occurrences, by_contents = _page_occurrences(pdf, terms)
        _probe_forms(pdf, streams, resources, owners, terms, occurrences=occurrences)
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
        page_counts, removable_forms = _excess_pages(
            occurrences, owners, by_contents, visible_by_page, excess
        )
    audit = _StreamAudit(
        page_counts, removable_forms, visible_by_page, excess, payload_pages
    )
    return _decide(data, terms, whiteouts, audit)


def _payload_pages_without_terms(
    data: bytes, terms: set[str], whiteouts: dict[int, list[pymupdf.Rect]]
) -> tuple[bytes, set[int]]:
    if whiteouts:
        with pymupdf.open("pdf", data) as pdf:
            interpreted = {xref for page in pdf for xref in page.get_contents()}
            for page in pdf:
                interpreted.update(form[0] for form in page.get_xobjects())
                interpreted.update(
                    appearance_forms(pdf, (xref for xref, _, _ in page.annot_xrefs()))
                )
            return data, verify_payloads(pdf, terms, interpreted)
    return data, set()


def _collect_visible(
    data: bytes, terms: set[str], whiteouts: dict[int, list[pymupdf.Rect]]
) -> tuple[Counter[str], dict[int, Counter[str]], bytes]:
    with pymupdf.open("pdf", data) as pdf:
        visible: Counter[str] = Counter()
        visible_by_page = {}
        for page in pdf:
            index = page.number
            page.set_rotation(0)
            visible_by_page[index] = _matches(
                visible_text(page, whiteouts.get(index, ())), terms
            )
            visible.update(visible_by_page[index])
        layers = pdf.get_ocgs()
        if layers:
            pdf.set_layer(-1, basestate="ON", on=list(layers), off=[])
        audit_data = pdf.tobytes() if layers else data
    return visible, visible_by_page, audit_data


def _page_owners(pdf: pymupdf.Document) -> defaultdict[int, set[int]]:
    owners: defaultdict[int, set[int]] = defaultdict(set)
    for page in cast(Iterable[pymupdf.Page], pdf):
        appearances = appearance_forms(pdf, (xref for xref, _, _ in page.annot_xrefs()))
        for xref in {obj[0] for obj in page.get_xobjects()} | appearances:
            owners[xref].add(page.number)
    return owners


def _form_streams(pdf: pymupdf.Document, owners: dict[int, set[int]]) -> set[int]:
    return {
        xref
        for xref in range(1, pdf.xref_length())
        if pdf.xref_is_stream(xref)
        and pdf.xref_get_key(xref, "Subtype") == ("name", "/Form")
    } | owners.keys()


def _blank_forms(
    pdf: pymupdf.Document, forms: set[int]
) -> tuple[dict[int, tuple[str, str]], dict[int, bytes]]:
    resources = {xref: pdf.xref_get_key(xref, "Resources") for xref in forms}
    streams = {xref: pdf.xref_stream(xref) for xref in forms}
    for xref in forms:
        pdf.update_stream(xref, b" ")
    return resources, streams


def _page_occurrences(
    pdf: pymupdf.Document, terms: set[str]
) -> tuple[dict[int | tuple[int, ...], Counter[str]], dict[tuple[int, ...], set[int]]]:
    occurrences: dict[int | tuple[int, ...], Counter[str]] = {}
    by_contents: defaultdict[tuple[int, ...], set[int]] = defaultdict(set)
    for page in cast(Iterable[pymupdf.Page], pdf):
        key = tuple(page.get_contents())
        if not key:
            continue
        if key not in by_contents:
            occurrences[key] = _matches(_trace_text(page), terms)
        by_contents[key].add(page.number)
    return occurrences, by_contents


def _probe_forms(
    pdf: pymupdf.Document,
    streams: dict[int, bytes],
    resources: dict[int, tuple[str, str]],
    owners: defaultdict[int, set[int]],
    terms: set[str],
    *,
    occurrences: dict[int | tuple[int, ...], Counter[str]],
) -> None:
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


def _excess_pages(
    occurrences: dict[int | tuple[int, ...], Counter[str]],
    owners: dict[int, set[int]],
    by_contents: dict[tuple[int, ...], set[int]],
    visible_by_page: dict[int, Counter[str]],
    excess: Counter[str],
) -> tuple[dict[int, Counter[str]], dict[int, set[int]]]:
    page_counts: defaultdict[int, Counter[str]] = defaultdict(Counter)
    removable_forms: dict[int, set[int]] = {}
    for reference, counts in occurrences.items():
        indices = (
            owners[reference] if isinstance(reference, int) else by_contents[reference]
        )
        if counts.keys() & excess.keys() and not indices:
            raise SaveError("save.retained_content")
        for index in indices:
            page_counts[index].update(counts)
        if (
            isinstance(reference, int)
            and counts.keys() & excess.keys()
            and any(visible_by_page[index].keys() & counts.keys() for index in indices)
        ):
            removable_forms[reference] = indices
    return page_counts, removable_forms


def _decide(
    data: bytes,
    terms: set[str],
    whiteouts: dict[int, list[pymupdf.Rect]],
    audit: _StreamAudit,
) -> tuple[bytes, set[int]]:
    if audit.removable_forms:
        cleaned = _discard_clipped_forms(data, audit.removable_forms)
        if cleaned is not None:
            return verify_stream_text(cleaned, terms, whiteouts)
    pages = {
        index
        for index, counts in audit.page_counts.items()
        if (counts - audit.visible_by_page[index]).keys() & audit.excess.keys()
    }
    if not pages:
        raise SaveError("save.retained_content")
    if any(
        audit.visible_by_page[index].keys() & audit.excess.keys() for index in pages
    ):
        # The approved image fallback must preserve legitimate repeated text.
        raise SaveError("save.retained_content")
    return data, pages | audit.payload_pages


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
