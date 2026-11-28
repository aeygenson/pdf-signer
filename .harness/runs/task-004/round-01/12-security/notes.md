# Security review · task-004 round 1

**Approved.** No high or critical findings. One new low-severity docstring overstates the external-link confirmation behavior.

## Reviewed

Compared the project diff against pre-task commit `c46b568` and read the design, architecture, task risks, guidelines, earlier user decisions, and the tester handoff. Checked the linked PEPs, Python typing docs, Azure SDK guidelines, Microsoft recipe, and Google guide for the relevant guidance.

| Rule group and IDs | Status | Reviewed locations and evidence |
|---|---|---|
| PY-SEC-1 through PY-SEC-4 | OK, with 9 justified suppressions across the group | Test-only suppressions cover fixed-seed image fixtures, fixed interpreter subprocess arguments with timeouts, path literals used as data, and synthetic secrets. PDF links still require a click and an allowed scheme. |
| PY-LOG-1, PY-LOG-3, PY-PRJ-4 | OK, with 1 justified suppression for PY-LOG-1 | Reviewed application log call sites and the moved library storage code. The logger name is stable and library warnings use counts or exception types. The probe's stdout carries test data. |
| PY-ERR-1, PY-ERR-2, PY-ERR-7, PY-ERR-8 | OK with documented legacy exceptions | `core/document.py` closes then re-raises initialization failures. The eight PY-ERR-8 suppressions preserve existing handlers. `core/fsutil.py` still stages and verifies before replacement. A post-commit directory-close error can propagate, as recorded in the user-approved exception. |
| PY-DEF-2, PY-TYPE-4, PY-TYPE-5 | Justified complexity and typing suppressions | Reviewed security-sensitive paths and the test changes against the baseline. The bake and whiteout complexity exceptions preserve existing ordering. The mypy exclusion is limited to untyped calls through PyMuPDF and pytest-qt. PySide6 and PyMuPDF annotations remain enabled. |
| PY-PRJ-1, PY-PRJ-2, PY-PRJ-6, PY-PRJ-7, PY-TOOL-1 through PY-TOOL-3 | OK | Existing size gate passes. The POSIX storage checks remain guarded. No runtime requirement, lockfile, bundled font, or licence changed. The gate fails on a tool error and skips only a missing tool. The HEIF/AVIF skips already existed and their conditions are unchanged. |

Reviewed the trust boundaries from CLI and file dialogs to PDF and scan parsing, and from PDF links to the desktop handler. Compared password handling, scan input limits, library record validation, symlink and hard-link checks, private file modes, and whiteout verification to the baseline. The storage split keeps the same validation and recovery order. Reviewed the inline suppression inventory for same-line IDs and reasons, with attention to security checks. See the developer's round-01/09 notes for the full per-rule inventory.

## Ran

- On CPython 3.14.4 with Ruff 0.15.7 and mypy 1.19.1, `python -m ruff check pdf_signer tests` passed with zero findings, `python -m ruff format --check pdf_signer tests` reported 112 files already formatted, and `python -m mypy pdf_signer tests` reported no issues in 112 source files. Installed wheel metadata shows Ruff's platform wheel and mypy's CPython 3.14 platform wheel.
- `python -m pytest -p no:cacheprovider -q` with offscreen Qt reported **244 passed** in the review tree and **241 passed** in a full pre-task archive. No skips in either run.
- Ran the existing bake/save redaction case and both signature bake cases on each revision. All three passed on both. Compared the three saved PDFs byte for byte. Each pair had the same size and differed only in the PDF trailer `/ID` values.
- `python -m pip check` reported no broken requirements. Built `pdf_signer-0.1.0-py3-none-any.whl` using `pip wheel --no-deps` from a temporary archive. The first, non-isolated build could not import setuptools. The isolated build succeeded with the declared backend.
- `git diff c46b568 --check` passed.

## Open and unrun

- **Low, `pdf_signer/ui/page_links.py:45`**. The new docstring says external links are confirmed. A user clicking a permitted URL in a PDF instead hands it directly to the OS handler, as the existing design requires. Update the docstring to describe the explicit click and direct handoff. No new behavior or security exposure.
- `pip-audit` was unavailable on PATH and in the test environment, so a dependency advisory audit was not run. Runtime and build pins are unchanged.
- The user's live desktop check remains pending. The automated UI checks ran offscreen against test fixtures.

Only these inbox review artifacts were written.
