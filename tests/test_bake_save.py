import hashlib
import os
import stat
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import NoReturn, cast

import pymupdf
import pytest
from PySide6.QtGui import QUndoStack

from pdf_signer.core import fsutil
from pdf_signer.core.bake import bake
from pdf_signer.core.document import PdfDocument
from pdf_signer.core.fonts import ASCENT, DESCENT, text_width
from pdf_signer.core.geometry import PageGeometry, Point
from pdf_signer.core.overlay import Kind, OverlayItem, line_height, text_size
from pdf_signer.core.pageops import DeletePages, RotatePages
from pdf_signer.core.save import SaveError, default_save_name, save_pdf


@pytest.fixture
def source(tmp_path: Path) -> Path:
    path = tmp_path / "source.pdf"
    with pymupdf.open() as pdf:
        for index, angle in enumerate((0, 90, 180, 270, 0)):
            page = pdf.new_page(width=500, height=700)
            if index == 3:
                page.set_cropbox(pymupdf.Rect(25, 50, 475, 650))
            page.insert_text((70, 90), f"left erased right {index}")
            page.set_rotation(angle)
        pdf.save(path)
    return path


def text_item(
    geometry: PageGeometry,
    item_id: int,
    source: int,
    kind: Kind,
    text: str,
    position: Point,
) -> OverlayItem:
    x, y = position
    width, height = text_size(text, 14)
    return OverlayItem(
        item_id,
        kind,
        source,
        geometry.rect_to_canonical((x, y, x + width, y + height)),
        geometry.rotation,
        text,
    )


