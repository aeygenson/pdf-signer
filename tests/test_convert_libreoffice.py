import sys
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep
from typing import Final
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pymupdf
import pytest
from platform_marks import needs_libreoffice
from real_process_tree import process_query

from pdf_signer.core.bake import bake
from pdf_signer.core.convert import ConvertError, convert_to_pdf
from pdf_signer.core.converter_find import Converter, find_libreoffice
from pdf_signer.core.document import PdfDocument
from pdf_signer.core.office import libreoffice as office
from pdf_signer.core.overlay import Kind, OverlayItem
from pdf_signer.core.save import default_save_name, save_pdf
from pdf_signer.core.share.runner import TreeOutcome, TreeResult, run_tree
from pdf_signer.library.imaging import make_png

_WORD: Final = "Договор"
_FODT: Final = f"""<?xml version="1.0" encoding="UTF-8"?>
<office:document
 xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 office:mimetype="application/vnd.oasis.opendocument.text" office:version="1.3">
 <office:body><office:text><text:p>{_WORD} для подписи</text:p></office:text></office:body>
</office:document>
"""


@pytest.fixture
def libreoffice() -> Converter:
    converter = find_libreoffice()
    if converter is None:
        needs_libreoffice()
    return converter


def test_installed_libreoffice_declares_the_macro_disable_option(
    libreoffice: Converter,
) -> None:
    program = Path(libreoffice.program).resolve()
    registry = program.parent.parent / "share" / "registry" / "main.xcd"
    if libreoffice.kind != "native" or not registry.is_file():
        pytest.skip(
            "LibreOffice installation does not expose its native registry schema"
        )
    name = "{http://openoffice.org/2001/registry}name"
    schema = ET.parse(registry).getroot()  # noqa: S314  # PY-SEC-1: Read the installed LibreOffice schema.
    assert (
        schema.find(
            f"./*[@{name}='Common']/component/group[@{name}='Security']"
            f"/group[@{name}='Scripting']/prop[@{name}='DisableMacrosExecution']"
        )
        is not None
    )


def _make_document(converter: Converter, workspace: Path, extension: str) -> Path:
    source = workspace / "fixture.fodt"
    source.write_text(_FODT, encoding="utf-8")
    profile = (workspace / "fixture-profile").as_uri()
    args = [
        f"-env:UserInstallation={profile}",
        "--headless",
        "--convert-to",
        extension,
        "--outdir",
        str(workspace),
        str(source),
    ]
    assert run_tree(converter.argv(args, workspace), timeout=30) == TreeResult(
        TreeOutcome.DONE, 0
    )
    fixture = source.with_suffix(f".{extension}")
    target = workspace / f"Подписать 'копию'.{extension}"
    return fixture.rename(target)


@pytest.mark.parametrize("extension", ["docx", "odt", "doc", "rtf"])
def test_real_writer_conversion_can_be_searched_and_signed(
    extension: str, tmp_path: Path, libreoffice: Converter
) -> None:
    source = _make_document(libreoffice, tmp_path, extension)
    original = source.read_bytes()
    before = set(tmp_path.iterdir())
    data = convert_to_pdf(source, converter=libreoffice)
    assert set(tmp_path.iterdir()) == before
    assert source.read_bytes() == original
    document = PdfDocument.from_converted(data, source)
    try:
        assert document.search(_WORD)
        signature = make_png(bytes([255, 0]) * 300, 600, 1, (5, 23, 70))
        overlay = OverlayItem(
            1, Kind.SIGNATURE, 0, (90, 150, 210, 210), image="signature"
        )
        target = default_save_name(document)
        assert target == source.with_name(f"{source.stem}_signed.pdf")
        signed = bake(document, [overlay], images={"signature": signature})
        save_pdf(signed, target, source=source, expected_pages=1, overwrite=False)
    finally:
        document.close()
    with pymupdf.open(target) as saved:
        assert saved[0].search_for(_WORD)
        assert saved[0].get_images()
    assert source.read_bytes() == original


@pytest.mark.parametrize(
    ("extension", "names"),
    [
        ("docx", ("a b.docx", "Договор №1.docx", "it's.docx")),
        ("odt", ("a b.odt",)),
    ],
    ids=["docx", "odt"],
)
def test_real_writer_conversion_with_path_characters(
    extension: str, names: tuple[str, ...], tmp_path: Path, libreoffice: Converter
) -> None:
    sample = _make_document(libreoffice, tmp_path, extension).read_bytes()
    for name in names:
        source = tmp_path / name
        source.write_bytes(sample)
        with pymupdf.open(stream=convert_to_pdf(source, converter=libreoffice)) as pdf:
            assert pdf[0].search_for(_WORD), name


@pytest.mark.parametrize("extension", ["doc", "docx", "odt"])
def test_real_writer_accepts_rtf_with_another_office_extension(
    extension: str, tmp_path: Path, libreoffice: Converter
) -> None:
    source = tmp_path / f"writer document.{extension}"
    source.write_bytes(rb"{\rtf1\ansi Hello world}")
    data = convert_to_pdf(source, converter=libreoffice)
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        assert pdf[0].search_for("Hello world")


@pytest.mark.parametrize("extension", ["docx", "odt", "doc", "rtf"])
def test_real_writer_rejects_plain_text_mislabeled_as_an_office_file(
    extension: str, tmp_path: Path, libreoffice: Converter
) -> None:
    source = tmp_path / f"corrupt.{extension}"
    source.write_bytes(b"not an office document")
    with pytest.raises(ConvertError, match=r"^convert\.failed$"):
        convert_to_pdf(source, converter=libreoffice)


