import json
import logging
import sys
import tempfile
from pathlib import Path
from typing import Final
from zipfile import ZipFile

import pymupdf
import pytest
from conftest import PdfFactory

from pdf_signer.core import convert, converter_find
from pdf_signer.core.convert import ConvertError, convert_to_pdf
from pdf_signer.core.converter_find import Converter, find_converter
from pdf_signer.core.document import PdfDocument, PdfOpenError
from pdf_signer.core.save import default_save_name

_FAKE: Final = """import json
import shutil
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

mode, marker, fixture, *args = sys.argv[1:]
profile = Path(unquote(urlsplit(args[0].split("=", 1)[1]).path))
outdir, source = map(Path, args[-2:])
(source.parent / f".~lock.{source.name}#").touch()
Path(marker).write_text(json.dumps({
    "args": args,
    "profile": (profile / "user" / "registrymodifications.xcu").read_text(),
    "source": source.read_bytes().hex(),
}))
output = outdir / source.with_suffix(".pdf").name
if mode == "exit":
    shutil.copyfile(fixture, output)
    sys.exit(7)
if mode == "empty":
    output.touch()
if mode == "invalid":
    output.write_bytes(b"not a PDF")
if mode == "copy":
    shutil.copyfile(fixture, output)
if mode == "fallback":
    shutil.copyfile(fixture, outdir / "alternate.pdf")
"""


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    workspace = tmp_path / "workspaces"
    workspace.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(workspace))
    return workspace


def _fake(mode: str, tmp_path: Path, fixture: Path) -> tuple[Converter, Path]:
    script = tmp_path / "fake office.py"
    script.write_text(_FAKE, encoding="utf-8")
    marker = tmp_path / "received.json"
    converter = Converter(
        sys.executable, (str(script), mode, str(marker), str(fixture))
    )
    return converter, marker


def _office_container(source: Path) -> bytes:
    with ZipFile(source, "w") as archive:
        archive.writestr("mimetype", "application/vnd.oasis.opendocument.text")
    return source.read_bytes()


