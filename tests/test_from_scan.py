from time import perf_counter

import pytest
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from scan_factory import RECTS, scanned_sheet

from pdf_signer.library.from_scan import Cutout, _render, cut_png
from pdf_signer.library.imaging import alpha_bbox
from pdf_signer.library.scan_source import ScanError


def _dilate_truth(mask: bytes, w: int, h: int) -> bytearray:
    near = bytearray(mask.translate(bytes(int(value > 0) for value in range(256))))
    for j, value in enumerate(mask):
        if value:
            x, y = j % w, j // w
            left, right = max(0, x - 3), min(w, x + 4)
            for row in range(max(0, y - 3), min(h, y + 4)):
                near[row * w + left : row * w + right] = b"\1" * (right - left)
    return near


def _largest_patch(pixels: set[int], w: int) -> int:
    largest = 0
    while pixels:
        stack = [pixels.pop()]
        size = 0
        while stack:
            j = stack.pop()
            size += 1
            neighbors: tuple[int, ...] = (j - w, j + w)
            if j % w:
                neighbors += (j - 1,)
            if j % w < w - 1:
                neighbors += (j + 1,)
            for k in neighbors:
                if k in pixels:
                    stack.append(k)
                    pixels.remove(k)
        largest = max(size, largest)
    return largest


@pytest.mark.parametrize("photo", [False, True])
def test_scan_separates_ink_and_handles_four_independent_cuts(*, photo: bool) -> None:
    sheet, truth = scanned_sheet(photo=photo)
    outputs = []
    for i, rect in enumerate(RECTS):
        cut = Cutout(sheet, rect, -4)
        alpha, w, h = cut.alpha()
        actual = alpha_bbox(alpha, w, h)
        assert actual
        # Rectify the independently drawn truth layer in the same coordinate space.
        mask = _render(truth, rect, -4, 900).convertToFormat(
            QImage.Format.Format_RGBA8888
        )
        truth_data = bytes(mask.constBits())[::4]
        core = [j for j, value in enumerate(truth_data) if value >= 249]
        assert sum(alpha[j] >= 128 for j in core) / len(core) >= 0.95
        near = _dilate_truth(truth_data, w, h)
        background = {j for j, value in enumerate(alpha) if value and not near[j]}
        assert 1 - len(background) / near.count(0) >= 0.995
        assert _largest_patch(background, w) <= 0.001 * w * h
        assert actual[0] > 20
        assert actual[2] < w - 30
        assert cut.ink_color(alpha) == pytest.approx(
            (30, 50, 160) if i % 2 == 0 else (12, 12, 13), abs=25
        )
        counts = [sum(a > 0 for a in cut.alpha(s)[0]) for s in (-50, 0, 50)]
        assert 0 < counts[0] <= counts[1] <= counts[2]
        assert all(cut_png(sheet, rect, -4, s, "keep") for s in (-50, 50))
        png = cut_png(sheet, rect, -4, 0, "keep")
        assert png == cut_png(sheet, rect, -4, 0, "keep")
        assert png is not None
        image = QImage.fromData(png)
        assert image.width() >= 600
        assert image.hasAlphaChannel()
        assert image.pixelColor(0, 0).alpha() == 0
        assert image.width() / image.height() == pytest.approx(
            (actual[2] - actual[0] + 8) / (actual[3] - actual[1] + 8), rel=0.05
        )
        outputs.append(png)
    assert len(set(outputs)) >= 2
    assert cut_png(sheet, QRectF(-50, -50, 30, 30), 0, 0, "keep") is None
    assert cut_png(sheet, RECTS[0].adjusted(-55, 0, 0, 0), -4, 0, "keep")


def test_signed_straightening_and_preview_speed() -> None:
    sheet = QImage(900, 400, QImage.Format.Format_RGB32)
    sheet.fill(QColor(224, 218, 210))
    painter = QPainter(sheet)
    painter.translate(450, 200)
    painter.rotate(4)
    painter.setPen(QPen(QColor(30, 50, 160), 6))
    painter.drawLine(-300, 0, 300, 0)
    painter.end()
    cut = Cutout(sheet, QRectF(sheet.rect()), -4)
    straight = alpha_bbox(*cut.alpha())
    skewed = alpha_bbox(*Cutout(sheet, QRectF(sheet.rect()), 0).alpha())
    assert straight
    assert skewed
    assert straight[3] - straight[1] <= 11
    assert skewed[3] - skewed[1] > 2 * (straight[3] - straight[1])
    start = perf_counter()
    assert cut.cropped(25, "keep")
    assert perf_counter() - start < 1
    for ink, color in (("black", (0, 0, 0)), ("blue", (10, 33, 115))):
        png = cut_png(sheet, QRectF(sheet.rect()), -4, 0, ink)
        assert png is not None
        image = QImage.fromData(png)
        assert image.pixelColor(0, 0).getRgb() == (*color, 0)


def test_resolution_limit_and_output_padding() -> None:
    sheet, _ = scanned_sheet()
    large = sheet.scaled(
        sheet.size() * 3,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    rect = RECTS[0]
    large_rect = QRectF(rect.topLeft() * 3, rect.size() * 3)
    preview = Cutout(large, large_rect, -4).cropped(0, "keep")
    assert preview
    _, pw, ph, _ = preview
    png = cut_png(large, large_rect, -4, 0, "keep")
    assert png is not None
    final = QImage.fromData(png)
    assert final.width() > 900
    assert pw / ph == pytest.approx(final.width() / final.height(), rel=0.05)

    tiny = QImage(80, 80, QImage.Format.Format_RGB32)
    tiny.fill(QColor("white"))
    painter = QPainter(tiny)
    painter.fillRect(23, 35, 32, 5, QColor("black"))
    painter.end()
    png = cut_png(tiny, QRectF(tiny.rect()), 0, 0, "keep")
    assert png is not None
    result = QImage.fromData(png)
    rgba = result.convertToFormat(QImage.Format.Format_RGBA8888)
    box = alpha_bbox(bytes(rgba.constBits())[3::4], rgba.width(), rgba.height())
    assert rgba.width() == 600
    assert box
    assert box == (4, 4, rgba.width() - 4, rgba.height() - 4)


def test_unrepresentable_ink_aspect_keeps_input() -> None:
    sheet = QImage(80, 800, QImage.Format.Format_RGB32)
    sheet.fill(QColor("white"))
    painter = QPainter(sheet)
    painter.fillRect(38, 80, 5, 640, QColor("black"))
    painter.end()
    original = sheet.copy()
    with pytest.raises(ScanError, match=r"scan.aspect"):
        cut_png(sheet, QRectF(sheet.rect()), 0, 0, "keep")
    assert sheet == original
