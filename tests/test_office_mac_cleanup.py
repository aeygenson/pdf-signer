import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from threading import Event
from unittest.mock import Mock

import pytest
from conftest import PdfFactory
from test_office_scripts import _write_word_zip

from pdf_signer.core import convert, converter_find
from pdf_signer.core.convert_types import (
    ConvertCancelled,
    ConvertError,
    ConverterUnavailable,
)
from pdf_signer.core.office import (
    libreoffice,
    mac_cleanup,
    pages_macos,
    script_run,
    word_macos,
    word_macos_script,
)
from pdf_signer.core.office.mac_cleanup import script_argv
from pdf_signer.core.share.runner import RunResult, TreeOutcome, TreeResult

if sys.platform != "win32":
    import fcntl


@pytest.fixture
def word_source(tmp_path: Path) -> Path:
    source = tmp_path / "source.docx"
    _write_word_zip(source)
    return source


@pytest.mark.skipif(sys.platform == "win32", reason="macOS uses POSIX file locks")
def test_word_refuses_to_probe_while_another_conversion_holds_file_lock(
    word_source: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner = Mock(return_value=RunResult(0, "PDFSIGNER:state:running:1"))
    monkeypatch.setattr(word_macos, "run", runner)
    monkeypatch.setattr(
        script_run, "run_tree", Mock(return_value=TreeResult(TreeOutcome.TIMEOUT, None))
    )
    monkeypatch.setattr(
        mac_cleanup, "run", Mock(return_value=RunResult(0, "PDFSIGNER:ok"))
    )
    container = word_source.parent
    lock = container / ".pdf-signer-word.lock"
    # A separate open file description contends as another process would.
    if sys.platform != "win32":
        with lock.open("wb") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with pytest.raises(ConverterUnavailable):
                word_macos.WordMacConverter(container).convert(
                    word_source, container, None, timeout=10
                )
    runner.assert_not_called()


@pytest.mark.parametrize(
    ("outcome", "marker", "error"),
    [
        (TreeOutcome.DONE, "ok", None),
        (TreeOutcome.DONE, "failed", ConvertError),
        (TreeOutcome.DONE, "unavailable", ConverterUnavailable),
        (TreeOutcome.CANCELLED, "", ConvertCancelled),
        (TreeOutcome.TIMEOUT, "", ConvertError),
    ],
)
@pytest.mark.parametrize("snapshot", [("stopped", 0), ("running", 2)])
def test_word_cleanup_runs_with_saved_state_after_each_outcome(
    word_source: Path,
    monkeypatch: pytest.MonkeyPatch,
    outcome: TreeOutcome,
    marker: str,
    error: type[Exception] | None,
    snapshot: tuple[str, int],
) -> None:
    state, value = snapshot
    temp = word_source.parent
    outdir = temp / "out"
    outdir.mkdir()
    cancel = Event()
    monkeypatch.setattr(
        word_macos,
        "run",
        Mock(return_value=RunResult(0, f"PDFSIGNER:state:{state}:{value}")),
    )
    cleanup = Mock(return_value=RunResult(0, "PDFSIGNER:ok"))
    monkeypatch.setattr(mac_cleanup, "run", cleanup)
    copied_paths: list[Path] = []

    def fake_tree(
        argv: Sequence[str],
        *,
        env: Mapping[str, str] | None,
        cancel: Event | None,
        timeout: float,
        capture: bool,
    ) -> TreeResult:
        assert env is None
        assert capture
        assert 0 < timeout <= 10
        copied, output = map(Path, argv[-2:])
        copied_paths.append(copied)
        assert copied.read_bytes() == word_source.read_bytes()
        if marker == "ok":
            output.write_bytes(b"export")
        if outcome is TreeOutcome.CANCELLED:
            assert cancel is not None
            cancel.set()
        return TreeResult(outcome, 0 if marker else None, f"PDFSIGNER:{marker}")

    monkeypatch.setattr(script_run, "run_tree", fake_tree)
    converter = word_macos.WordMacConverter(temp)
    if error is None:
        converter.convert(word_source, outdir, cancel, timeout=10)
        assert (outdir / "source.pdf").read_bytes() == b"export"
    else:
        with pytest.raises(error):
            converter.convert(word_source, outdir, cancel, timeout=10)
    (copied,) = copied_paths
    cleanup.assert_called_once_with(
        script_argv(mac_cleanup._WORD_CLEANUP, state, str(value), str(copied)),
        timeout=5,
    )
    assert not copied.parent.exists()
    assert "set automation security to savedSecurity" in mac_cleanup._WORD_CLEANUP


@pytest.mark.parametrize(
    "script",
    [
        mac_cleanup._WORD_CLEANUP,
        mac_cleanup._PAGES_CLEANUP,
        pages_macos.SCRIPT,
        word_macos_script.CONVERT_SCRIPT,
    ],
    ids=["word-cleanup", "pages-cleanup", "pages-export", "word-export"],
)
def test_mac_office_quit_preserves_default_save_prompt(script: str) -> None:
    # Only closing the private conversion document may suppress a save prompt.
    for line in script.casefold().splitlines():
        if "quit" in line.split():
            assert line.rstrip().endswith("quit")


def test_word_cleanup_retries_then_disables_backend_for_session(
    word_source: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(word_macos, "_unsafe", Event())
    probe = Mock(return_value=RunResult(0, "PDFSIGNER:state:running:1"))
    monkeypatch.setattr(word_macos, "run", probe)
    tree = Mock(return_value=TreeResult(TreeOutcome.TIMEOUT, None))
    monkeypatch.setattr(script_run, "run_tree", tree)
    cleanup = Mock(side_effect=[RunResult(1, "PDFSIGNER:ok"), RunResult(0, "")])
    monkeypatch.setattr(mac_cleanup, "run", cleanup)
    converter = word_macos.WordMacConverter(word_source.parent)
    outdir = word_source.parent / "out"
    with pytest.raises(ConvertError, match=r"convert\.timeout"):
        converter.convert(word_source, outdir, None, timeout=10)
    assert cleanup.call_count == 2
    assert cleanup.call_args_list[0] == cleanup.call_args_list[1]
    assert not word_macos.word_session_safe()
    with pytest.raises(ConverterUnavailable):
        converter.convert(word_source, outdir, None, timeout=10)
    assert probe.call_count == tree.call_count == 1


@pytest.mark.parametrize("state", ["running", "stopped"])
def test_pages_timeout_closes_private_document_with_independent_cleanup(
    word_source: Path, monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    monkeypatch.setattr(pages_macos, "run", Mock(return_value=RunResult(0, state)))
    monkeypatch.setattr(
        script_run, "run_tree", Mock(return_value=TreeResult(TreeOutcome.TIMEOUT, None))
    )
    cleanup = Mock(return_value=RunResult(0, "PDFSIGNER:ok"))
    monkeypatch.setattr(mac_cleanup, "run", cleanup)
    with pytest.raises(ConvertError, match=r"convert\.timeout"):
        pages_macos.PagesConverter().convert(
            word_source, word_source.parent, None, timeout=10
        )
    cleanup.assert_called_once_with(
        script_argv(mac_cleanup._PAGES_CLEANUP, state, "0", str(word_source)), timeout=5
    )


def test_unavailable_native_helpers_fall_back_in_order_to_libreoffice(
    word_source: Path, pdf_factory: PdfFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    temp = word_source.parent
    lo = libreoffice.LibreOfficeConverter(
        converter_find.Converter(str(temp / "soffice"))
    )
    converters = [word_macos.WordMacConverter(temp), pages_macos.PagesConverter(), lo]
    monkeypatch.setattr(convert, "find_converters", lambda _suffix: converters)
    monkeypatch.setattr(
        word_macos, "run", Mock(return_value=RunResult(0, "PDFSIGNER:state:running:1"))
    )
    monkeypatch.setattr(pages_macos, "run", Mock(return_value=RunResult(0, "running")))
    monkeypatch.setattr(
        mac_cleanup, "run", Mock(return_value=RunResult(0, "PDFSIGNER:ok"))
    )
    order = []
    pdf = pdf_factory(count=1).read_bytes()

    def native_tree(argv: Sequence[str], **_kwargs: object) -> TreeResult:
        script = "\n".join(argv[1:-2])
        order.append(
            "word" if 'tell application "Microsoft Word"' in script else "pages"
        )
        output = Path(argv[-1])
        output.write_bytes(b"partial")
        return TreeResult(TreeOutcome.DONE, 0, "PDFSIGNER:unavailable")

    def lo_tree(argv: Sequence[str], **_kwargs: object) -> TreeResult:
        order.append("libreoffice")
        outdir = Path(argv[argv.index("--outdir") + 1])
        assert list(outdir.iterdir()) == []
        (outdir / "source.pdf").write_bytes(pdf)
        return TreeResult(TreeOutcome.DONE, 0)

    monkeypatch.setattr(script_run, "run_tree", native_tree)
    monkeypatch.setattr(libreoffice, "run_tree", lo_tree)
    monkeypatch.setattr(libreoffice, "network_namespace_launcher", lambda: None)
    assert convert.convert_to_pdf(word_source) == pdf
    assert order == ["word", "pages", "libreoffice"]