def test_real_conversion_leaves_another_libreoffice_session_running(
    tmp_path: Path, libreoffice: Converter
) -> None:
    source = _make_document(libreoffice, tmp_path, "docx")
    other_source = tmp_path / "other.docx"
    other_source.write_bytes(source.read_bytes())
    profile = tmp_path / "other-profile"
    args = [
        f"-env:UserInstallation={profile.as_uri()}",
        "--headless",
        "--norestore",
        f"--accept=pipe,name={tmp_path.name};urp;StarOffice.ComponentContext",
        str(other_source),
    ]
    cancel = Event()
    lock = tmp_path / ".~lock.other.docx#"
    with ThreadPoolExecutor(max_workers=1) as pool:
        other = pool.submit(
            run_tree,
            libreoffice.argv(args, tmp_path),
            timeout=45,
            cancel=cancel,
        )
        try:
            deadline = monotonic() + 10
            while not lock.is_file() and not other.done() and monotonic() < deadline:
                sleep(0.05)
            assert lock.is_file()
            assert not other.done()
            assert convert_to_pdf(source, converter=libreoffice)
            assert not other.done()
            assert lock.is_file()
            assert not (tmp_path / f".~lock.{source.name}#").exists()
        finally:
            cancel.set()
        assert other.result(timeout=3).outcome == TreeOutcome.CANCELLED


def test_odt_content_converts_under_docx_suffix(
    tmp_path: Path, libreoffice: Converter
) -> None:
    source = _make_document(libreoffice, tmp_path, "odt")
    renamed = source.rename(source.with_suffix(".docx"))
    with pymupdf.open(stream=convert_to_pdf(renamed, converter=libreoffice)) as pdf:
        assert pdf[0].search_for(_WORD)


@pytest.mark.parametrize("outcome", [TreeOutcome.CANCELLED, TreeOutcome.TIMEOUT])
def test_real_writer_interruption_cleans_up_workspace(
    outcome: TreeOutcome, tmp_path: Path, libreoffice: Converter
) -> None:
    with TemporaryDirectory(dir=tmp_path, prefix="writer-interrupt-") as directory:
        workspace = Path(directory)
        source = workspace / "fixture.fodt"
        source.write_text(_FODT, encoding="utf-8")
        argv = libreoffice.argv(
            [
                f"-env:UserInstallation={(workspace / 'profile').as_uri()}",
                "--headless",
                "--norestore",
                f"--accept=pipe,name={workspace.name};urp;StarOffice.ComponentContext",
                str(source),
            ],
            workspace,
        )
        cancel = Event()
        with ThreadPoolExecutor(max_workers=1) as pool:
            result = pool.submit(run_tree, argv, timeout=10, cancel=cancel)
            lock = workspace / ".~lock.fixture.fodt#"
            deadline = monotonic() + 8
            try:
                while (
                    not lock.is_file() and not result.done() and monotonic() < deadline
                ):
                    sleep(0.05)
                assert lock.is_file(), "LibreOffice did not open the test document"
            finally:
                if outcome is TreeOutcome.CANCELLED:
                    cancel.set()
            assert result.result(timeout=15).outcome is outcome
    assert not workspace.exists()
    if sys.platform != "win32":
        processes = process_query(["/bin/ps", "-eo", "args"])
        processes.check_returncode()
        assert not any(
            "soffice" in command and workspace.name in command
            for command in processes.stdout.splitlines()
        )


def _add_linked_image(source: Path, url: str) -> Path:
    target = source.with_name("linked.odt")
    frame = (
        '<draw:frame text:anchor-type="as-char" svg:width="1in" svg:height="1in">'
        f'<draw:image xlink:href="{url}" xlink:type="simple" '
        'xlink:show="embed" xlink:actuate="onLoad"/></draw:frame>'
    )
    with ZipFile(source) as original, ZipFile(target, "w") as modified:
        for entry in original.infolist():
            data = original.read(entry)
            if entry.filename == "content.xml":
                assert b"</text:p>" in data
                data = data.replace(b"</text:p>", frame.encode() + b"</text:p>", 1)
            modified.writestr(entry, data)
    return target


@pytest.mark.parametrize("mode", ["links-disabled", "isolated"])
def test_real_conversion_does_not_fetch_linked_image(
    mode: str, tmp_path: Path, libreoffice: Converter, monkeypatch: pytest.MonkeyPatch
) -> None:
    if mode == "links-disabled":
        if libreoffice.kind == "flatpak":
            pytest.skip("Flatpak always disables network access")
        monkeypatch.setattr(office, "network_namespace_launcher", lambda: None)
    elif libreoffice.kind == "snap" or (
        libreoffice.kind == "native" and office.network_namespace_launcher() is None
    ):
        pytest.skip("Native network namespace probe failed or launcher is Snap")
    request_received = Event()

    class ImageHandler(BaseHTTPRequestHandler):
        def do_HEAD(self) -> None:
            request_received.set()
            self.send_response_only(404)
            self.end_headers()

        def do_GET(self) -> None:
            self.do_HEAD()

    with HTTPServer(("127.0.0.1", 0), ImageHandler) as server:
        source = _add_linked_image(
            _make_document(libreoffice, tmp_path, "odt"),
            f"http://127.0.0.1:{server.server_port}/linked.png",
        )
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(server.serve_forever, 0.05)
            try:
                data = convert_to_pdf(source, converter=libreoffice)
            finally:
                server.shutdown()
            future.result()
    with pymupdf.open(stream=data) as pdf:
        assert pdf[0].search_for(_WORD)
    assert not request_received.is_set()
