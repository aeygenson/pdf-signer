# Task 007 round 2 developer notes

Approved for architect review.

## Read

Reviewed the task design, relevant product design and architecture, Python guidelines, round 1 handoffs and human decisions, and the form read, flatten, whiteout audit, and save paths.

## Changed

- `pdf_signer/core/forms_audit.py` and `pdf_signer/core/bake.py` collect covered widget and field object IDs before flattening, including indirect value objects, and reject a candidate that retains them after serialization. The prior audit could derive zero text terms from a vector appearance even while an action kept the field reachable. The existing translated retained-content error aborts before any file replacement (PY-ERR-7).
- `pdf_signer/core/forms_read.py` reads widgets individually in annotation order so a malformed widget does not interrupt other fields. An unreadable annotation list yields no tab stops for that page. Logging records only counts (PY-ERR-3, PY-ERR-6, PY-LOG-3).
- `tests/test_forms_read.py` and `tests/test_forms_save.py` cover continuation after a widget loader error and rejection of retained field and indirect value objects on a rotated page with a vector appearance. The ordinary flattened whiteout success test also passed.

## Ran

- Initial focused regressions reproduced both defects with 2 failures. After the fixes, `python -m pytest -q tests/test_forms_read.py tests/test_forms_save.py` passed all 21 tests.
- `QT_QPA_PLATFORM=offscreen python -m pytest -q` passed all 325 tests in 32.65 seconds.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, `mypy --cache-dir /dev/null pdf_signer tests`, and `git diff --check` passed.
- `python -m pip wheel --no-cache-dir --no-build-isolation --no-deps --wheel-dir <temporary directory> .` built the wheel.

## Review focus

Check that flattened whiteout fails before replacement when a covered object remains in the serialized PDF, including when no text can be extracted from its appearance. Check that an unreadable widget leaves the surrounding fields in tab order. The KDE/Wayland live check in Firefox and Okular remains for the user.

No new suppressions. The existing suppressions flagged by the harness cover a positional Qt signal argument, two Qt editor overrides, the positional Qt focus traversal override, and intentional Cyrillic test text. Each is narrow and has an inline rule ID and reason.

## Design conflicts settled

None.

## Noticed, not touched

None.
