"""Read, recover, and write the private signature library index."""

import json
import logging
from dataclasses import asdict
from datetime import UTC, datetime
from itertools import islice
from pathlib import Path

from PySide6.QtCore import QObject

from pdf_signer.core.fsutil import (
    atomic_write_bytes,
    ensure_private_dir,
    read_private_bytes,
    validate_private_file,
)
from pdf_signer.i18n import tr
from pdf_signer.paths import library_dir, library_index, signature_dir

from .imaging import png_info
from .model import (
    MAX_BYTES,
    MAX_SIDE,
    MIN_WIDTH,
    SIGNATURE,
    LibraryError,
    LibraryItem,
    Person,
    defaults,
    parse_library,
    valid_id,
)

log = logging.getLogger("pdf_signer.library.store")
_INDEX_LIMIT = 2_000_000


def _size(png: bytes) -> tuple[int, int]:
    if (
        len(png) <= MAX_BYTES
        and png.startswith(b"\x89PNG\r\n\x1a\n")
        and len(png) >= 24
    ):
        w = int.from_bytes(png[16:20], "big")
        h = int.from_bytes(png[20:24], "big")
        if (
            MIN_WIDTH <= w <= MAX_SIDE
            and 1 <= h <= MAX_SIDE
            and png_info(png) == (w, h, True, True)
        ):
            return w, h
    raise LibraryError("library.bad_image")


def _created() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


class LibraryStorage(QObject):
    """Keep the private index and image locations used by the library."""

    def __init__(self, root: Path | None = None) -> None:
        """Load the library rooted at the specified directory."""
        super().__init__()
        self._root = (library_dir() if root is None else root).absolute()
        self._index = library_index(self._root)
        self._directory = signature_dir(self._root)
        self._people = defaults()
        self._items: list[LibraryItem] = []
        self._extra: dict[str, object] = {}
        self._readonly = False
        self.open_error: str | None = None
        self._load()

    def _png(self, item_id: str) -> Path:
        return self._directory / f"{item_id}.png"

    def _load(self) -> None:
        try:
            ensure_private_dir(self._root, create=False)
            try:
                ensure_private_dir(self._directory, create=False)
            except FileNotFoundError:
                pass
            else:
                for path in self._directory.glob("*.png"):
                    validate_private_file(path)
            validate_private_file(self._index.with_suffix(".json.bad"))
            data = read_private_bytes(self._index, _INDEX_LIMIT)
            if not data:
                return
            if len(data) > _INDEX_LIMIT:
                raise ValueError("Oversized library index")  # noqa: TRY301  # PY-ERR-8: Oversize and parse failures use the same existing recovery path.
            people, items, self._extra, dropped = parse_library(json.loads(data))
            self._people = people
            self._items = [item for item in items if self._png(item.id).exists()]
            if dropped or len(items) != len(self._items):
                log.warning(
                    "Skipped %d invalid library records and %d missing images",
                    dropped,
                    len(items) - len(self._items),
                )
        except FileNotFoundError:
            pass
        except ValueError, RecursionError:
            self._recover()
        except OSError as error:
            self._open_failed(error)

    def _open_failed(self, error: OSError) -> None:
        self._readonly = True
        self.open_error = (
            "library.open_permissions"
            if isinstance(error, PermissionError)
            else "library.open_io"
        )
        log.warning("Could not open library (%s)", type(error).__name__)

    def _recover(self) -> None:
        log.warning("Invalid signature library index")
        try:
            self._index.replace(self._index.with_suffix(".json.bad"))
        except OSError as error:
            self._open_failed(error)
            return
        items: list[LibraryItem] = []
        for path in sorted(islice(self._directory.glob("*.png"), 500)):
            if not valid_id(path.stem):
                continue
            try:
                w, h = _size(read_private_bytes(path, MAX_BYTES))
            except LibraryError, OSError:
                continue
            items.append(
                LibraryItem(
                    path.stem,
                    self._people[0].id,
                    SIGNATURE,
                    tr("library.recovered", n=len(items) + 1),
                    w,
                    h,
                    "scan",
                    None,
                    _created(),
                )
            )
        try:
            self._write(self._people, items)
        except LibraryError:
            self._readonly = True
        self._items = items

    def _prepare(self) -> None:
        if self._readonly:
            raise LibraryError("library.save_failed")
        try:
            ensure_private_dir(self._root)
            ensure_private_dir(self._directory)
            validate_private_file(self._index)
        except PermissionError:
            self._readonly = True
            raise

    def _write(self, people: list[Person], items: list[LibraryItem]) -> None:
        payload = dict(
            self._extra,
            version=1,
            people=[asdict(p) for p in people],
            items=[asdict(item) for item in items],
        )
        data = json.dumps(payload, ensure_ascii=True).encode()
        if len(data) > _INDEX_LIMIT:
            raise LibraryError("library.save_failed")
        try:
            self._prepare()
            atomic_write_bytes(self._index, data, mode=0o600)
        except OSError as error:
            log.warning("Could not save library (%s)", type(error).__name__)
            raise LibraryError("library.save_failed") from None
