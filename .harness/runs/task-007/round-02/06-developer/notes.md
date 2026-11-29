# Task 007 round 2 developer notes

Approved for architect review.

## Read

Reviewed the task design, relevant product design and architecture, Python guidelines, the earlier security and developer handoffs, the human fail-closed decision, and the form, whiteout, and save code.

## Changed

- `pdf_signer/core/forms_audit.py` now walks arrays and dictionaries from covered widgets through field ancestors and all their payload references, including appearance states and nested resources. It tracks visited indirect objects to handle cycles. The widget's page backlink is a containment edge, so the page tree stays outside the form graph.
- `pdf_signer/core/bake.py` drops unused page resources before serializing the candidate. MuPDF can leave a widget appearance in a resource dictionary shared by several pages even after redacting it on the owning page. The save pipeline checks the serialized candidate after garbage collection, with stable object IDs. It raises the existing English and Russian retained-content error before any destination write when a tracked object survives (PY-ERR-7). Used shared objects, including fonts, can cause a conservative refusal.
- `tests/test_forms_save.py` adds an outlined vector glyph shared with a surviving annotation's rollover or down appearance, a nested appearance resource, and an unshared case that saves successfully. Each case checks that the source bytes are unchanged.

## Ran

- The first focused regression failed twice on the original code because neither shared appearance was refused. After the fix, `python -m pytest -q tests/test_forms_save.py tests/test_forms_tester.py` passed 20 tests.
- An intermediate full run found a formatting failure. After formatting, `QT_QPA_PLATFORM=offscreen python -m pytest -q` passed all 331 tests in 33.46 seconds.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, `mypy --cache-dir /dev/null pdf_signer tests`, and `git diff --check` passed. All 152 Python files checked by the quality tools passed.
- `python -m pip wheel --no-cache-dir --no-build-isolation --no-deps --wheel-dir <temporary directory> .` built the wheel.

## Review focus and remaining live check

Review whether the candidate still refuses when a covered appearance resource is also needed by an unrelated surviving object. Confirm that the ordinary Latin and Cyrillic flattened-whiteout cases still save. The KDE/Wayland check in Firefox and Okular remains with the user.

No new suppressions. The previously flagged suppressions cover a positional Qt signal argument, two Qt editor overrides, a positional Qt focus traversal override, and intentional Cyrillic test text. Each has an inline rule ID and reason.

## Design conflicts settled

None. Implemented the human fail-closed decision.

## Noticed, not touched

None.
