import os
import shutil
from io import BytesIO
from pathlib import Path

import pytest
from conftest import PdfFactory

from pdf_signer.core import convert, document
from pdf_signer.core.convert import ConvertError
from pdf_signer.core.office import stale
from pdf_signer.core.platform import HostOs
from pdf_signer.core.save import SaveError, save_pdf


@pytest.mark.parametrize(("suffix", "header"), [(".docx", b"x"), (".rtf", b"PK")])
def test_zip_candidate_over_limit_never_creates_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, suffix: str, header: bytes
) -> None:
    source = tmp_path / f"large{suffix}"
    source.write_bytes(header + b"x" * 10)
    target = tmp_path / "copy"
    monkeypatch.setattr(convert, "ZIP_PACKAGE_LIMIT", 10)
    with pytest.raises(ConvertError, match=r"convert\.failed"):
        convert._copy_source(source, target)
    assert not target.exists()


def test_growing_zip_copy_stops_before_writing_excess(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(convert, "ZIP_PACKAGE_LIMIT", 8)
    monkeypatch.setattr(convert, "_COPY_CHUNK", 4)
    source = BytesIO(b"PK" + b"x" * 30)
    target = BytesIO()
    with pytest.raises(ConvertError, match=r"convert\.failed"):
        convert._copy_bounded(source, target)
    assert len(target.getvalue()) == 8
    assert source.tell() == 9


def test_regular_file_is_required_and_rtf_has_no_zip_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "copy"
    if hasattr(os, "mkfifo"):
        fifo = tmp_path / "fifo.docx"
        os.mkfifo(fifo)
        with pytest.raises(ConvertError, match=r"convert\.failed"):
            convert._copy_source(fifo, target)
        assert not target.exists()
    monkeypatch.setattr(convert, "ZIP_PACKAGE_LIMIT", 1)
    source = tmp_path / "source.rtf"
    source.write_bytes(rb"{\rtf1 text}")
    convert._copy_source(source, target)
    assert target.read_bytes() == source.read_bytes()


@pytest.mark.parametrize("host", [HostOs.WINDOWS, HostOs.LINUX, HostOs.MACOS])
def test_save_uses_same_limit_as_reopen_before_touching_destination(
    tmp_path: Path,
    pdf_factory: PdfFactory,
    monkeypatch: pytest.MonkeyPatch,
    host: HostOs,
) -> None:
    source = pdf_factory(count=1)
    target = tmp_path / "destination.pdf"
    data = source.read_bytes()
    monkeypatch.setattr(document, "current_os", lambda: host)
    monkeypatch.setattr(document, "WINDOWS_PDF_LIMIT", len(data))
    save_pdf(data, target, source=source, expected_pages=1, overwrite=True)
    document.PdfDocument.open(target).close()
    before = set(tmp_path.iterdir())
    oversized = data + b"\n"
    if host is HostOs.WINDOWS:
        with pytest.raises(SaveError, match=r"error\.pdf_too_large"):
            save_pdf(oversized, target, source=source, expected_pages=1, overwrite=True)
        assert target.read_bytes() == data
    else:
        save_pdf(oversized, target, source=source, expected_pages=1, overwrite=True)
        assert target.read_bytes() == oversized
    assert set(tmp_path.iterdir()) == before


def test_stale_cleanup_skips_unrelated_fresh_and_linked_entries(tmp_path: Path) -> None:
    old, fresh, foreign = (
        tmp_path / name for name in ("app-old", "app-fresh", "other")
    )
    for directory in (old, fresh, foreign):
        directory.mkdir()
    os.utime(old, (10, 10))
    os.utime(foreign, (10, 10))
    ordinary = tmp_path / "app-file"
    ordinary.touch()
    os.utime(ordinary, (10, 10))
    link = tmp_path / "app-link"
    try:
        link.symlink_to(foreign, target_is_directory=True)
    except OSError:
        # Unprivileged Windows runners may lack symlink creation permission.
        linked = False
    else:
        linked = True
    stale.remove_stale(tmp_path, "app-", now=3611)
    assert not old.exists()
    assert fresh.is_dir()
    assert foreign.is_dir()
    assert ordinary.is_file()
    if linked:
        assert link.is_symlink()


def test_stale_cleanup_tolerates_missing_root_and_failed_deletion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    old = tmp_path / "app-old"
    old.mkdir()
    os.utime(old, (10, 10))

    def denied(_path: Path) -> None:
        raise PermissionError

    monkeypatch.setattr(shutil, "rmtree", denied)
    stale.remove_stale(tmp_path / "missing", "app-", now=3611)
    stale.remove_stale(tmp_path, "app-", now=3611)
    assert old.is_dir()


def test_ci_macos_installs_verified_libreoffice_and_requires_it() -> None:
    root = Path(__file__).resolve().parents[1]
    workflow = (root / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    step = workflow.split("Install LibreOffice (macOS)", 1)[1].split("- name:", 1)[0]
    script = ".github/scripts/install-libreoffice-macos.sh"
    assert f"run: bash {script}" in step
    installer = (root / script).read_text(encoding="utf-8")
    assert "for attempt in 1 2" in installer
    assert "brew install --cask libreoffice" in installer
    assert "brew update" in installer
    assert "download.documentfoundation.org/libreoffice/stable" in installer
    assert '"$url.sha256"' in installer
    assert "shasum -a 256" in installer
    assert (
        "::error::LibreOffice cask failed and no verified official DMG installed"
        in installer
    )
    assert installer.rstrip().endswith("exit 1")
    assert "continue-on-error" not in step
    assert "test_real_libreoffice.py::test_libreoffice_is_found" in workflow
