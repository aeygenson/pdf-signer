# Task 004 · Developer · Round 1

## Decision needed

1. **PY-DEF-2.** Ruff reports C901 and PLR0915 on `pdf_signer/core/bake.py:21` (complexity 19, 75 statements) and `pdf_signer/core/whiteout.py:114` (complexity 24, 67 statements). Both functions sequence checks that prevent retained whiteout content from reaching a saved PDF. Baking also coordinates signature embedding. Splitting these functions would touch the security-sensitive code reserved by the user's standing rule. Recommend authorizing two narrow legacy exceptions for these functions, with both Ruff codes and the reason on each definition. Keep the rules enabled elsewhere. If the user prefers extraction, approve that security-sensitive scope explicitly.

Reproduction: `python -m ruff check pdf_signer/core/{bake,whiteout}.py --select C901,PLR0915` reports the four findings. Neither earlier handoff raised this decision. The approved package order places the remaining core work before library, strings, top-level modules, UI, and tests.

## Read

Read the approved task design, main design §§8а and 10, architecture §11, the Python guidelines, the human decisions and prior developer handoffs. Inspected the quality gate, the relevant core code, the constructor's eager load and the atomic replacement's directory cleanup. The existing tool skip checks for a missing module. All three gate cases ran.

## Changes by rule group

| Group | Rule IDs | Status | Files |
|---|---|---|---|
| Naming | PY-NAME-5 | Fixed | `core/datefmt.py` |
| Style | PY-STYLE-1, PY-STYLE-4 | Fixed | Nine core modules below, with the conditional simplification in `core/save.py` |
| Style | PY-STYLE-8 | Suppressed (1) | `core/fsutil.py` |
| Imports | PY-IMP-1, PY-IMP-2 | Fixed | `core/fsutil.py`, `core/overlay.py`, `core/pageops.py`, `core/undo.py` |
| Imports | PY-IMP-5 | Suppressed (2) | `core/fsutil.py` |
| Documentation | PY-DOC-1, PY-DOC-2 | Fixed | `core/bake_image.py`, `core/datefmt.py`, `core/fonts.py`, `core/fsutil.py`, `core/links.py`, `core/overlay.py`, `core/pageops.py`, `core/save.py`, `core/undo.py` |
| Typing | PY-TYPE-1, PY-TYPE-3 | Fixed boundary types | `core/bake_image.py`, `core/fonts.py`, `core/overlay.py` |
| Typing | PY-TYPE-4 | Suppressed (8 new) | `core/bake_image.py`, `core/fonts.py`, `core/links.py`, `core/save.py` |
| Definitions | PY-DEF-4 | Fixed guideline | `docs/python-guidelines.md` |
| Definitions | PY-DEF-2 | Decision needed | `core/bake.py`, `core/whiteout.py` |
| Errors | PY-ERR-7 | Fixed guideline | `docs/python-guidelines.md` |
| Project | PY-PRJ-3 | Suppressed (1) | `core/datefmt.py` |
| Tools | PY-TOOL-1, PY-TOOL-2, PY-TOOL-3 | Gate exercised, findings remain | `tests/test_code_quality.py` (read) |

Core paths above are relative to `pdf_signer/`. The rest of the rule review is pending.

## Legacy exceptions and follow-ups

| Rule | Location | Reason |
|---|---|---|
| PY-DEF-4 | `pdf_signer/library/store.py:51` | Preserve the eager load and recovery performed by `Library()`. Documented as approved. |
| PY-ERR-7 | `pdf_signer/core/fsutil.py` | Preserve propagation of a directory-close error after replacement. Follow-up: handle it like the existing post-commit directory-sync warning so the user sees that the file was saved and cleanup failed. |
| PY-DEF-3 | `core/document.py:160`, `core/render.py:12` | Existing FBT001 and FBT002 exceptions preserve positional flag callers. Two lines, three codes. |
| PY-ERR-2, PY-ERR-8 | `core/document.py:64,66,71` | Existing cleanup-and-reraise exception. Two TRY301 suppressions preserve shared cleanup. |
| PY-PRJ-4 | `docs/python-guidelines.md` | The earlier approved clarification permits embedding signatures in user-requested PDFs. |
| PY-IMP-5 | `core/fsutil.py:16,17` | PLC0415 on two imports kept on the POSIX branch to preserve imports on Windows. |
| PY-STYLE-8 | `core/fsutil.py:179` | PTH105 at the existing atomic replacement boundary. |
| PY-PRJ-3 | `core/datefmt.py:37` | RUF001 on the regular expression for intentional Cyrillic date tokens. |
| PY-TYPE-4 | `core/bake_image.py` (2), `core/fonts.py` (3), `core/links.py` (2), `core/save.py` (1) | New narrow no-untyped-call suppressions for PyMuPDF annotations. Each line names the affected API. |
| PY-TYPE-4 | `core/document.py:49,56,65,69,72,118,122,151,195`, `core/render.py:16,20` | Eleven existing no-untyped-call suppressions for PyMuPDF annotations. |
| PY-SEC-2 | `tests/test_code_quality.py:24` | Existing S603 suppression for fixed arguments, no shell and a timeout. |

## Verification

- CPython 3.14.4, Ruff 0.15.7 and compiled mypy 1.19.1. Verified the cached CPython 3.14 mypy wheel and the compatible Python 3 Ruff wheel.
- `python -m pip wheel --no-deps --wheel-dir /tmp/task004-round1-07-wheel .` built the wheel.
- Final `QT_QPA_PLATFORM=offscreen python -m pytest -q` reported **241 passed, 3 failed** in 26.59 seconds. All three failures were quality gate cases.
- Whole-tree `ruff check pdf_signer tests` reported **1,612 findings**. `ruff format --check pdf_signer tests` reported **77 files to reformat, 25 already formatted**. `mypy pdf_signer tests` reported **776 errors in 72 files**.
- Scoped Ruff lint and format checks passed on the nine edited core files. Scoped mypy with `--follow-imports=silent` reported zero errors in those files. `git diff --check` passed.
- The before/after PDF byte comparison and the live check remain pending. After the core work resumes, verify whiteout and signature baking, atomic save, library load and recovery, and the existing UI tests.

## Noticed, not touched

None outside the task.
