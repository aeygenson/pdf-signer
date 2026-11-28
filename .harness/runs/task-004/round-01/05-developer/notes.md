# Task 004 · Developer · Round 1

## Decision needed

1. **PY-DEF-4, eager library initialization.** The rule forbids I/O during initialization. `pdf_signer/library/store.py:43` calls `_load()` before returning. `tests/test_library_store.py:89` constructs `Library()` and immediately checks that the preexisting files' private modes were repaired. The recovery test at line 107 also checks a backup written during construction. Both currently pass. Moving I/O to an explicit constructor or deferring it changes what existing `Library()` callers observe. Recommend an explicit legacy exception for eager library loading and recovery, with the rule retained for new constructors.
2. **PY-ERR-7, failure after commit.** `pdf_signer/core/fsutil.py:151` commits the replacement. An error from the directory close at line 160 still propagates. Injecting an `OSError` only on closing that directory descriptor, after closing the real descriptor, raised `OSError` to the caller while the target held the new bytes. The rule expects a failed operation to leave the original untouched. Recommend preserving this existing edge case in task 004 and having the design distinguish pre-commit failures from post-commit cleanup errors. A later behavior fix could treat post-commit directory-close errors like the existing post-commit directory-sync warnings.

The previous round's decisions concerned positional Boolean flags, cleanup-and-reraise, and embedding signatures. Neither decision above revisits those points. The approved task design requires a human decision before making a behavior change. No design conflict was settled by choosing a different behavior.

## Read and changed

Read the task design, main design §§8а and 10, architecture §11, both human handoffs and the previous developer handoff. Opened the cited source pages. Audited the quality test. Its skip checks module absence and all three commands ran in the full suite. Its existing S603 suppression is for a fixed interpreter, modules and arguments, without a shell and with a timeout.

| Group | Rule IDs | Status | Files |
|---|---|---|---|
| NAME | PY-NAME-5 | Fixed two local names | `pdf_signer/core/geometry.py` |
| STYLE | PY-STYLE-1 | Fixed in four core files | `pdf_signer/core/{document,geometry,render,search}.py` |
| IMP | PY-IMP-3 | Fixed in document module | `pdf_signer/core/document.py` |
| DOC | PY-DOC-1, PY-DOC-2, PY-DOC-4 | Fixed in four core files | `pdf_signer/core/{document,geometry,render,search}.py` |
| TYPE | PY-TYPE-1, PY-TYPE-3, PY-TYPE-4 | Fixed local boundary types, suppressed 11 untyped PyMuPDF calls | `pdf_signer/core/{document,render,search}.py` |
| DEF | PY-DEF-3 | Fixed flag passing and guideline, suppressed two lines with three codes | `docs/python-guidelines.md`, `pdf_signer/core/{document,render}.py`, `pdf_signer/ui/render_queue.py` |
| DEF | PY-DEF-4 | Decision needed | `pdf_signer/library/store.py` (read) |
| ERR | PY-ERR-2, PY-ERR-8 | Documented cleanup handler, suppressed two TRY301 findings | `docs/python-guidelines.md`, `pdf_signer/core/document.py` |
| ERR | PY-ERR-7 | Decision needed | `pdf_signer/core/fsutil.py` (read) |
| PRJ | PY-PRJ-4 | Fixed guideline wording | `docs/python-guidelines.md` |
| SEC | PY-SEC-2 | Existing suppression confirmed (1) | `tests/test_code_quality.py` (read) |
| TOOL | PY-TOOL-1, PY-TOOL-2, PY-TOOL-3 | Existing gate exercised, repository-wide cleanup pending | `pyproject.toml`, `tests/test_code_quality.py` (read) |
| LOG, DES, all remaining rules | Remaining IDs | Review pending | — |

### Suppressions

- PY-DEF-3 preserves positional callers at `pdf_signer/core/document.py:160` (FBT001 and FBT002) and `pdf_signer/core/render.py:12` (FBT001).
- PY-ERR-8 preserves shared cleanup when password validation raises at `pdf_signer/core/document.py:64` and `:66` (TRY301). Ruff exempts the cleanup-and-reraise handler at line 71 from BLE001, so it carries the PY-ERR-2 note without a redundant suppression.
- PY-TYPE-4 covers untyped PyMuPDF operations at `pdf_signer/core/document.py:49,56,65,69,72,118,122,151,195` and `pdf_signer/core/render.py:16,20` (no-untyped-call).
- Existing PY-SEC-2 at `tests/test_code_quality.py:24` (S603).

## Verification

- CPython 3.14.4 used with the installed Ruff 0.15.7 and mypy 1.19.1. Both compatible wheel files are in the prior developer's wheel directory.
- `QT_QPA_PLATFORM=offscreen python -m pytest -q` before and after the partial cleanup reported **241 passed, 3 failed**. The same three quality checks failed in both runs. The isolated library permission and recovery tests reported **5 passed**.
- Ruff lint and format checks on the four edited core files reported **0 findings** and **4 already formatted**. Strict `mypy --follow-imports=silent` on those files reported **0 errors**.
- Whole-tree `ruff check pdf_signer tests` reported **1,693 findings**. `ruff format --check pdf_signer tests` reported **85 files requiring formatting**. `mypy pdf_signer tests` reported **788 errors in 77 files**.
- `python -m pip wheel --no-deps --wheel-dir /tmp/task004-approved-wheel .` built the wheel. `git diff --check` passed.
- Repository-wide cleanup is pending. The before/after baked PDF byte comparison and the user's live check were not run. When cleanup resumes, verify existing positional render callers, cleanup after authentication failure, and eager library load and recovery.

## Noticed, not touched

None outside task scope.
