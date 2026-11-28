# Developer, task-003 round 2

Verdict **approved**, next role **architect**.

## Read

- The task design, the relevant product design and architecture sections, the round 1 and round 2 handoffs, and the user's decision in round 2 step 09.
- The actual storage, settings, scan decoder and UI error paths, the installed HEIF plugin's lazy-read condition, and the existing regression tests.

## Changed

- `pdf_signer/core/fsutil.py`, `pdf_signer/library/store.py`, `pdf_signer/settings.py`: The library resolved its configured parent before validating it, while settings skipped ancestor validation. Both now check components from the root without resolving links. Directory checks reject symlinks and Windows reparse points. POSIX ownership and mode checks allow system-owned sticky directories such as `/tmp`, where the sticky bit protects the next trusted entry against replacement. Unsafe library paths leave the library read-only and write attempts use its existing translated error.
- `pdf_signer/library/scan_source.py`: The existing pixel-count limit ran after decoders had opened the source. Regular scan files above 64 MiB now fail before decoder dispatch, including PDF page counting. HEIF opens by filename to permit lazy reads. AVIF's stream read is capped even if the file grows after the size check. All size refusals use the existing translated error.
- `tests/test_library_storage_security.py` and `tests/test_scan_input_limit.py` cover the affected entry points. Removed the reported whitespace in `tests/scan_factory.py` and `tests/test_tester_adversarial.py`.

## Verification

- Before the fixes, the configured storage regression had 3 failures and 1 pass. The oversized scan regression had 7 failures, each because a decoder was reached.
- `QT_QPA_PLATFORM=offscreen /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q -rs` — 221 passed, zero skipped, in 22.83 s.
- Project venv `python -m pip --disable-pip-version-check --no-cache-dir wheel --no-deps --no-build-isolation --wheel-dir /tmp .` — built the wheel. Archive check found eight handwriting fonts and eight OFL files. `python -m pip --disable-pip-version-check check` found no broken requirements.
- `git diff --check` and `git diff --check 2ab9009 -- '*.py' '*.toml' '*.md'` passed. The project defines no required formatter or linter command. Optional Ruff is absent.

Tester focus is ancestor rejection for both settings and library, preservation of the destination files, PDF page counting, and the AVIF stream cap. Filename-based decoders use a size check before opening the file. The Windows and macOS paths and the user's real-scan/CV/form check in Okular and Firefox were outside this run.

## Design conflicts settled

None.

## Noticed, not touched

None.
