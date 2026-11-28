# Task 004 · Developer · Round 1

## Decision needed

1. **PY-DEF-3 and public signatures.** The guideline requires keyword-only Boolean flags. The approved design at `docs/design/task-004.md:27` permits only annotations on public signatures. `PdfDocument.render` accepts positional `dark` at `pdf_signer/core/document.py:122`, and the UI passes it positionally at `pdf_signer/ui/render_queue.py:103`. Ruff reported FBT001 and FBT002 on that definition. `inspect.signature(PdfDocument.render).bind(object(), 0, 1.0, False)` confirmed that the call is supported. Recommend retaining existing positional signatures with narrow rule-ID-tagged exceptions and using keywords in callers when the interface supports them.
2. **PY-ERR-2 and cleanup before re-raising.** `pdf_signer/core/document.py:58` closes the just-opened document on unexpected `Exception` subclasses, then re-raises. The handler fails the written rule's requirement for a UI/worker boundary that logs and informs the user. Narrowing the catch can lose cleanup for unlisted exceptions, and replacing it with unconditional failure cleanup extends cleanup to `BaseException` subclasses such as `KeyboardInterrupt`. Recommend a rule-ID-tagged exception for cleanup that immediately re-raises, preserving the current exception coverage and output.
3. **PY-PRJ-4 and signed PDFs.** The guideline at `docs/python-guidelines.md:165` literally prohibits saving signature images outside the library. Existing signing embeds the signature image in the saved PDF through `pdf_signer/core/bake.py:161` and `pdf_signer/core/bake_image.py:10`. The task explicitly requires signing and saving as before. Recommend clarifying that the output PDF may embed a signature and that the restriction covers standalone signature images and logging.

## Read and changed

Read the human decision, task design, design §§8а and 10, architecture §11, relevant PDF open/render/save code and tests, and the upstream guideline pages. Applied the human's source corrections to `docs/python-guidelines.md`. Added the pinned dev tools, Ruff and strict mypy settings, three parametrized quality checks, and README commands. PySide6 and PyMuPDF both ship `py.typed` in these versions, so strict checking keeps their annotations enabled. No application code or existing test changed.

| Group | Rule | Status | Files |
|---|---|---|---|
| Sources and conventions | NAME, STYLE, IMP, DOC, TYPE, DEF, ERR, LOG, DES, TOOL | Source corrections applied. Application conformance remains open. | `docs/python-guidelines.md` |
| Project checks | PY-PRJ-7, PY-TYPE-5, PY-TOOL-1, PY-TOOL-3 | Tooling implemented and exercised. The checks expose existing findings. | `pyproject.toml`, `README.md`, `tests/test_code_quality.py` |
| Subprocess | PY-SEC-2 | Suppressed (1) | `tests/test_code_quality.py:24` |

Only new suppression is S603, marked PY-SEC-2 on the same line. The test invokes the current Python interpreter with fixed modules and arguments, without a shell and with a timeout. The configuration exempts test docstrings and assertions under PY-DOC-5 and PY-ERR-9.

## Verification

- Downloaded and installed compatible Ruff 0.15.7 and mypy 1.19.1 wheels in a CPython 3.14 virtual environment. Ruff uses a platform wheel compatible with Python 3.14, while mypy has a CPython 3.14 wheel.
- `QT_QPA_PLATFORM=offscreen python -m pytest -q` before tooling gave **241 passed**. With both tools installed after adding the gate it gave **241 passed, 3 failed**. The three new tests surfaced the Ruff, format, and mypy findings below. With both tools absent, the dedicated quality tests gave **3 skipped**, with explicit installation instructions.
- `python -m ruff check pdf_signer tests` gave **1,736 findings**. Counts by rule prefix were ANN 648, D 499, TID 149, RUF 124, PT 66, ARG 63, FBT 44, N 34, I 25, UP 17, B 14, PLC 12, TRY 9, PLR 8, S 8, C 4, SIM 4, F 4, E 2, PTH 1, PLW 1, and T 1.
- `python -m ruff format --check pdf_signer tests` found **88 files requiring formatting** and 14 already formatted. The new quality test passed its own Ruff lint and format checks.
- `python -m mypy pdf_signer tests` gave **802 errors in 80 files** across 102 source files.
- `python -m pip wheel --no-deps -w /tmp/task004-dev/dist .` built the project wheel. `git diff --check` passed.

The application cleanup and per-rule completion report are pending these decisions. The tester's before/after bake byte comparison and the user's live check were not run. After implementation, pay particular attention to positional render calls, cleanup on open failure, and the typed-signature toolbar save path.
