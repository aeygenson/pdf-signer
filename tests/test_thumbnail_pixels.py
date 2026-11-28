import json
import os
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest
from conftest import PdfFactory
from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QStyleOptionViewItem
from pytestqt.qtbot import QtBot

from pdf_signer.core.document import PdfDocument
from pdf_signer.ui.thumbnail_delegate import PixmapRole
from pdf_signer.ui.thumbnails import Thumbnails


@pytest.mark.parametrize("scale", [1, 1.5, 2])
def test_thumbnail_pixels(
    scale: float, pdf_factory: PdfFactory, tmp_path: Path
) -> None:
    path = pdf_factory(count=20)
    result = subprocess.run(  # noqa: S603  # PY-SEC-2: Run a fixed test probe with the current interpreter.
        [sys.executable, "-m", "tests.thumbnail_probe", str(path)],
        cwd=Path(__file__).resolve().parents[1],
        env={
            **os.environ,
            "QT_QPA_PLATFORM": "offscreen",
            "QT_SCALE_FACTOR": str(scale),
            "XDG_CONFIG_HOME": str(tmp_path),
        },
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    samples = json.loads(result.stdout)
    for sample in samples:
        assert sample["dpr"] == scale
        edge = sample["edge"] * scale
        aspect = sample["aspect"]
        assert sample["height"] == pytest.approx(edge * min(1, 1 / aspect), rel=0.1), (
            sample
        )
        assert sample["width"] == pytest.approx(edge * min(1, aspect), rel=0.1), sample
        assert abs(sample["offset"]) <= 2 * scale
        assert sample["highlight"]
        assert sample["label"]
    assert samples[1]["height"] > 1.2 * samples[0]["height"]
    by_name = {sample["name"]: sample for sample in samples}
    assert by_name["show"]["edge"] == by_name["420"]["edge"]
    assert by_name["wheel 120"]["height"] > by_name["show"]["height"]
    assert by_name["wheel -120"]["edge"] == by_name["show"]["edge"]
    assert (
        by_name["larger_thumbnails"]["height"] > by_name["smaller_thumbnails"]["height"]
    )


@pytest.mark.parametrize("scale", [1, 2])
def test_thumbnail_delegate(qtbot: QtBot, pdf_factory: PdfFactory, scale: int) -> None:
    panel = Thumbnails()
    qtbot.addWidget(panel)
    view = panel.view
    view.setIconSize(QSize(100, 100))
    with closing(PdfDocument.open(pdf_factory(count=1))) as document:
        panel.model.set_document(document)
        pixmap = QPixmap(60 * scale, 100 * scale)
        pixmap.setDevicePixelRatio(scale)
        magenta = QColor("magenta")
        pixmap.fill(magenta)
        panel.model.pixmaps[0] = pixmap
        index = panel.model.index(0)
        assert index.data(PixmapRole).devicePixelRatio() == scale
        delegate = view.itemDelegate()
        option = QStyleOptionViewItem()
        option.initFrom(view)
        size = delegate.sizeHint(option, index)
        assert size == QSize(view.viewport().width(), 112 + view.fontMetrics().height())
        option.rect = QRect(0, 0, size.width(), size.height())
        image = QImage(
            size.width() * scale, size.height() * scale, QImage.Format.Format_RGB32
        )
        image.setDevicePixelRatio(scale)
        image.fill(Qt.GlobalColor.white)
        with QPainter(image) as painter:
            delegate.paint(painter, option, index)
        center = size.width() // 2 * scale
        rows = [
            y for y in range(image.height()) if image.pixelColor(center, y) == magenta
        ]
        assert len(rows) == pytest.approx(100 * scale, abs=2 * scale)
        columns = [
            x
            for x in range(image.width())
            if image.pixelColor(x, rows[len(rows) // 2]) == magenta
        ]
        assert len(columns) == pytest.approx(60 * scale, abs=2 * scale)
        assert (columns[0] + columns[-1]) / 2 == pytest.approx(center, abs=scale)
        panel.model.set_document(None)
