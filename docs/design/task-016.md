# task-016 (plan item 11): the library in one SQLite file, automatic migration, export and import

Source: `docs/design.md` section 5 ("Позже ... SQLite"), section 3 (library UI), `docs/architecture.md`
(data paths), `docs/python-guidelines.md`. Orchestrator defaults accepted, refinements marked **(refined)**.

## Goal

The signature library lives in one file `library.sqlite3` in the data folder instead of `library.json` plus
`signatures/*.png`. On the first start the old library moves over by itself, each image checked; old files are
kept in a backup folder. «Управление подписями» gets «Экспорт…» and «Импорт…» for the whole library as one file.
The `Library` interface used by the rest of the app does not change.

## Out of scope

- Passwords or encryption (decided: none). Cloud sync. Merging or editing entries on import (add only).
- Changing hotkeys, labels, people rules, image limits or any other behaviour.
- Automatic repair of a corrupt database (shown as an error, left untouched); deleting the backup folder.
- Typed-signature settings: the store keeps only the rendered PNG and `source="typed"`, so none are exported.
- WAL mode, network shares, any new dependency (`sqlite3`, `hashlib`, `base64`, `json` are stdlib).

## Changes

| File | Change |
|---|---|
| `pdf_signer/paths.py` | add `library_db(root)` -> `root/"library.sqlite3"`, `legacy_backup_dir(root)` -> `root/"legacy-library"`. `library_index`, `signature_dir` stay (legacy only). Still the only place that builds paths. |
| `pdf_signer/library/db.py` (new) | `LibraryDb`: schema, connection, pragmas, load, `commit`, `png`, snapshot for export. Only module that imports `sqlite3`. |
| `pdf_signer/library/legacy.py` (new) | read the old library: `read_legacy(root)` (JSON via existing `parse_library`, orphan adoption moved here from `storage._recover`), `legacy_png(root, id)`. |
| `pdf_signer/library/migrate.py` (new) | `migrate(root)`: build, compare, publish, move old files to backup. Idempotent. |
| `pdf_signer/library/transfer.py` (new) | pure functions: `build_bundle(people, items_with_png) -> bytes`, `parse_bundle(data) -> Bundle`. No I/O, no Qt. |
| `pdf_signer/library/storage.py` | rewritten: open modes (normal, degraded read-only legacy, error), `reload()`, `_commit` via `LibraryDb`. Drops JSON index code and `_extra`. |
| `pdf_signer/library/store.py` | same public methods. Changes: `_commit(people, items, new_png=None)`; `add_item` no longer writes a file; `delete_*` no `_unlink`; `png_bytes` reads the blob; new `reload()`, `export_to(path)`, `import_from(path) -> ImportResult`. |
| `pdf_signer/library/model.py` | add limits (below), `ImportResult`. `parse_library` stays (legacy). |
| `pdf_signer/ui/library_transfer.py` (new) | `LibraryTransfer(dialog, library)`: `export_()`, `import_()` with the dialogs and messages (same pattern as `LibraryPeople`). |
| `pdf_signer/ui/library_dialog.py` | bottom row: Export…, Import…, Close; both disabled when `open_error` or `read_only`; hint shows `notice`. Keep <= 300 lines. |
| `pdf_signer/ui/signature_menu.py` | `notice` (when no `open_error`) shown in the status label; menu stays usable. |
| `pdf_signer/strings/{ru,en}.py` | new keys (list below). Files stay <= 300 lines (split a `strings/*_library.py` only if needed, keeping the existing loader pattern). |
| `uninstall.sh` | the "Delete the signature library?" question must also cover `library.sqlite3` and `legacy-library/` (still default no). Otherwise the new library would never be offered for deletion. |
| `tests/ci_screenshots.py`, `tests/test_ci_screenshots.py` | add `library-light.png`, `library-dark.png` (grab of `LibraryDialog` with 2 sample signatures). CI uploads the whole `shots/` dir, so no workflow change. |
| `docs/design.md` (5, 3), `docs/architecture.md` (rows 3, section 5, uninstall paragraph) | describe the new files, backup folder, export/import. |

## Interfaces

### Limits (model.py)
`MAX_ITEMS = 2000`, `MAX_PEOPLE = 200`, `MAX_BUNDLE_BYTES = 160_000_000`. Existing `MAX_BYTES` (8 MB per PNG), `MIN_WIDTH`,
`MAX_SIDE` unchanged. `add_item` is not capped (no behaviour change); only import and export use the caps.

