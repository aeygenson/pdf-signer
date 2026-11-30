from platform_marks import needs_libreoffice

from pdf_signer.core.converter_find import find_libreoffice


def test_libreoffice_is_found() -> None:
    converter = find_libreoffice()
    if converter is None:
        needs_libreoffice()
