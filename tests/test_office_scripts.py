import shutil
from base64 import b64decode
from pathlib import Path
from threading import Event
from unittest.mock import Mock
from zipfile import ZipFile

import pytest

from pdf_signer.core.convert_types import (
    ConvertCancelled,
    ConvertError,
    ConverterUnavailable,
)
from pdf_signer.core.office import (
    mac_cleanup,
    pages_macos,
    script_run,
    word_macos,
    word_windows,
)
from pdf_signer.core.office.mac_cleanup import script_argv
from pdf_signer.core.office.word_macos_script import CONVERT_SCRIPT, PROBE_SCRIPT
from pdf_signer.core.office.word_windows_script import SCRIPT as WINDOWS_SCRIPT
from pdf_signer.core.share.runner import RunResult, TreeOutcome, TreeResult

_PATHS = [
    "a b.docx",
    "Договор №1.docx",
    "it's.docx",
    'q"uote.docx',
    "a;b&c$d.docx",
    "$(touch x).docx",
    "a`b.docx",
    "a;b.docx",
    "-x.docx",
]


@pytest.mark.parametrize("name", _PATHS)
def test_windows_word_exact_argv_and_path_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    src, outdir = tmp_path / name, tmp_path / "out"
    powershell = tmp_path / "powershell.exe"
    cancel = Event()
    tree = Mock(return_value=TreeResult(TreeOutcome.DONE, 0, "PDFSIGNER:ok"))
    monkeypatch.setattr(word_windows, "word_link_risk", lambda _src: False)
    monkeypatch.setattr(script_run, "run_tree", tree)

    word_windows.WordWindowsConverter(powershell, tmp_path / "taskkill.exe").convert(
        src, outdir, cancel, timeout=20
    )

    (argv,), kwargs = tree.call_args
    assert argv[:-1] == [
        str(powershell),
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy",
        "Bypass",
        "-EncodedCommand",
    ]
    assert b64decode(argv[-1]).decode("utf-16le") == WINDOWS_SCRIPT
    assert name not in WINDOWS_SCRIPT
    assert WINDOWS_SCRIPT.index("Write-Output 'PDFSIGNER:started'") < (
        WINDOWS_SCRIPT.index("New-Object -ComObject Word.Application")
    )
    assert WINDOWS_SCRIPT.index(
        "$word.AutomationSecurity -eq 3"
    ) < WINDOWS_SCRIPT.index("$word.Documents.Open")
    assert "Options." not in WINDOWS_SCRIPT
    assert "GetActiveObject" not in WINDOWS_SCRIPT
    assert "$server.StartTime.ToFileTimeUtc()" in WINDOWS_SCRIPT
    env = kwargs.pop("env")
    assert kwargs == {"cancel": cancel, "timeout": 20, "capture": True}
    assert env["PDFSIGNER_SRC"] == str(src)
    assert env["PDFSIGNER_OUT"] == str(outdir / src.with_suffix(".pdf").name)
    assert env["PDFSIGNER_PID"] == str(tmp_path / "word.pid")


