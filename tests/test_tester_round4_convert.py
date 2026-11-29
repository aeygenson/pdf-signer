"""Adversarial checks of the converter chain and the LibreOffice argv."""

from pathlib import Path

import pytest

from pdf_signer.core.convert_types import ConvertCancelled, ConvertError
from pdf_signer.core.converter_find import Converter, missing_converter_key
from pdf_signer.core.office.libreoffice import build_argv
from pdf_signer.core.platform import HostOs, Probe

ODD_NAMES = ("a b.docx", "Отчёт.docx", 'it\'s "q".docx', "x;rm -rf y.docx")


@pytest.mark.parametrize("name", ODD_NAMES)
def test_argv_keeps_odd_paths_as_single_arguments(tmp_path: Path, name: str) -> None:
    src = tmp_path / "in" / name
    argv = build_argv(Converter("/opt/soffice"), tmp_path / "p", tmp_path / "out", src)
    assert argv[0] == "/opt/soffice"
    assert argv[-1] == str(src)
    assert argv[argv.index("--outdir") + 1] == str(tmp_path / "out")
    assert argv.count(str(src)) == 1
    assert "--convert-to" in argv


def _probe(host: HostOs) -> Probe:
    return Probe(
        host,
        {},
        Path("/h"),
        lambda _n: None,
        lambda _p: False,
        lambda _p: False,
        lambda *_a: None,
    )


@pytest.mark.parametrize(
    ("host", "key"),
    [
        (HostOs.WINDOWS, "convert.missing.windows"),
        (HostOs.MACOS, "convert.missing.macos"),
        (HostOs.LINUX, "convert.missing"),
    ],
)
def test_missing_key_per_host(host: HostOs, key: str) -> None:
    assert missing_converter_key(_probe(host)) == key


def test_error_types_are_distinct() -> None:
    assert not issubclass(ConvertCancelled, ConvertError)