def test_baked_positions_redaction_and_subset(source: Path, tmp_path: Path) -> None:
    digest = hashlib.sha256(source.read_bytes()).digest()
    document = PdfDocument.open(source)
    items: list[OverlayItem] = []
    texts = ("Hello", "Привет, мир", "2026-11-28", "Alpha\nКириллица\nLast")  # noqa: RUF001  # PY-PRJ-3: Preserve the Cyrillic or typographic test data.
    positions = (130, 160, 190, 230)
    for index in range(4):
        geometry = document.geometry(index)
        for text, y in zip(texts, positions, strict=False):
            kind = Kind.DATE if text == "2026-11-28" else Kind.TEXT
            items.append(
                text_item(geometry, len(items) + 1, index, kind, text, (100, y))
            )
        for kind, x in ((Kind.CHECK, 210), (Kind.CROSS, 250)):
            rect = geometry.rect_to_canonical((x, 150, x + 28, 178))
            items.append(
                OverlayItem(len(items) + 1, kind, index, rect, geometry.rotation)
            )
        with pymupdf.open(source) as original:
            rect = original[index].search_for("erased")[0]
        origin = geometry.rect_to_display(tuple(rect))
        items.append(
            text_item(geometry, len(items) + 1, index, Kind.TEXT, "X", origin[:2])
        )
        items.append(OverlayItem(len(items) + 1, Kind.WHITEOUT, index, tuple(rect)))
    data = bake(document, items)
    target = default_save_name(document)
    assert target == tmp_path / "source_signed.pdf"
    save_pdf(data, target, source=source, expected_pages=5, overwrite=False)
    assert hashlib.sha256(source.read_bytes()).digest() == digest
    assert len(data) < 100_000
    with pymupdf.open(target) as result:
        fonts = set()
        for index, page in enumerate(result):
            if index == 4:
                assert page.get_text() == "left erased right 4\n"
                continue
            words = {
                word[4]: pymupdf.Rect(word[:4]) * page.rotation_matrix
                for word in page.get_text("words")
            }
            assert {"left", "right", "X"} <= words.keys()
            assert "erased" not in words
            assert not page.search_for("erased")
            for text, y in zip(texts, positions, strict=False):
                for offset, line in enumerate(text.split("\n")):
                    for word in line.split():
                        left = 100 + text_width(line[: line.index(word)], 14)
                        top = y + offset * line_height(14)
                        bottom = top + 14 * (ASCENT - DESCENT)
                        assert tuple(words[word]) == pytest.approx(
                            (left, top, left + text_width(word, 14), bottom), abs=2
                        )
            for x, expected in (
                (210, (0.15, 0.20, 0.85, 0.80)),
                (250, (0.18, 0.18, 0.82, 0.82)),
            ):
                clip = pymupdf.Rect(x, 150, x + 28, 178)
                pix = page.get_pixmap(
                    matrix=pymupdf.Matrix(2, 2), clip=clip, colorspace=pymupdf.csGRAY
                )
                dark = [
                    (i % pix.width, i // pix.width)
                    for i, gray in enumerate(pix.samples)
                    if gray < 100
                ]
                assert dark
                xs, ys = zip(*dark, strict=False)
                fraction = (
                    min(xs) / pix.width,
                    min(ys) / pix.height,
                    max(xs) / pix.width,
                    max(ys) / pix.height,
                )
                assert fraction == pytest.approx(expected, abs=0.1)
            for xref, _, _, name, *_ in page.get_fonts():
                if "DejaVu" in name:
                    fonts.add(xref)
                    assert "+" in name
                    assert result.extract_font(xref)[3]
        assert len(fonts) == 1
    document.close()


def test_page_operations_keep_canonical_positions(source: Path) -> None:
    document = PdfDocument.open(source)
    stack = QUndoStack()

    def fail() -> NoReturn:
        pytest.fail("page command failed")

    item = text_item(document.geometry(0), 1, 0, Kind.TEXT, "Anchor", (100, 150))
    stack.push(RotatePages(document, [0, 3], 90, lambda: None, fail))
    stack.push(RotatePages(document, [2], -90, lambda: None, fail))
    stack.push(DeletePages(document, [1], lambda: None, fail))
    assert document.order == (0, 2, 3, 4)
    assert [hit.page for hit in document.search("left")] == [0, 1, 2, 3]
    stack.undo()
    assert document.order == (0, 1, 2, 3, 4)
    stack.undo()
    assert document.rotation(2) == 180
    stack.undo()
    assert document.rotation(0) == 0
    for _ in range(3):
        stack.redo()
    hidden = replace(item, id=2, page=1, text="Hidden")
    with pymupdf.open("pdf", bake(document, [item, hidden])) as result:
        assert [page.rotation for page in result] == [90, 90, 0, 0]
        assert [
            page.search_for(str(i)) != []
            for page, i in zip(result, (0, 2, 3, 4), strict=False)
        ] == [True] * 4
        (word,) = result[0].search_for("Anchor")
        expected = (
            100,
            150,
            100 + text_width("Anchor", 14),
            150 + 14 * (ASCENT - DESCENT),
        )
        assert tuple(word) == pytest.approx(expected, abs=2)
        assert all("Hidden" not in page.get_text() for page in result)
    document.close()


def test_failed_multi_page_rotation_rolls_back(
    source: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    document = PdfDocument.open(source)
    original = cast(Callable[[pymupdf.Page, int], None], pymupdf.Page.set_rotation)

    def rotate(page: pymupdf.Page, angle: int) -> None:
        if page.number == 1:
            raise RuntimeError("simulated rotation failure")
        original(page, angle)

    monkeypatch.setattr(pymupdf.Page, "set_rotation", rotate)
    with pytest.raises(RuntimeError):
        document.set_rotations({0: 90, 1: 180})
    assert [document.rotation(i) for i in (0, 1)] == [0, 90]
    with pymupdf.open("pdf", document.export_bytes()) as pdf:
        assert [pdf[i].rotation for i in (0, 1)] == [0, 90]
    document.close()


@pytest.mark.parametrize("fault", ["replace", "verify", "fsync"])
def test_atomic_failures_keep_target(
    source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    target = tmp_path / "target.pdf"
    target.write_bytes(b"existing file")
    target.chmod(0o640)
    files = set(tmp_path.iterdir())
    document = PdfDocument.open(source)
    data = bake(document, [])

    def fail(*_args: object) -> NoReturn:
        raise OSError("simulated I/O failure")

    with monkeypatch.context() as patch:
        if fault != "verify":
            patch.setattr(os, fault, fail)
        with pytest.raises(
            SaveError, match="save.verify" if fault == "verify" else "save.failed"
        ):
            save_pdf(
                data,
                target,
                source=source,
                expected_pages=2 if fault == "verify" else 5,
                overwrite=False,
            )
    assert target.read_bytes() == b"existing file"
    assert set(tmp_path.iterdir()) == files
    for _ in range(2):
        save_pdf(data, target, source=source, expected_pages=5, overwrite=False)
    assert set(tmp_path.iterdir()) == files
    if hasattr(os, "fchmod"):
        assert stat.S_IMODE(target.stat().st_mode) == 0o640
    document.close()


def test_save_as_refuses_source_alias_and_cleans_up_interrupt(
    source: Path, tmp_path: Path
) -> None:
    alias = tmp_path / "alias.pdf"
    os.link(source, alias)
    original = source.read_bytes()
    for path in (source, alias):
        with pytest.raises(SaveError, match=r"save.same_file"):
            save_pdf(original, path, source=source, expected_pages=5, overwrite=False)

    def interrupted(path: Path) -> NoReturn:
        assert path.match(".source.pdf.*.tmp")
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        fsutil.atomic_write_bytes(source, b"unsaved", verify=interrupted)
    assert set(tmp_path.iterdir()) == {source, alias}
    assert source.read_bytes() == original


def test_bake_refuses_to_apply_unrelated_pending_redactions(source: Path) -> None:
    with pymupdf.open(source) as pdf:
        page = pdf[0]
        page.add_redact_annot(page.search_for("right")[0])
        document = PdfDocument(pdf)
        item = OverlayItem(1, Kind.WHITEOUT, 0, (10, 10, 30, 30))
        with pytest.raises(SaveError, match=r"save.pending_redactions"):
            bake(document, [item])
        assert "right" in page.get_text()
        assert len(list(page.annots())) == 1


def test_whiteout_blanks_only_covered_image_pixels() -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=150, height=150)
        page.draw_rect(page.rect, fill=(0, 0, 0))
        image = page.get_pixmap(clip=pymupdf.Rect(10, 10, 30, 30)).tobytes("png")
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=150, height=150)
        page.insert_image(pymupdf.Rect(20, 20, 120, 120), stream=image)
        document = PdfDocument(pdf)
        whiteout = OverlayItem(1, Kind.WHITEOUT, 0, (40, 50, 80, 90))
        data = bake(document, [whiteout])
    with pymupdf.open("pdf", data) as result:
        page = result[0]
        raster = page.get_pixmap()
        assert raster.pixel(55, 65) == (255, 255, 255)
        assert raster.pixel(35, 65) == raster.pixel(85, 65) == (0, 0, 0)
        xref = page.get_images()[0][0]
        embedded = pymupdf.Pixmap(result, xref)
        assert embedded.pixel(7, 9)[:3] == (255, 255, 255)
