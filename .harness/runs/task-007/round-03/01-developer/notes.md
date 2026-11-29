# Task 007, developer round 3

Approved for architect review.

## Read

- Reviewed the approved task design, the relevant sections of the main design and architecture, the Python guidelines, the earlier handoffs, and the human decisions.
- Traced page selection, field pruning, flattening, JavaScript preservation, the whiteout audit, and the atomic save call. Round 2's last finding concerns page deletion, separate from the earlier flattened-whiteout findings.

## Changed

- `pdf_signer/core/forms_save.py` drops an explicit opening destination when it points to a deleted page. A surviving destination is preserved, including an array-form action. MuPDF's page selection could discard the catalog opening action, and restoring it unconditionally brought the deleted page and its widgets back into the serialized file.
- `pdf_signer/core/forms_audit.py` records deleted pages, their exclusive widgets and field ancestors, and indirect value objects before selection. It uses stable object IDs to check the garbage-collected PDF before returning save bytes. Shared field parents and values used by remaining widgets are excluded from the deletion audit.
- `pdf_signer/core/bake.py` applies that check before the existing atomic save, for ordinary and flattened output. The existing covered-form whiteout check shares the serialization pass.
- `pdf_signer/strings/en.py` and `pdf_signer/strings/ru.py` translate the save refusal. `tests/test_forms_page_selection.py` covers direct and indirect opening actions, array destinations, script chains, and detached widget and value references.

## Design conflicts settled

- The design leaves chained opening actions that keep a deleted page reachable unspecified (`docs/design/task-007.md:189`, page-deletion guarantee in the behaviour-on-failure section). Save now fails before writing when an action chain or another restored reference still retains audited deleted data. This preserves the existing JavaScript and the user's edits without publishing the unsafe copy. The regression covers both save modes (PY-ERR-7).

## Verification

- Before the fix, `QT_QPA_PLATFORM=offscreen python -m pytest -q --tb=no tests/test_forms_page_selection.py` reported 8 failures and 6 passes. After the fix and added cases, the targeted suite passed all 20 tests.
- `QT_QPA_PLATFORM=offscreen python -m pytest -q` passed all 352 tests in 34.58s.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, `mypy pdf_signer tests`, and `git diff --check` passed. The formatter and mypy checked 153 files.
- `python -m pip wheel --no-build-isolation --no-deps --wheel-dir <temporary directory> .` built the wheel.
- No added or broadened suppressions. The earlier five flagged lines retain inline rule IDs and reasons (PY-TOOL-2). They cover the positional Qt signal argument, two Qt method names, one Qt method name and positional argument, and the intentional Cyrillic test data.

## Open

- The user's KDE/Wayland check in Firefox and Okular remains pending. For review, compare a retained opening target, a dropped opening target, and the save refusal when a preserved action chain keeps deleted content reachable.

## Noticed, not touched

- No out-of-scope findings.