@pytest.mark.parametrize("name", _PATHS)
def test_mac_scripts_keep_paths_as_separate_arguments(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    src, outdir = tmp_path / name, tmp_path / "out"
    tree = Mock(return_value=TreeResult(TreeOutcome.DONE, 0, "PDFSIGNER:ok"))
    monkeypatch.setattr(script_run, "run_tree", tree)
    monkeypatch.setattr(pages_macos, "run", Mock(return_value=RunResult(0, "running")))
    monkeypatch.setattr(
        word_macos, "run", Mock(return_value=RunResult(0, "PDFSIGNER:state:stopped:0"))
    )
    monkeypatch.setattr(
        mac_cleanup, "run", Mock(return_value=RunResult(0, "PDFSIGNER:ok"))
    )
    monkeypatch.setattr(word_macos, "word_link_risk", lambda _src: False)
    # A double quote is valid on macOS. Keep these path fixtures virtual on all hosts.
    monkeypatch.setattr(shutil, "copyfile", Mock())
    monkeypatch.setattr(shutil, "move", Mock())

    pages_macos.PagesConverter().convert(src, outdir, None, timeout=20)
    pages_argv = tree.call_args.args[0]
    word_macos.WordMacConverter(tmp_path).convert(src, outdir, None, timeout=20)
    word_argv = tree.call_args.args[0]
    word_src = Path(word_argv[-2])
    output_name = src.with_suffix(".pdf").name
    assert word_src.name == name
    assert word_src.parent.parent == tmp_path
    assert not word_src.parent.exists()
    for argv, script, source, output in (
        (pages_argv, pages_macos.SCRIPT, src, outdir / output_name),
        (word_argv, CONVERT_SCRIPT, word_src, word_src.with_suffix(".pdf")),
    ):
        expected = [str(Path("/usr/bin/osascript"))]
        for line in script.splitlines():
            expected.extend(("-e", line))
        assert argv == [*expected, str(source), str(output)]
        assert name not in script
    assert CONVERT_SCRIPT.index("set automation security to 3") < CONVERT_SCRIPT.index(
        "open file name"
    )
    assert "with read only" in CONVERT_SCRIPT
    assert "set automation security to savedSecurity" in CONVERT_SCRIPT


@pytest.mark.parametrize(
    ("process", "status", "error"),
    [
        (
            TreeResult(TreeOutcome.DONE, 0, "leading\nPDFSIGNER:ok\n\n"),
            script_run.HelperStatus.OK,
            None,
        ),
        (
            TreeResult(TreeOutcome.DONE, 0, "PDFSIGNER:unavailable"),
            script_run.HelperStatus.UNAVAILABLE,
            ConverterUnavailable,
        ),
        (
            TreeResult(TreeOutcome.DONE, 0, "PDFSIGNER:failed"),
            script_run.HelperStatus.FAILED,
            ConvertError,
        ),
        (
            TreeResult(TreeOutcome.DONE, 0, "PDFSIGNER:ok\ntrailing"),
            script_run.HelperStatus.FAILED,
            ConvertError,
        ),
        (
            TreeResult(TreeOutcome.DONE, 1, "PDFSIGNER:ok"),
            script_run.HelperStatus.FAILED,
            ConvertError,
        ),
        (
            TreeResult(TreeOutcome.FAILED, None),
            script_run.HelperStatus.FAILED,
            ConvertError,
        ),
        (
            TreeResult(TreeOutcome.CANCELLED, None, "PDFSIGNER:ok"),
            script_run.HelperStatus.CANCELLED,
            ConvertCancelled,
        ),
        (
            TreeResult(TreeOutcome.TIMEOUT, None),
            script_run.HelperStatus.TIMEOUT,
            ConvertError,
        ),
    ],
)
def test_helper_result_uses_exit_status_and_last_stdout_marker(
    monkeypatch: pytest.MonkeyPatch,
    process: TreeResult,
    status: script_run.HelperStatus,
    error: type[Exception] | None,
) -> None:
    monkeypatch.setattr(script_run, "run_tree", Mock(return_value=process))
    result = script_run.run_helper(["helper"], {}, None, 10)
    assert result == script_run.HelperResult(
        status, process.outcome, process.output, process.returncode
    )
    if error is None:
        script_run.raise_for(result)
    else:
        with pytest.raises(error) as caught:
            script_run.raise_for(result)
        if status is script_run.HelperStatus.TIMEOUT:
            assert str(caught.value) == "convert.timeout"


@pytest.mark.parametrize(
    "pid",
    [
        None,
        b"1234:134000000000000000",
        b"1234",
        b"0",
        b"12 /F",
        b"12345678901",
        b"123\n",
    ],
)
@pytest.mark.parametrize(
    "outcome", [TreeOutcome.CANCELLED, TreeOutcome.TIMEOUT, TreeOutcome.FAILED]
)
def test_windows_word_kills_only_pid_recorded_by_helper(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    pid: bytes | None,
    outcome: TreeOutcome,
) -> None:
    src = tmp_path / "safe.docx"
    _write_word_zip(src)
    if pid is not None:
        (tmp_path / "word.pid").write_bytes(pid)
    monkeypatch.setattr(
        script_run, "run_tree", Mock(return_value=TreeResult(outcome, None))
    )
    kill = Mock()
    monkeypatch.setattr(word_windows, "terminate_word", kill)
    taskkill = tmp_path / "taskkill.exe"
    converter = word_windows.WordWindowsConverter(tmp_path / "powershell.exe", taskkill)
    with pytest.raises(
        ConvertCancelled if outcome is TreeOutcome.CANCELLED else ConvertError
    ):
        converter.convert(src, tmp_path / "out", None, timeout=10)
    if pid == b"1234:134000000000000000":
        kill.assert_called_once_with(taskkill, 1234, 134000000000000000)
    else:
        kill.assert_not_called()


def _write_word_zip(src: Path, *, risky: bool = False) -> None:
    with ZipFile(src, "w") as package:
        package.writestr(
            "[Content_Types].xml",
            (
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Override PartName="/word/document.xml" ContentType="application/'
                'vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                "</Types>"
            ),
        )
        package.writestr("_rels/.rels", "<Relationships/>")
        package.writestr("word/document.xml", "<document/>")
        if risky:
            package.writestr(
                "word/settings.xml", "<settings><updateFields/></settings>"
            )


def test_both_word_backends_scan_before_starting_a_helper(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    src = tmp_path / "risky.docx"
    _write_word_zip(src, risky=True)
    runner = Mock()
    monkeypatch.setattr(script_run, "run_tree", runner)
    monkeypatch.setattr(word_macos, "run", runner)
    for converter in (
        word_macos.WordMacConverter(tmp_path),
        word_windows.WordWindowsConverter(
            tmp_path / "powershell.exe", tmp_path / "taskkill.exe"
        ),
    ):
        with pytest.raises(ConverterUnavailable):
            converter.convert(src, tmp_path / "out", None, timeout=10)
    runner.assert_not_called()


def test_mac_word_probe_requires_a_known_security_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    src = tmp_path / "safe.docx"
    _write_word_zip(src)
    probe = Mock(return_value=RunResult(0, "PDFSIGNER:state:running:99"))
    runner = Mock()
    monkeypatch.setattr(word_macos, "run", probe)
    monkeypatch.setattr(script_run, "run_tree", runner)
    monkeypatch.setattr(mac_cleanup, "run", runner)
    with pytest.raises(ConverterUnavailable):
        word_macos.WordMacConverter(tmp_path).convert(
            src, tmp_path / "out", None, timeout=10
        )
    probe.assert_called_once_with(script_argv(PROBE_SCRIPT), timeout=5)
    runner.assert_not_called()
