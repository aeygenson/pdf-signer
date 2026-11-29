# Task 007 security review, round 3

**Verdict `needs_human`.** Decide whether deleted-page saves must refuse output that still contains a deleted field’s appearance. I recommend requiring that check in both save modes before atomic replacement.

## Finding and earlier decisions

- Round 2 Security found that restoring `/OpenAction` after page selection could keep a deleted page and its field values in the saved PDF. Round 3 Developer handles simple opening destinations in `pdf_signer/core/forms_save.py:14` and verifies deletion against the serialized copy in `pdf_signer/core/forms_audit.py:110`. The new tests cover the original page reference, chained actions and detached widget and value objects.
- Round 3 Security found a remaining variant through static review. The deletion collector at `pdf_signer/core/forms_audit.py:90` records `/V`, `/DV` and `/RV`, but excludes `/AP` and its descendants. A PDF author can supply a deleted widget whose appearance is independently referenced by a surviving annotation, for instance as a rollover appearance. Garbage collection can keep that appearance after removing the page and widget, and the serialized check has no appearance xref to inspect. A recipient could recover field text, including text represented by outlines, from that stream. The risk applies to ordinary and flattened saves. This is a gap in the task’s newly added deletion audit (PY-ERR-7).
- Round 1 Security and round 2 Security previously found the same distinction between field values and appearance payloads in the flattened-whiteout path. The round 2 human decision required that path to remove the reachable appearance or refuse the save. That decision was specific to whiteouts. The analogous decision here is whether to require the same guarantee for deleted fields, with a regression covering an independently retained appearance, or explicitly accept the residual disclosure risk. The developer should implement the former if chosen.

## Checked

- Compared the project diff with `f6531f5` and reviewed the design, architecture, Python guidelines, earlier security handoffs and human decisions. Traced PDF parsing, field validation, password permissions, JavaScript preservation, signature warnings, flattening, deletion and whiteout verification, share’s save-first path, and staged file replacement. Checked field encoding and logging, sample and test data, secret handling, path and subprocess boundaries, and the dependency diff. No new runtime dependency or lockfile change.
- Reviewed all five flagged suppressions under PY-TOOL-2. `form_actions.py:52` allows Qt’s positional boolean. `form_editors.py:138` and `:158` use Qt override names. `page_view.py:184` uses Qt’s override name and positional boolean. `test_forms_write.py:23` keeps the intentional Cyrillic fixture. Each is scoped and carries a rule ID and reason.

## Verification

- `QT_QPA_PLATFORM=offscreen python -m pytest -q -p no:cacheprovider` passed all 352 tests in 39.54 seconds. The initial bare `pytest` launch failed collection with 51 project import errors. Running pytest as a module selected the worktree source.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, `mypy pdf_signer tests`, and `git diff --check f6531f5 -- docs examples pdf_signer tests` passed. The formatter and mypy checked 153 files.
- `python -m pip wheel --no-build-isolation --no-deps --wheel-dir <temporary directory> .` built the wheel from a temporary archive of HEAD. `pip-audit` was unavailable on the development PATH. The retained-appearance finding is static. The KDE/Wayland live check in Firefox and Okular remains pending with the user.
- Wrote only these two inbox reports.
