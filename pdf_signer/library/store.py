import json
import logging
from dataclasses import asdict, replace
from datetime import UTC, datetime
from itertools import islice
from pathlib import Path
from secrets import token_hex

from PySide6.QtCore import QObject, Signal

from ..core.fsutil import (
    atomic_write_bytes, ensure_private_dir, ensure_safe_parent, read_private_bytes,
    validate_private_file,
)
from ..i18n import tr
from ..paths import library_dir, library_index, signature_dir
from .imaging import png_info
from .model import (
    HOTKEYS, INITIALS, KINDS, MAX_BYTES, MAX_SIDE, MIN_WIDTH, SIGNATURE,
    LibraryError, LibraryItem, Person, clean_name, defaults, parse_library, valid_id,
)

log = logging.getLogger(__name__)
_INDEX_LIMIT = 2_000_000


def _size(png: bytes) -> tuple[int, int]:
    if len(png) <= MAX_BYTES and png.startswith(b"\x89PNG\r\n\x1a\n") and len(png) >= 24:
        w = int.from_bytes(png[16:20], "big")
        h = int.from_bytes(png[20:24], "big")
        if MIN_WIDTH <= w <= MAX_SIDE and 1 <= h <= MAX_SIDE and png_info(png) == (w, h, True, True):
            return w, h
    raise LibraryError("library.bad_image")


def _created() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


