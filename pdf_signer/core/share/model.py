"""Describe share targets and results without a GUI dependency."""

from dataclasses import KW_ONLY, dataclass
from enum import StrEnum
from pathlib import Path
from typing import Protocol


class TargetId(StrEnum):
    """Identify the shared set of target types."""

    MAIL = "mail"
    SHARE_SHEET = "share_sheet"
    TELEGRAM = "telegram"
    WHATSAPP = "whatsapp"
    WHATSAPP_WEB = "whatsapp_web"
    EVERNOTE_WEB = "evernote_web"
    YAHOO_WEB = "yahoo_web"
    PHONE = "phone"
    SHOW_IN_FOLDER = "show_in_folder"
    COPY_FILE = "copy_file"


@dataclass(frozen=True, slots=True)
class ShareChoice:
    """Describe an opaque choice and its display label."""

    id: str
    label: str


@dataclass(frozen=True, slots=True)
class ShareTarget:
    """Describe one target and its current availability."""

    id: str
    label_key: str
    _: KW_ONLY
    available: bool
    hint_key: str | None = None
    choices: tuple[ShareChoice, ...] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class ShareResult:
    """Report an outcome and any clipboard work for the GUI thread."""

    ok: bool
    error_key: str | None = None
    notice_key: str | None = None
    copy_file: bool = False


class ShareBackend(Protocol):
    """Supply and execute the current platform's share targets."""

    def targets(self) -> list[ShareTarget]:
        """Probe local target availability."""
        ...

    def share(self, target_id: str, path: Path, choice: str | None) -> ShareResult:
        """Share a resolved file using the latest discovery results."""
        ...
