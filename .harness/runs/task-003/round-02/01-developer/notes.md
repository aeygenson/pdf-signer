# Round 2 developer

## Read

Reviewed the task design, the signature and storage sections of the main design and architecture, the round 1 handoffs and human decisions, and the library, filesystem helpers and tests.

## Changed

- `pdf_signer/core/fsutil.py` validates private storage types and POSIX ownership, rejects symlinks and hard-linked files, and verifies file and directory modes after repairing them. The POSIX reader opens with no-follow and nonblocking flags and checks the opened object with `fstat` before reading.
- `pdf_signer/library/store.py` validates storage before loading records or attempting recovery. A validation failure at startup makes the library read-only for the session. First launch remains lazy, and the existing atomic writes and broken-JSON recovery remain in use.
- `tests/test_library_storage_security.py` adds 13 regressions for links, ownership, failed permission repair, a replaceable parent directory, and FIFOs. The FIFO tests cover index loading, orphan recovery and a FIFO swapped in between the metadata check and open.
- `tests/test_library_store.py` keeps the simulated unreadable-index test on the file-open path used by each platform. The existing POSIX-mode test is conditional because Windows does not implement those mode bits. The new security tests ran on POSIX.

## Design conflicts settled

- The task design's `core/fsutil.py` description says to swallow permission-repair errors. Design section 5 and the task's storage contract require private permissions. Chose to reject unsafe storage and retain existing data when repair fails, using the library's existing save error.
- Linked or special storage entries are outside the load-tolerance table. Chose the existing unreadable-storage behavior so startup stays responsive and leaves those entries and their targets in place.

## Verification

- `QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_library_storage_security.py` reproduced eight failures on the original implementation, including both FIFO timeouts. The additional ownership, writable-parent, hard-link and FIFO-swap cases also failed against an archive of the original tree.
- `QT_QPA_PLATFORM=offscreen python -m pytest -q` passed all 194 tests with the project virtual environment.
- `PIP_NO_INDEX=1 python -m pip wheel . --no-deps --no-build-isolation` built the wheel. The installed package passed all seven font and scan-source tests with `pytest -q --import-mode=importlib` from a temporary directory.
- `git diff --check` and `python -m compileall -q pdf_signer tests` passed. The project specifies no formatter or linter command.

## Open checks

The user's final live check with a real scan, CV and form in Okular or Firefox remains pending. Windows and macOS were not exercised in this environment.

For the next review, focus on storage rejection before any index recovery, preserving PNGs during rejection, and normal recovery after the user restores private storage.
