from dataclasses import dataclass
from pathlib import Path
from threading import Event
from typing import ClassVar

import pytest
from conftest import PdfFactory

from pdf_signer.core import convert
from pdf_signer.core.convert import ConvertCancelled, ConvertError, convert_to_pdf
from pdf_signer.core.convert_types import ConverterUnavailable


@dataclass
class _Converter:
    timeouts: list[float]
    pdf: bytes
    failure: Exception | None = None
    name: ClassVar[str] = "fixture"
    suffixes: ClassVar[frozenset[str]] = frozenset({".rtf"})

    def convert(
        self, src: Path, outdir: Path, cancel: Event | None, *, timeout: float
    ) -> None:
        assert cancel is None or not cancel.is_set()
        assert not list(outdir.iterdir())
        assert src.read_bytes() == rb"{\rtf1 Private copy}"
        self.timeouts.append(timeout)
        if self.failure is not None:
            (outdir / "partial.pdf").write_bytes(b"partial output")
            raise self.failure
        (outdir / f"{src.stem}.pdf").write_bytes(self.pdf)


def test_conversion_retries_only_unavailable_and_shares_one_budget(
    tmp_path: Path, pdf_factory: PdfFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "source.rtf"
    source.write_bytes(rb"{\rtf1 Private copy}")
    pdf = pdf_factory(count=1).read_bytes()
    timeouts: list[float] = []
    converters = [
        _Converter(timeouts, pdf, ConverterUnavailable()),
        _Converter(timeouts, pdf),
    ]
    clock = iter([10.0, 11.0, 13.0])
    monkeypatch.setattr(convert, "monotonic", lambda: next(clock))
    monkeypatch.setattr(convert, "find_converters", lambda _suffix: converters)

    assert convert_to_pdf(source, timeout=5.0) == pdf
    assert timeouts == [4.0, 2.0]
    assert source.read_bytes() == rb"{\rtf1 Private copy}"


@pytest.mark.parametrize(
    ("failure", "expected"),
    [
        (ConverterUnavailable(), "convert.unavailable"),
        (ConvertError("convert.failed"), "convert.failed"),
        (ConvertError("convert.timeout"), "convert.timeout"),
        (ConvertCancelled(), ""),
    ],
)
def test_conversion_reports_terminal_outcomes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: Exception, expected: str
) -> None:
    source = tmp_path / "source.rtf"
    source.write_bytes(rb"{\rtf1 Private copy}")
    timeouts: list[float] = []
    first = _Converter(timeouts, b"", failure)
    converters = (
        [first]
        if isinstance(failure, ConverterUnavailable)
        else [first, _Converter(timeouts, b"")]
    )
    monkeypatch.setattr(convert, "find_converters", lambda _suffix: converters)

    if expected:
        with pytest.raises(ConvertError) as caught:
            convert_to_pdf(source)
        assert caught.value.key == expected
    else:
        with pytest.raises(ConvertCancelled):
            convert_to_pdf(source)
    assert len(timeouts) == 1
