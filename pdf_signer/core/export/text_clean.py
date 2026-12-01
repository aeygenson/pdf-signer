"""Normalize PDF text for consumption by XML-based formats."""

import re
from typing import Final

_INVALID: Final = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
PARAGRAPH_LIMIT: Final = 100_000
CELL_LIMIT: Final = 32_000


def clean_text(text: str) -> str:
    """Remove forbidden XML characters and collapse whitespace."""
    return " ".join(_INVALID.sub("", text).split())
