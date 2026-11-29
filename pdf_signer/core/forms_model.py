"""Represent AcroForm widgets and changes without UI dependencies."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from .geometry import Rect

MAX_VALUE_CHARS: Final = 10_000
READ_ONLY: Final = 1
MULTILINE: Final = 1 << 12
PASSWORD: Final = 1 << 13
NO_TOGGLE_OFF: Final = 1 << 14
RADIO: Final = 1 << 15
PUSH_BUTTON: Final = 1 << 16
COMBO: Final = 1 << 17
EDIT: Final = 1 << 18
FILE_SELECT: Final = 1 << 20
MULTI_SELECT: Final = 1 << 21
COMB: Final = 1 << 24


class FieldKind(StrEnum):
    """Identify a widget by its form field type and flags."""

    TEXT = "text"
    CHECKBOX = "checkbox"
    RADIO = "radio"
    COMBO = "combo"
    LIST = "list"
    SIGNATURE = "signature"
    UNSUPPORTED = "unsupported"


type FieldValue = str | tuple[str, ...]


@dataclass(frozen=True, slots=True)
class FormField:
    """Describe a visible widget in unrotated, crop-relative PDF points."""

    xref: int
    field_xref: int
    page: int
    rect: Rect
    kind: FieldKind
    name: str
    editable: bool
    multiline: bool
    max_length: int
    comb: bool
    combo_edit: bool
    multi_select: bool
    options: tuple[tuple[str, str], ...]
    on_state: str
    value: FieldValue
    font_size: float
    order: int
    selected: bool = False
    no_toggle_off: bool = False


@dataclass(frozen=True, slots=True)
class FieldChange:
    """Identify a field owner and its values before and after an edit."""

    field_xref: int
    old: FieldValue
    new: FieldValue
    old_widget: int | None = None
    new_widget: int | None = None


class FormError(Exception):
    """Report a form failure with a translation key."""

    def __init__(self, key: str) -> None:
        """Store the key without including document data."""
        super().__init__(key)
        self.key = key