### Database `library.sqlite3`
`PRAGMA application_id = 0x50534C42`, `user_version = 1`. Per connection: `journal_mode=DELETE` (never WAL: no
`-wal`/`-shm` side files with other permissions), `synchronous=FULL`, `secure_delete=ON` (deleted signature images
are overwritten in the file), `foreign_keys=ON`, `busy_timeout=5000`. Isolation: `isolation_level=None`, explicit
`BEGIN IMMEDIATE`. One short connection per operation (`contextlib.closing`), no connection kept open (no lock held
while idle, nothing blocks deleting a temp dir on Windows).

```sql
CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);          -- 'revision' (int as text), 'migrated' ('1' if made by migration)
CREATE TABLE person(
  id TEXT PRIMARY KEY CHECK(length(id) BETWEEN 3 AND 42),
  name TEXT, role TEXT CHECK(role IS NULL OR role IN ('me','wife')),
  pos INTEGER NOT NULL);
CREATE TABLE item(
  id TEXT PRIMARY KEY CHECK(length(id) BETWEEN 3 AND 42),
  person TEXT NOT NULL REFERENCES person(id) ON DELETE CASCADE,
  kind TEXT NOT NULL CHECK(kind IN ('signature','initials')),
  label TEXT NOT NULL,
  width INTEGER NOT NULL CHECK(width BETWEEN 600 AND 4000),
  height INTEGER NOT NULL CHECK(height BETWEEN 1 AND 4000),
  source TEXT NOT NULL CHECK(source IN ('typed','scan')),
  hotkey TEXT, created TEXT NOT NULL,
  pos INTEGER NOT NULL,                                                  -- global order, as the old items array
  png BLOB NOT NULL CHECK(length(png) <= 8000000));
```
No UNIQUE index on `hotkey` (a swap inside one transaction would trip it); uniqueness is normalized on load as
`parse_library` does today and enforced by the existing `set_hotkey` logic. Person/item id validity beyond length
is checked by `valid_id` in Python on load.

### `LibraryDb(path: Path)`
- `create_new(path, people, items, png_by_id, *, migrated)` (classmethod, writes a *fresh file*, see Publish).
- `check()` -> `None` or raises `DbProblem(kind)`; kind in `"corrupt" | "locked" | "version" | "io"`. Runs
  `application_id`/`user_version` check and `PRAGMA quick_check`. `user_version > 1` -> `"version"`. Any
  `sqlite3.DatabaseError` that is not "locked/busy" -> `"corrupt"`; "locked/busy" after the 5 s timeout -> `"locked"`.
- `load() -> Snapshot(people, items, revision, dropped)`: reads metadata only (no blobs), rows by `pos`; each row goes
  through the existing `_person`/`_item` validation (extend `model.py` to expose them); invalid rows are counted in
  `dropped`, not loaded, and **not deleted**; hotkey duplicates normalized in memory.
- `commit(people, items, new_png, expected_revision)`: one `BEGIN IMMEDIATE`; read `revision`; if it differs from
  `expected_revision` -> `ROLLBACK`, raise `StaleError`; else apply the difference (delete missing items, delete missing
  people, upsert people, `UPDATE` changed items, `INSERT` new items with their blob), set revision+1, `COMMIT`.
  Any exception -> `ROLLBACK`. Rows not known to the caller (dropped ones) are never touched.
- `png(item_id) -> bytes | None`; `export_snapshot() -> (people, items, {id: png})` in one read transaction
  (`BEGIN` deferred then first `SELECT`; consistent snapshot).

### `Library` (public interface unchanged) plus
- `open_error: str | None` (key; whole library unusable, list hidden): `library.open_permissions`, `library.open_io`
  (existing), new `library.open_corrupt`, `library.open_locked`, `library.open_version`.
- `read_only: bool`; `notice: str | None` and `notice_args: dict[str, int]` (key shown once, in this session only).
- `reload()` : re-runs the open sequence (clears `open_error` so a "locked" state can recover) and emits `changed` if
  the revision or the error state changed. Called by the dialog on open and at the start of every mutation.
