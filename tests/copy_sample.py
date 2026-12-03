from pathlib import Path

import pymupdf

FONT = Path(__file__).resolve().parents[1] / "pdf_signer/resources/fonts/DejaVuSans.ttf"
CYRILLIC = "Привет мир"
SAMPLE_TEXT = f"Latin word!\n{CYRILLIC}"


def insert_lines(page: pymupdf.Page) -> None:
    for y, text in ((50, "Latin word!"), (75, CYRILLIC)):
        page.insert_text((30, y), text, fontname="dejavu", fontfile=str(FONT))
