"""Read and validate the pre-SQLite signature library."""

import json
from datetime import UTC, datetime
from itertools import islice
from pathlib import Path

from pdf_signer.core.fsutil import (
    ensure_private_dir,
    read_private_bytes,
    validate_private_file,
)
from pdf_signer.i18n import tr
from pdf_signer.paths import (
    legacy_image,
    legacy_index_backup,
    library_index,
    signature_dir,
)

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

_INDEX_LIMIT = 2_000_000


def image_size(png: bytes) -> tuple[int, int]:
    """Validate a complete signature PNG and return dimensions in pixels."""
    if (
        len(png) <= MAX_BYTES
        and png.startswith(b"\x89PNG\r\n\x1a\n")
        and len(png) >= 24
    ):
        width = int.from_bytes(png[16:20], "big")
        height = int.from_bytes(png[20:24], "big")
        if (
            MIN_WIDTH <= width <= MAX_SIDE
            and 1 <= height <= MAX_SIDE
            and png_info(png) == (width, height, True, True)
        ):
            return width, height
    raise LibraryError("library.bad_image")


def created() -> str:
    """Return the current UTC time at second precision."""
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def legacy_paths(root: Path) -> tuple[Path, Path, Path]:
    """Return legacy entries in backup order."""
    return library_index(root), legacy_index_backup(root), signature_dir(root)


def legacy_png(root: Path, item_id: str) -> bytes:
    """Read a private legacy image."""
    if not valid_id(item_id):
        raise LibraryError("library.bad_image")
    ensure_private_dir(root, create=False)
    ensure_private_dir(signature_dir(root), create=False)
    return read_private_bytes(legacy_image(root, item_id), MAX_BYTES)


def _recover(root: Path) -> tuple[list[Person], list[LibraryItem], int]:
    people = defaults()
    items: list[LibraryItem] = []
    skipped = 0
    for path in sorted(islice(signature_dir(root).glob("*.png"), 500)):
        if not valid_id(path.stem):
            skipped += 1
            continue
        try:
            width, height = image_size(legacy_png(root, path.stem))
        except LibraryError, FileNotFoundError:
            skipped += 1
        else:
            items.append(
                LibraryItem(
                    path.stem,
                    people[0].id,
                    SIGNATURE,
                    tr("library.recovered", n=len(items) + 1),
                    width,
                    height,
                    "scan",
                    None,
                    created(),
                )
            )
    return people, items, skipped


def read_legacy(root: Path) -> tuple[list[Person], list[LibraryItem], int]:
    """Load legacy metadata or adopt usable PNGs when the index is unreadable."""
    directory = signature_dir(root)
    if directory.exists() or directory.is_symlink():
        ensure_private_dir(directory, create=False)
        for path in directory.glob("*.png"):
            validate_private_file(path)
    validate_private_file(legacy_index_backup(root))
    try:
        data = read_private_bytes(library_index(root), _INDEX_LIMIT)
    except FileNotFoundError:
        return _recover(root)
    if not data or len(data) > _INDEX_LIMIT:
        return _recover(root)
    try:
        people, items, _, dropped = parse_library(json.loads(data))
    except ValueError, RecursionError:
        return _recover(root)
    return people, items, dropped