- `export_to(path: Path) -> None`, `import_from(path: Path) -> ImportResult(added: int, skipped: int, people: int)`.
- New `LibraryError` keys: `library.busy` (locked >5 s), `library.changed` ("changed in another window, try again";
  after raising, `reload()` has been done and `changed` emitted), `library.read_only`, `library.export_too_big`,
  `library.import_invalid`, `library.import_version`, `library.import_too_big`, `library.import_too_many`.

### Open sequence (`LibraryStorage._load`)
1. `ensure_private_dir(root, create=False)` etc. as today (same permission and folder checks; `PermissionError` ->
   `open_permissions`, other `OSError` -> `open_io`, both with `read_only=True`).
2. If `library.sqlite3` exists: `validate_private_file` (0600, owner, not a link: reused `fsutil`), `check()`:
   problem -> `open_error` (see above), **file untouched**, `read_only=True`. Fine -> `load()`. If `dropped` > 0 set
   `notice="library.rows_skipped"`, `{n}`. Then, if legacy files still exist (a crash after publish), call
   `finish_backup(root)` (idempotent, below).
3. Else if any of `library.json`, `library.json.bad`, `signatures/` exists: `migrate(root)`. Success -> open the new
   file, `notice="library.migrated"` (or `library.migrated_partial` with `{n}` skipped images). Failure
   (`MigrationError` or any `OSError`/`sqlite3.Error`) -> **degraded mode** (below).
4. Else create the empty library (`create_new` with `defaults()`), same publish step.

