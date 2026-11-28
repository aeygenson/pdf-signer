"""Manage signature library people, items, and shortcuts."""

from dataclasses import replace
from secrets import token_hex

from PySide6.QtCore import Signal

from pdf_signer.core.fsutil import (
    atomic_write_bytes,
    ensure_private_dir,
    read_private_bytes,
)
from pdf_signer.i18n import tr

from .model import (
    HOTKEYS,
    INITIALS,
    KINDS,
    MAX_BYTES,
    LibraryError,
    LibraryItem,
    Person,
    clean_name,
)
from .storage import LibraryStorage, _created, _size, log


class Library(LibraryStorage):
    """Load, recover, and update a signature library."""

    changed = Signal()

    def _commit(self, people: list[Person], items: list[LibraryItem]) -> None:
        if (people, items) != (self._people, self._items):
            self._write(people, items)
            self._people, self._items = people, items
            self.changed.emit()

    def _unlink(self, item_id: str) -> None:
        try:
            ensure_private_dir(self._directory, create=False)
            self._png(item_id).unlink(missing_ok=True)
        except OSError as error:
            log.warning("Could not remove library image (%s)", type(error).__name__)

    def people(self) -> list[Person]:
        """Return a copy of the people list."""
        return self._people.copy()

    def items(self, person_id: str | None = None) -> list[LibraryItem]:
        """Return all entries or those belonging to one person."""
        return [
            item
            for item in self._items
            if person_id is None or item.person == person_id
        ]

    def get(self, item_id: str) -> LibraryItem:
        """Look up a library entry by ID."""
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
        """Return the display name for a person or built-in group."""
        if person.name is not None:
            return person.name
        return tr("person.wife" if person.role == "wife" else "person.me")

    def add_person(self, name: str) -> Person:
        """Add a person to the library."""
        name = clean_name(name)
        if not name:
            raise LibraryError("library.empty_name")
        person = Person("p_" + token_hex(4), name, None)
        while person.id in {entry.id for entry in self._people}:
            person = replace(person, id="p_" + token_hex(4))
        self._commit([*self._people, person], self._items)
        return person

    def rename_person(self, person_id: str, name: str) -> None:
        """Update a person's display name."""
        person = self._person(person_id)
        name = clean_name(name)
        if not name:
            raise LibraryError("library.empty_name")
        people = [
            replace(entry, name=name) if entry == person else entry
            for entry in self._people
        ]
        self._commit(people, self._items)

    def delete_person(self, person_id: str) -> list[str]:
        """Remove a person and return the affected item IDs."""
        person = self._person(person_id)
        if len(self._people) == 1:
            raise LibraryError("library.last_person")
        removed = [item.id for item in self.items(person_id)]
        self._commit(
            [entry for entry in self._people if entry != person],
            [entry for entry in self._items if entry.person != person_id],
        )
        for item_id in removed:
            self._unlink(item_id)
        return removed

    def move_person(self, person_id: str, delta: int) -> None:
        """Move a person by the given offset."""
        people = self.people()
        old = people.index(self._person(person_id))
        people.insert(min(len(people) - 1, max(0, old + delta)), people.pop(old))
        self._commit(people, self._items)

    def add_item(
        self, person_id: str, kind: str, png: bytes, *, label: str, source: str
    ) -> LibraryItem:
        """Validate and store a new signature or initials entry."""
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
            while self._png(item_id).exists() or any(
                item.id == item_id for item in self._items
            ):
                item_id = "s_" + token_hex(8)
            item = LibraryItem(
                item_id,
                person_id,
                kind,
                self._label(label, kind, group_count + 1),
                width,
                height,
                source,
                key,
                _created(),
            )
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
        key = (
            "library.initials_number"
            if kind == INITIALS
            else "library.signature_number"
        )
        return clean_name(label) or tr(key, n=n)

    def rename_item(self, item_id: str, label: str) -> None:
        """Update the display label of an entry."""
        item = self.get(item_id)
        group = self._group(item)
        label = self._label(label, item.kind, group.index(item) + 1)
        self._commit(
            self._people,
            [
                replace(entry, label=label) if entry == item else entry
                for entry in self._items
            ],
        )

    def _group(self, item: LibraryItem) -> list[LibraryItem]:
        return [entry for entry in self.items(item.person) if entry.kind == item.kind]

    def move_item(self, item_id: str, delta: int) -> None:
        """Move an entry within its group by the given offset."""
        item = self.get(item_id)
        group = self._group(item)
        old = group.index(item)
        target = group[min(len(group) - 1, max(0, old + delta))]
        items = self.items()
        a, b = items.index(item), items.index(target)
        items[a], items[b] = items[b], items[a]
        self._commit(self._people, items)

    def assign_person(self, item_id: str, person_id: str) -> None:
        """Assign an entry to another person."""
        self._person(person_id)
        item = self.get(item_id)
        if item.person != person_id:
            self._commit(
                self._people,
                [entry for entry in self._items if entry != item]
                + [replace(item, person=person_id)],
            )

    def set_hotkey(self, item_id: str, key: str | None) -> None:
        """Assign or clear an entry's keyboard shortcut."""
        item = self.get(item_id)
        if key is not None and key not in HOTKEYS:
            raise LibraryError("library.bad_hotkey")
        self._commit(
            self._people,
            [
                replace(entry, hotkey=key)
                if entry == item
                else replace(entry, hotkey=None)
                if key is not None and entry.hotkey == key
                else entry
                for entry in self._items
            ],
        )

    def delete_item(self, item_id: str) -> bool:
        """Delete the entry and its stored image."""
        items = [item for item in self._items if item.id != item_id]
        if len(items) == len(self._items):
            return False
        self._commit(self._people, items)
        self._unlink(item_id)
        return True

    def by_hotkey(self, key: str) -> LibraryItem | None:
        """Find the entry assigned to a keyboard shortcut."""
        return (
            next((item for item in self._items if item.hotkey == key), None)
            if key in HOTKEYS
            else None
        )

    def png_bytes(self, item_id: str) -> bytes:
        """Read the stored PNG for an entry."""
        item = self.get(item_id)
        try:
            ensure_private_dir(self._root, create=False)
            ensure_private_dir(self._directory, create=False)
            png = read_private_bytes(self._png(item_id), MAX_BYTES)
            if _size(png) == (item.width, item.height):
                return png
        except OSError, LibraryError:
            pass
        raise LibraryError("library.missing_image")