class Library(QObject):
    changed = Signal()

    def __init__(self, root: Path | None = None) -> None:
        super().__init__()
        self._root = library_dir() if root is None else root
        self._people = defaults()
        self._items: list[LibraryItem] = []
        self._extra: dict = {}
        self._readonly = False
        self._load()

    def _png(self, item_id: str) -> Path:
        return self._directory / f"{item_id}.png"

    def _load(self) -> None:
        try:
            root = self._root.absolute()
            self._root = root.parent.resolve() / root.name
            self._index = library_index(self._root)
            self._directory = signature_dir(self._root)
            ensure_safe_parent(self._root, create=False)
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
                raise ValueError("Oversized library index")
            people, items, self._extra, dropped = parse_library(json.loads(data))
            self._people = people
            self._items = [item for item in items if self._png(item.id).exists()]
            if dropped or len(items) != len(self._items):
                log.warning("Skipped %d invalid library records and %d missing images",
                            dropped, len(items) - len(self._items))
        except FileNotFoundError:
            pass
        except (ValueError, RecursionError):
            self._recover()
        except OSError as error:
            self._readonly = True
            log.warning("Could not read library (%s)", type(error).__name__)

    def _recover(self) -> None:
        log.warning("Invalid signature library index")
        try:
            self._index.replace(self._index.with_suffix(".json.bad"))
        except OSError as error:
            self._readonly = True
            log.warning("Could not preserve broken library index (%s)", type(error).__name__)
            return
        items = []
        for path in sorted(islice(self._directory.glob("*.png"), 500)):
            if not valid_id(path.stem):
                continue
            try:
                w, h = _size(read_private_bytes(path, MAX_BYTES))
            except (LibraryError, OSError):
                continue
            items.append(LibraryItem(path.stem, self._people[0].id, SIGNATURE,
                                     tr("library.recovered", n=len(items) + 1),
                                     w, h, "scan", None, _created()))
        try:
            self._write(self._people, items)
        except LibraryError:
            self._readonly = True
        self._items = items

    def _prepare(self) -> None:
        if self._readonly:
            raise LibraryError("library.save_failed")
        ensure_safe_parent(self._root, create=True)
        ensure_private_dir(self._root)
        ensure_private_dir(self._directory)
        validate_private_file(self._index)

    def _write(self, people: list[Person], items: list[LibraryItem]) -> None:
        payload = dict(self._extra, version=1, people=[asdict(p) for p in people],
                       items=[asdict(item) for item in items])
        data = json.dumps(payload, ensure_ascii=True).encode()
        if len(data) > _INDEX_LIMIT:
            raise LibraryError("library.save_failed")
        try:
            self._prepare()
            atomic_write_bytes(self._index, data, mode=0o600)
        except OSError as error:
            log.warning("Could not save library (%s)", type(error).__name__)
            raise LibraryError("library.save_failed") from None

    def _commit(self, people: list[Person], items: list[LibraryItem]) -> None:
        if (people, items) != (self._people, self._items):
            self._write(people, items)
            self._people, self._items = people, items
            self.changed.emit()

    def _unlink(self, item_id: str) -> None:
        try:
            self._png(item_id).unlink(missing_ok=True)
        except OSError as error:
            log.warning("Could not remove library image (%s)", type(error).__name__)

    def people(self) -> list[Person]:
        return self._people.copy()

    def items(self, person_id: str | None = None) -> list[LibraryItem]:
        return [item for item in self._items if person_id is None or item.person == person_id]

    def get(self, item_id: str) -> LibraryItem:
        for item in self._items:
            if item.id == item_id:
                return item
        raise LibraryError("library.not_found")

    def _person(self, person_id: str) -> Person:
        for person in self._people:
            if person.id == person_id:
                return person
        raise LibraryError("library.not_found")

    def person_name(self, person: Person) -> str:
        if person.name is not None:
            return person.name
        return tr("person.wife" if person.role == "wife" else "person.me")

    def add_person(self, name: str) -> Person:
        name = clean_name(name)
        if not name:
            raise LibraryError("library.empty_name")
        person = Person("p_" + token_hex(4), name, None)
        while person.id in {entry.id for entry in self._people}:
            person = replace(person, id="p_" + token_hex(4))
        self._commit([*self._people, person], self._items)
        return person

    def rename_person(self, person_id: str, name: str) -> None:
        person = self._person(person_id)
        name = clean_name(name)
        if not name:
            raise LibraryError("library.empty_name")
        people = [replace(entry, name=name) if entry == person else entry for entry in self._people]
        self._commit(people, self._items)

    def delete_person(self, person_id: str) -> list[str]:
        person = self._person(person_id)
        if len(self._people) == 1:
            raise LibraryError("library.last_person")
        removed = [item.id for item in self.items(person_id)]
        self._commit([entry for entry in self._people if entry != person],
                     [entry for entry in self._items if entry.person != person_id])
        for item_id in removed:
            self._unlink(item_id)
        return removed

    def move_person(self, person_id: str, delta: int) -> None:
        people = self.people()
        old = people.index(self._person(person_id))
        people.insert(min(len(people) - 1, max(0, old + delta)), people.pop(old))
        self._commit(people, self._items)

    def add_item(self, person_id: str, kind: str, png: bytes, *, label: str, source: str) -> LibraryItem:
        person = self._person(person_id)
        if kind not in KINDS or source not in ("typed", "scan"):
            raise LibraryError("library.bad_item")
        width, height = _size(png)
        group_count = sum(item.kind == kind for item in self.items(person_id))
        key = None
        if not group_count and person.role in ("me", "wife"):
            key = str(1 + (2 if person.role == "wife" else 0) + (kind == INITIALS))
            if self.by_hotkey(key) is not None:
                key = None
        item_id = "s_" + token_hex(8)
        try:
            self._prepare()
            while self._png(item_id).exists() or any(item.id == item_id for item in self._items):
                item_id = "s_" + token_hex(8)
            item = LibraryItem(item_id, person_id, kind, self._label(label, kind, group_count + 1),
                               width, height, source, key, _created())
            atomic_write_bytes(self._png(item_id), png, mode=0o600)
        except OSError as error:
            log.warning("Could not write signature PNG (%s)", type(error).__name__)
            raise LibraryError("library.save_failed") from None
        try:
            self._commit(self._people, [*self._items, item])
        except LibraryError:
            self._unlink(item.id)
            raise
        return item

    def _label(self, label: str, kind: str, n: int) -> str:
        key = "library.initials_number" if kind == INITIALS else "library.signature_number"
        return clean_name(label) or tr(key, n=n)

    def rename_item(self, item_id: str, label: str) -> None:
        item = self.get(item_id)
        group = self._group(item)
        label = self._label(label, item.kind, group.index(item) + 1)
        self._commit(self._people, [replace(entry, label=label) if entry == item else entry
                                    for entry in self._items])

    def _group(self, item: LibraryItem) -> list[LibraryItem]:
        return [entry for entry in self.items(item.person) if entry.kind == item.kind]

    def move_item(self, item_id: str, delta: int) -> None:
        item = self.get(item_id)
        group = self._group(item)
        old = group.index(item)
        target = group[min(len(group) - 1, max(0, old + delta))]
        items = self.items()
        a, b = items.index(item), items.index(target)
        items[a], items[b] = items[b], items[a]
        self._commit(self._people, items)

    def assign_person(self, item_id: str, person_id: str) -> None:
        self._person(person_id)
        item = self.get(item_id)
        if item.person != person_id:
            self._commit(self._people, [entry for entry in self._items if entry != item]
                         + [replace(item, person=person_id)])

    def set_hotkey(self, item_id: str, key: str | None) -> None:
        item = self.get(item_id)
        if key is not None and key not in HOTKEYS:
            raise LibraryError("library.bad_hotkey")
        self._commit(self._people, [
            replace(entry, hotkey=key) if entry == item else
            replace(entry, hotkey=None) if key is not None and entry.hotkey == key else entry
            for entry in self._items
        ])

    def delete_item(self, item_id: str) -> bool:
        items = [item for item in self._items if item.id != item_id]
        if len(items) == len(self._items):
            return False
        self._commit(self._people, items)
        self._unlink(item_id)
        return True

    def by_hotkey(self, key: str) -> LibraryItem | None:
        if key in HOTKEYS:
            return next((item for item in self._items if item.hotkey == key), None)
        return None

    def png_bytes(self, item_id: str) -> bytes:
        item = self.get(item_id)
        try:
            ensure_safe_parent(self._root, create=False)
            ensure_private_dir(self._root, create=False)
            ensure_private_dir(self._directory, create=False)
            png = read_private_bytes(self._png(item_id), MAX_BYTES)
            if _size(png) == (item.width, item.height):
                return png
        except (OSError, LibraryError):
            pass
        raise LibraryError("library.missing_image")
