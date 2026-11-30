"""Define and validate signature library records."""

import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import TypeGuard
from unicodedata import category

SIGNATURE, INITIALS = "signature", "initials"
KINDS = (SIGNATURE, INITIALS)
HOTKEYS = tuple("1234567890")
MIN_WIDTH, MAX_SIDE, MAX_BYTES = 600, 4000, 8_000_000
MAX_ITEMS, MAX_PEOPLE, MAX_BUNDLE_BYTES = 2000, 200, 160_000_000
ID = re.compile(r"[a-z]_[0-9a-f_a-z]{1,40}")


@dataclass(frozen=True)
class Person:
    """Represent a person or library group."""

    id: str
    name: str | None
    role: str | None


@dataclass(frozen=True)
class LibraryItem:
    """Represent a signature or initials entry."""

    id: str
    person: str
    kind: str
    label: str
    width: int
    height: int
    source: str
    hotkey: str | None
    created: str


class LibraryError(Exception):
    """Report a signature library operation failure."""

    def __init__(self, key: str) -> None:
        """Record the translated error key."""
        self.key = key
        super().__init__(key)


@dataclass(frozen=True, slots=True)
class ImportResult:
    """Summarize additions and duplicates from a library import."""

    added: int
    skipped: int
    people: int


def defaults() -> list[Person]:
    """Return the built-in people for a new library."""
    return [Person("p_me", None, "me"), Person("p_wife", None, "wife")]


def clean_name(name: str) -> str:
    """Normalize a name for storage and display."""
    return (
        "".join(char for char in name if not category(char).startswith("C"))
        .strip()[:60]
        .rstrip()
    )


def valid_id(value: object) -> TypeGuard[str]:
    """Check whether a value is a valid library record ID."""
    return isinstance(value, str) and ID.fullmatch(value) is not None


def parse_person(raw: object) -> Person | None:
    """Validate a stored person record."""
    if not isinstance(raw, dict) or not valid_id(raw.get("id")):
        return None
    role, name = raw.get("role"), raw.get("name")
    if role not in (None, "me", "wife"):
        return None
    if isinstance(name, str) and clean_name(name):
        return Person(raw["id"], clean_name(name), role)
    if name is None and role is not None:
        return Person(raw["id"], None, role)
    return None


def parse_item(raw: object) -> LibraryItem | None:
    """Validate a stored item record."""
    if not isinstance(raw, dict) or not valid_id(raw.get("id")):
        return None
    width, height = raw.get("width"), raw.get("height")
    if (
        type(width) is not int
        or not MIN_WIDTH <= width <= MAX_SIDE
        or type(height) is not int
        or not 1 <= height <= MAX_SIDE
    ):
        return None
    person, kind, label = raw.get("person"), raw.get("kind"), raw.get("label")
    source, key, created = raw.get("source"), raw.get("hotkey"), raw.get("created")
    if (
        not valid_id(person)
        or kind not in KINDS
        or source not in ("typed", "scan")
        or not isinstance(label, str)
        or not clean_name(label)
        or not isinstance(created, str)
        or any(0xD800 <= ord(character) <= 0xDFFF for character in created)
    ):
        return None
    return LibraryItem(
        raw["id"],
        person,
        kind,
        clean_name(label),
        width,
        height,
        source,
        key if key in HOTKEYS else None,
        created,
    )


def _parse_entries[Entry: (Person, LibraryItem)](
    rows: object, parse: Callable[[object], Entry | None]
) -> tuple[dict[str, Entry], int]:
    entries: dict[str, Entry] = {}
    if not isinstance(rows, list):
        return entries, 1
    dropped = 0
    for row in rows:
        entry = parse(row)
        if entry is None or entry.id in entries:
            dropped += 1
        else:
            entries[entry.id] = entry
    return entries, dropped


def parse_library(
    raw: object,
) -> tuple[list[Person], list[LibraryItem], dict[str, object], int]:
    """Load valid library records and preserve unknown index fields."""
    if (
        not isinstance(raw, dict)
        or type(raw.get("version")) is not int
        or raw["version"] != 1
    ):
        raise ValueError("Invalid library version")
    people, dropped_people = _parse_entries(raw.get("people", []), parse_person)
    items, dropped_items = _parse_entries(raw.get("items", []), parse_item)
    if not people:
        people = {person.id: person for person in defaults()}
    keys = set()
    normalized = []
    for item in items.values():
        person = item.person if item.person in people else next(iter(people))
        key = item.hotkey if item.hotkey not in keys else None
        keys.add(key)
        normalized.append(replace(item, person=person, hotkey=key))
    extra = {
        key: value
        for key, value in raw.items()
        if key not in ("version", "people", "items")
    }
    return list(people.values()), normalized, extra, dropped_people + dropped_items
