import os
import subprocess
import sys
from pathlib import Path

import pytest
from ci_screenshots import _capture_share_menu, validate_png
from conftest import PdfFactory
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from pdf_signer.app import create_window
from pdf_signer.core.share import service
from pdf_signer.settings import Settings

_SCRIPT = Path(__file__).resolve().with_name("ci_screenshots.py")
_ROOT = _SCRIPT.parents[1]


def _run_screenshots(output: Path, platform: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603  # PY-SEC-2: Fixed script and separate test arguments.
        [
            sys.executable,
            str(_SCRIPT),
            "--out",
            str(output),
            "--expect-platform",
            platform,
        ],
        cwd=_ROOT,
        env={**os.environ, "PYTHONPATH": str(_ROOT)},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=120,
    )


@pytest.mark.skipif(sys.platform != "linux", reason="Native capture is exercised in CI")
def test_offscreen_captures_all_images(tmp_path: Path) -> None:
    result = _run_screenshots(tmp_path, "offscreen")
    assert result.returncode == 0, result.stderr
    assert {path.name for path in tmp_path.iterdir()} == {
        f"{part}-{theme}.png"
        for part in (
            "main",
            "toolbar",
            "menu",
            "share",
            "desktop",
            "library",
            "export-dialog",
            "text-selection",
            "area-tool",
        )
        for theme in ("light", "dark")
    }


def test_platform_mismatch_fails_before_capturing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    result = _run_screenshots(tmp_path, "windows")
    assert result.returncode == 2, result.stderr
    assert "expected Qt platform windows, got offscreen" in result.stderr
    assert not list(tmp_path.iterdir())


def test_capture_accepts_a_compact_share_menu(
    qapp: QApplication,
    qtbot: QtBot,
    pdf_factory: PdfFactory,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(service, "default_backend", lambda: None)
    window = create_window(qapp, Settings(language="en"))
    qtbot.addWidget(window)
    assert window.open_pdf(pdf_factory("compact.pdf"))
    window.show()
    path = tmp_path / "share-light.png"
    _capture_share_menu(window, path, "offscreen")
    assert 64 <= QImage(str(path)).width() < 200


def test_blank_screenshot_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "blank.png"
    image = QImage(640, 480, QImage.Format.Format_RGB32)
    image.fill(0)
    assert image.save(str(path))
    with pytest.raises(ValueError, match=r"blank\.png: fewer than eight"):
        validate_png(path, 600)