@pytest.mark.parametrize("mode", ["copy", "fallback"])
def test_conversion_passes_exact_arguments_and_keeps_source_private(
    mode: str,
    tmp_path: Path,
    workspace: Path,
    pdf_factory: PdfFactory,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(convert, "network_namespace_launcher", lambda: None)
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    source = source_dir / "-Договор 'одинарные' и \"двойные\".docx"
    original = _office_container(source)
    before = source.stat()
    fixture = pdf_factory(count=1)
    converter, marker = _fake(mode, tmp_path, fixture)
    with caplog.at_level(logging.INFO, logger=convert.__name__):
        assert convert_to_pdf(source, converter=converter) == fixture.read_bytes()
    result = json.loads(marker.read_text(encoding="utf-8"))
    args = result["args"]
    copied = Path(args[-1])
    job = copied.parent.parent
    assert job.parent == workspace
    assert args == [
        f"-env:UserInstallation={(job / 'profile').as_uri()}",
        "--headless",
        "--invisible",
        "--norestore",
        "--nolockcheck",
        "--nodefault",
        "--nologo",
        "--convert-to",
        "pdf",
        "--outdir",
        str(job / "out"),
        str(job / "in" / source.name),
    ]
    assert 'oor:name="MacroSecurityLevel" oor:op="fuse"><value>3' in result["profile"]
    assert (
        'oor:name="DisableMacrosExecution" oor:op="fuse"><value>true'
        in result["profile"]
    )
    assert bytes.fromhex(result["source"]) == original
    assert source.read_bytes() == original
    assert source.stat().st_mtime_ns == before.st_mtime_ns
    assert list(source_dir.iterdir()) == [source]
    assert not list(workspace.iterdir())
    assert [record.getMessage() for record in caplog.records] == [
        "Conversion mode for .docx: links-disabled",
        "Conversion of .docx finished: done",
    ]


@pytest.mark.parametrize("mode", ["exit", "missing", "empty", "invalid", "encrypted"])
def test_conversion_rejects_bad_results_and_cleans_workspace(
    mode: str,
    tmp_path: Path,
    workspace: Path,
    pdf_factory: PdfFactory,
) -> None:
    source = tmp_path / "source.odt"
    original = _office_container(source)
    if mode == "encrypted":
        fixture = pdf_factory(
            count=1, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="test-password"
        )
    else:
        fixture = pdf_factory(count=1)
    converter, marker = _fake(
        "copy" if mode == "encrypted" else mode, tmp_path, fixture
    )
    with pytest.raises(ConvertError, match=r"^convert\.failed$"):
        convert_to_pdf(source, converter=converter)
    assert marker.is_file()
    assert not list(workspace.iterdir())
    assert source.read_bytes() == original
    assert not list(tmp_path.glob(".~lock.*"))


def test_missing_launcher_and_input_report_distinct_errors(
    workspace: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "missing.doc"
    monkeypatch.setattr(convert, "find_converter", lambda: None)
    monkeypatch.setattr(convert, "TemporaryDirectory", pytest.fail)
    with pytest.raises(ConvertError, match=r"^convert\.missing$"):
        convert_to_pdf(source)
    monkeypatch.setattr(convert, "TemporaryDirectory", tempfile.TemporaryDirectory)
    with pytest.raises(ConvertError, match=r"^error\.missing$"):
        convert_to_pdf(source, converter=Converter(sys.executable))
    assert not list(workspace.iterdir())


def test_directory_input_is_rejected_before_launch(
    workspace: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "directory.rtf"
    source.mkdir()
    monkeypatch.setattr(convert, "run_tree", pytest.fail)
    with pytest.raises(ConvertError, match=r"^convert\.failed$"):
        convert_to_pdf(source, converter=Converter(sys.executable))
    assert not list(workspace.iterdir())
    assert source.is_dir()


@pytest.mark.parametrize(
    ("member", "payload"),
    [
        (
            "[Content_Types].xml",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
        ),
        (
            "[Content_Types].xml",
            "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml",
        ),
        ("mimetype", "application/vnd.oasis.opendocument.spreadsheet"),
        ("ordinary.txt", "Private document"),
        ("[Content_Types].xml", ""),
        ("corrupt", ""),
    ],
)
def test_invalid_zip_never_starts_converter(
    member: str,
    payload: str,
    tmp_path: Path,
    workspace: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "renamed.docx"
    with ZipFile(source, "w") as archive:
        if member == "[Content_Types].xml" and payload:
            payload = (
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                f'<Override PartName="/document.xml" ContentType="{payload}"/></Types>'
            )
            archive.writestr("document.xml", "document")
        archive.writestr(member, payload)
    if member == "corrupt":
        source.write_bytes(source.read_bytes()[:32])
    monkeypatch.setattr(convert, "run_tree", pytest.fail)
    with pytest.raises(ConvertError, match=r"^convert\.failed$"):
        convert_to_pdf(source, converter=Converter(sys.executable))
    assert not list(workspace.iterdir())


@pytest.mark.parametrize(
    ("programs", "snap_found", "expected"),
    [
        (
            {"soffice": "/test/soffice", "libreoffice": "/test/libreoffice"},
            False,
            "soffice",
        ),
        ({"libreoffice": "/test/libreoffice"}, False, "libreoffice"),
        ({}, True, "libreoffice"),
        ({"flatpak": "/test/flatpak"}, False, None),
    ],
)
def test_converter_lookup_precedence(
    programs: dict[str, str], *, snap_found: bool, expected: str | None, tmp_path: Path
) -> None:
    found = find_converter(
        platform="linux",
        which=programs.get,
        is_file=lambda _path: snap_found,
        home=tmp_path,
    )
    if expected is None:
        assert found is None
    else:
        assert found is not None
        assert Path(found.program).name == expected
        assert found.kind == ("snap" if snap_found else "native")


def test_converter_flatpak_grants_workspace_and_other_platforms_skip_lookup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = "org.libreoffice.LibreOffice"
    monkeypatch.setattr(
        converter_find,
        "linux_office_locations",
        lambda home: (home / "snap", (home / "system", home / "user")),
    )
    (tmp_path / "user" / "app" / app).mkdir(parents=True)
    which = {"flatpak": "/test/flatpak"}.get
    found = find_converter(platform="linux", which=which, home=tmp_path)
    assert found is not None
    assert found.kind == "flatpak"
    assert found.argv(["--headless"], tmp_path) == [
        "/test/flatpak",
        "run",
        "--command=soffice",
        "--unshare=network",
        f"--filesystem={tmp_path}",
        app,
        "--headless",
    ]
    assert find_converter(platform="win32", which=pytest.fail) is None
    assert find_converter(platform="darwin", which=pytest.fail) is None


def test_converted_document_provenance_and_save_names(pdf_factory: PdfFactory) -> None:
    source = Path("agreement.docx")
    with pytest.raises(PdfOpenError, match=r"^error\.invalid$"):
        PdfDocument.from_converted(b"bad bytes", source)
    document = PdfDocument.from_converted(pdf_factory(count=1).read_bytes(), source)
    try:
        assert document.path is None
        assert document.converted_from == source.absolute()
        assert document.suggested_path == source.absolute().with_suffix(".pdf")
        assert default_save_name(document, edited=False) == document.suggested_path
        assert default_save_name(document) == source.absolute().with_name(
            "agreement_signed.pdf"
        )
        assert (
            default_save_name(document, "_flat", edited=False).name
            == "agreement_flat.pdf"
        )
    finally:
        document.close()