**Degraded mode (migration failed)**: the old files are untouched; people and items come from `read_legacy`,
images are read lazily from `signatures/` by `legacy_png` (same checks as today's `png_bytes`). `read_only=True`,
`notice="library.migration_failed"`. Every mutation raises `LibraryError("library.read_only")`. The next start tries again.
**(refined)** Read-only, not editable, because editing would need the old JSON writer kept alive; the user can still
sign with all old signatures. Flag if the user wants editing.
If the legacy read itself fails with `PermissionError`/`OSError` -> `open_error` as in step 1.

### Concurrency
Each mutation does `reload()` first (fresh state, cheap: no blobs), computes the new lists with the existing code,
then `commit(..., expected_revision)`. Inside the transaction the revision is compared again, so a lost update is
impossible; the rare split-second race gives `library.changed` and nothing is written (**documented residual risk**:
the user's own action in two windows within milliseconds shows "try again"). Writers wait up to 5 s (`busy_timeout`),
then `library.busy`. Readers use no lock while idle. Open takes no write lock.

## Migration (`migrate.py`)

`migrate(root) -> MigrationReport(items, skipped, backup: str)`; raises `MigrationError`.

1. Remove stale `library.sqlite3.migrating-*` files (ours, older than this run).
2. `read_legacy(root)`: `library.json` valid and version 1 -> `parse_library` (people, items; dropped records counted);
   missing file, empty file, invalid JSON, wrong version, > 2 MB -> same as the old recovery: adopt orphan
   `signatures/*.png` (valid id, passes `_size`, <= 500 files) as items of the first person, kind `signature`, label
   `library.recovered`. (The old app did this on a corrupt index; a missing index now does it too because the images
   are user data.) An empty or missing index with no PNGs gives an empty library.
3. For each item: `read_private_bytes(signatures/<id>.png, MAX_BYTES)`; `_size(png)` must equal recorded
   `(width, height)`; missing or bad image -> item skipped (counted), file stays in the backup.
4. `LibraryDb.create_new` writes everything into a temp file `library.sqlite3.migrating-<token>` created with
   `os.open(O_CREAT|O_EXCL, 0o600)` in the root (private dir), one transaction, `meta.migrated=1`, `revision=1`; fsync.
5. **Compare**: open the temp file read-only, `quick_check`, then re-read **each source PNG from disk again** and
   compare bytes with the blob, and all metadata fields with the parsed items; item and person counts equal. Any
   difference -> `MigrationError`, temp deleted, old files untouched.
6. **Publish** (the commit point): `os.link(temp, library.sqlite3)` then unlink temp. `FileExistsError` -> another
   process already published: delete ours, open theirs. If `os.link` is unsupported (`OSError` other than exists),
   **no check-then-replace** (round 2, security): take `library.sqlite3.publish.lock` by `O_CREAT|O_EXCL` (holder pid
   inside; stale if the pid is dead, same rule as staging), re-check under it that the target is absent, `os.replace`,
   release. Lock busy -> wait up to the busy timeout, then fail safely (`MigrationError`: keep the old files, message;
   empty creation: `library.unavailable`). A paused holder keeps the lock, so nobody else publishes or writes first.
   Also fsync the directory (POSIX). A database is never visible half-written.
7. **Backup** `finish_backup(root)`: `ensure_private_dir(legacy-library)`, then for each of `library.json`,
   `library.json.bad`, `signatures` (in that order): if the source exists, `os.replace` it into the backup dir; a
   destination name that already exists gets `.1`, `.2` ... Missing source = skip. Nothing is copied, deleted or
   rewritten, so file contents and modes are unchanged. Failure of a move (`OSError`) is logged and the notice
   `library.backup_failed` is set; the database is already good, and the next start retries the moves. A
   `.<name>.pending` reservation whose owner is gone (pid stored inside it, dead; or older than 1 h) is deleted and its
   slot reused, so a stop between reservation and rename leaves no marker and no extra suffix.

Crash at any point: before 6 -> only a temp file exists, next start deletes it and migrates again, old files complete.
After 6, before or during 7 -> database complete, step 2 of the open sequence finishes the moves. Running again after
success changes nothing (no legacy files, database present). Two processes at once: both may build a temp file; one
wins the link; the moves are idempotent. The old library is never deleted by any outcome.

## Export / import file

One UTF-8 JSON file, suggested name `pdf-signer-library.json`. Written by `atomic_write_bytes(path, data, mode=0o600)`
(atomic, owner-only on POSIX). Windows (round 2, security): the destination may be outside the profile, so before any
byte is written the temp file is created with a protected owner-only DACL passed to the initial `CreateFileW` call
(`core/windows_export.py`, ctypes, no `icacls`, no dependency); `os.replace` keeps it. If that fails and the volume supports ACLs
(`GetVolumeInformationW` flag `FILE_PERSISTENT_ACLS`, ctypes) the export is aborted with an error; on FAT/exFAT it
proceeds (the UI warning covers it). The path comes only from the save dialog. Content:

```json
{"format": "pdf-signer-library", "version": 1, "exported": "2026-11-30T12:00:00Z",
 "people": [{"ref": "1", "name": null, "role": "me"}, {"ref": "2", "name": "Anna", "role": null}],
 "items": [{"person": "1", "kind": "signature", "label": "...", "source": "scan", "hotkey": "1",
            "created": "...", "png": "<base64>"}]}
```
Item/person database ids and file names are **not** exported and never read from the file. `ref` is a local string
only to link items to people. `width`/`height` are not exported (derived from the PNG on import).

### Import rules (`parse_bundle` then one transaction)
Validation first, nothing is written until all passes. Limits: file size <= `MAX_BUNDLE_BYTES` (read with
`limit+1`, regular file only, else `import_too_big`/`import_invalid`); `format` and `version == 1` (type `int`) else
`library.import_version` when `version` is a newer int, `import_invalid` otherwise; <= `MAX_PEOPLE` people,
<= `MAX_ITEMS` items; each `ref` a str of 1-20 chars and unique (duplicates -> `import_invalid`); item `person` must
reference a known `ref`; `kind` in `KINDS`, `source` in (`typed`,`scan`), `role` in (`None`,`me`,`wife`); names and
labels str, `clean_name`; a person needs a name or a role; `png` str, `len <= 4/3*MAX_BYTES + 4`, decoded with
`base64.b64decode(validate=True)`, then the existing `_size()` (signature, size, `png_info` full check). Parse errors
incl. `RecursionError`, `UnicodeDecodeError`, `MemoryError` -> `import_invalid`. Unknown extra keys are ignored.
Any failure rejects the **whole** file.

Merge (inside `BEGIN IMMEDIATE`, with the stale-revision check; all or nothing):
- People: role `me`/`wife` map to the existing built-in person with that role; a named person maps to an existing person
  with the same `casefold()` name, else a new person (fresh `p_`+token id, appended). **(refined)** same name = same
  person (a second "Anna" would only confuse), while same label inside a person stays a separate entry.
- Items: duplicate = same target person, same kind and same SHA-256 of the PNG bytes (also against earlier items of the
  same file) -> skipped. Otherwise added with a fresh id (`s_`+token_hex(8), re-rolled on clash), appended at the end,
  label kept (empty -> default numbered label), `created` kept if it is a string <= 40 chars else now.
- Hotkey: kept only if that digit is free in the library and in earlier imported items; otherwise `None`. Existing
  entries are never changed. If the result would exceed `MAX_ITEMS` -> `import_too_many`, nothing written.
- Result `ImportResult(added, skipped, people)` and `changed` emitted once.

Export refuses (`library.export_too_big`) when the bundle would exceed `MAX_BUNDLE_BYTES` or the library has > `MAX_ITEMS`.

### UI (`ui/library_transfer.py`)
Export…: confirm box with the warning (the file holds your signature images; keep it like scanned documents), then
`QFileDialog.getSaveFileName` (filter JSON), then `library.export_to`, then a "saved" message without the path leaking
anywhere but the UI. Import…: `QFileDialog.getOpenFileName`, `library.import_from`, message `library.imported`
("Added {n} signatures, skipped {m} duplicates."; adds " and {p} people" only when p > 0). Errors are shown with
`QMessageBox.warning(tr(error.key))` via the dialog's `_run`. Cancel does nothing.

New strings (ru and en, same keys): `library.export`, `library.import`, `library.export_warning`, `library.exported`,
`library.imported`, `library.open_corrupt`, `library.open_locked`, `library.open_version`, `library.migrated`,
`library.migrated_partial`, `library.migration_failed`, `library.backup_failed`, `library.rows_skipped`,
`library.read_only`, `library.busy`, `library.changed`, `library.export_too_big`, `library.import_invalid`,
`library.import_version`, `library.import_too_big`, `library.import_too_many`. Texts never contain paths from the file.

## Behaviour on failure (summary)

| Case | Result |
|---|---|
| Database corrupt / not a database / newer version | `open_error`, list hidden, message in status, menu and dialog; file not modified or renamed; app runs; never an empty list shown as fine |
| Database locked > 5 s | on open: `open_locked`, `reload()` can recover; on write: `library.busy`, nothing changed |
| Unsafe permissions or links on file/dir | as today: `open_permissions`; file mode fixed to 0600 when we own it |
| Disk full or I/O error during a change | transaction rolled back, `library.save_failed`, in-memory state unchanged |
| Migration fails | old files untouched, degraded read-only mode with message, retried next start |
| Crash during migration or backup | see Migration; rerun ends in the same final state |
| Import invalid, too big, wrong version | nothing written, message; the existing library is unchanged |
| Export target not writable | `library.save_failed`; atomic write leaves the old target intact; temp file removed |
| Another window changed the library | `library.changed`, state reloaded, user retries |

## Tests (tester)

New files; each <= 300 lines; fixtures write legacy libraries by hand (not through old code).
- `test_library_db.py`: schema and CHECKs; revision; commit diff; stale commit raises and writes nothing; rollback on
  injected failure at each statement (monkeypatch) leaves the old content; `secure_delete`, `journal_mode`; no `-wal`,
  `-shm`, `-journal` left; modes 0600/0700 (skip modes on Windows); `png` mismatch with width/height -> `missing_image`;
  the whole existing `test_library_store.py` behaviour ported (mutations, restart, hotkeys, moves, delete cascade).
- `test_library_corrupt_db.py`: garbage file, truncated file, wrong `application_id`, `user_version=2`, row with bad
  data (skipped + notice, row kept in file), locked DB (a second connection holds `BEGIN IMMEDIATE`; open and write
  paths; recovery by `reload()` after release), symlink/foreign mode/unsafe parent via the existing security tests
  adapted. In all: no crash, `open_error` set, file bytes unchanged, UI shows the message.
- `test_library_migrate.py`: normal (people, order, hotkeys, labels, images byte-equal, backup folder content,
  old paths gone, `notice`); empty library; corrupt JSON (orphans adopted); wrong version; missing index; missing PNG;
  bad PNG; size mismatch; oversize index; already migrated (rerun no-op, no backup churn); crash simulation by
  raising at each step (after temp, after compare, after publish, after each of the 3 moves) then rerun -> final state
  equal to an uninterrupted run, old data present in either old place or backup; stale temp removed; compare failure
  (patch a blob after build) aborts and old files untouched; failure -> degraded mode (read-only, images readable,
  mutations raise `read_only`, rerun later migrates); backup name collision (`.1`); two processes migrating at once
  (subprocess pair, one DB, one backup, no loss).
- `test_library_concurrency.py`: two subprocesses each adding N items in parallel (no corruption, `quick_check` ok,
  all items present, none lost; `busy`/`changed` handled by retry in the script); one process stale writes ->
  `library.changed`.
- `test_library_transfer.py`: round trip (export, import into empty second library: equal people, items, order, labels,
  hotkeys, images byte-equal); import into non-empty (existing untouched, exact duplicates skipped, same-name person
  merged, hotkey clash dropped, re-import adds 0); atomicity (failure injected on the 3rd item -> nothing added);
  hostile files: wrong format, version 2, version `"1"` and `true`, not JSON, deeply nested JSON, > limit size, too
  many items/people, duplicate `ref`, unknown `ref`, `ref` like `../x`, bad base64, non-PNG, PNG too small/large,
  decompression-bomb PNG, giant base64 string, wrong types, a path in `png` or `file` (never opened: patch `open`
  to prove only the chosen path is read), duplicate item content inside the file; export file mode 0600 and no
  `.tmp` left; export failure keeps the old file.
- Round 2: `os.link` forced to `OSError`, one publisher paused until the other committed a change: the change
  survives (creation and migration); lock busy -> safe failure; stale lock reclaimed. Stop between reservation and
  rename: rerun leaves no `.pending`/`.1`. Windows: exported file's ACL has no inherited entries; `icacls` failure aborts.
- `test_library_transfer_ui.py`: buttons exist, disabled with `open_error`/read-only; export flow (warning, dialog
  patched, file written); cancel at each dialog; import summary ru and en; invalid file: error, list unchanged.
- Existing tests that mention `library.json`/`signatures` are rewritten for the new storage, none deleted without a
  replacement. `tests/test_ci_screenshots.py` expects the two new PNGs.
- **Only the user can check**: the installed app on Windows and macOS: copy an old `library.json` library into the
  data folder, start, see the migration message and signatures; export/import between two machines; CI screenshots
  `library-light.png` and `library-dark.png`.

## Risks

- PyInstaller must bundle `_sqlite3` (the library is opened at every start, so the built-app smoke test proves it;
  if missing, add the module to the bundle build, not a new dependency).
- `os.link` is not supported on some file systems: lock-file fallback in step 6 (no check-then-replace).
- Whole-file `quick_check` at every start: milliseconds for realistic libraries.
- Export file holds signature images in clear text; owner-only mode / private ACL, atomic write and the warning.
- Memory: import and export hold the file in memory (<= 160 MB cap). Free pages: `secure_delete`, copies may remain.
- Residual (user's own split-second action): two windows changing the library in the same millisecond give
  `library.changed`; a downgraded app's `library.json` is moved to the backup, not imported.
- Residual (round 3, security, user's own deliberate action): on case-insensitive APFS, choosing an upper-case spelling
  of the absent `library.sqlite3-wal` as the export destination inside the library folder creates a file that the next
  start reads as `library.open_corrupt`. Recoverable: remove the exported file; database bytes are untouched.

## Ask first (developer stops with `needs_human`)

- A new dependency; WAL mode; encryption or a password; changing the schema or the export format; deleting old
  library files (they only move to `legacy-library/`); CI or packaging changes (except a stdlib module PyInstaller
  misses); changing the public `Library` methods.

## Steps (one developer round)

1. `paths.py`, `model.py` (limits, exposed validators), `db.py` with `tests/test_library_db.py`; schema, commit, stale check.
2. `legacy.py`, `migrate.py`, new `storage.py` open sequence (all modes), `store.py` port, `reload()`; port the existing
   library tests and add migrate/corrupt/concurrency tests. Gate and suite green.
3. `transfer.py`, `Library.export_to/import_from`, `test_library_transfer.py` (including hostile files).
4. UI: `library_transfer.py`, dialog row, status/notice in menu, strings ru/en, `test_library_transfer_ui.py`.
5. `uninstall.sh`, `ci_screenshots.py` (+ test), docs; whole suite, `ruff`, `mypy` locally; files <= 300 lines.
6. Round 2: fixes for the three security issues (step 6 fallback, step 7 stale reservation, Windows export ACL).
