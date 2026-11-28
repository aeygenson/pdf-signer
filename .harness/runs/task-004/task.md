PDF Signer, task 4: review and fix all Python code against a written set of Python guidelines (docs/design.md section 10 item 4). No new features, no behaviour change.

The user has such a rule set for Rust and wants the same quality bar for this Python code: small, readable, conventional, typed, checked by tools.

Source of truth: docs/design.md (8a code rules, 10), docs/architecture.md (11 conventions: 300-line limit, cross-platform rule). Tasks 1-3 are done and merged; do not restructure their designs.

## Step 1 (architect): the guidelines document
Write docs/python-guidelines.md (English). Each rule has an ID (for example PY-NAME-1, PY-ERR-2, PY-LOG-1, PY-TYPE-3), one or two lines of rule text, a short reason, the source link, and how it is checked (ruff rule code, mypy, a test, or review). Sources, read them yourself, do not cite from memory:
- PEP 8 (style), PEP 257 (docstrings), PEP 484 and the typing docs (type hints);
- Azure SDK for Python design and implementation guidelines (azure.github.io/azure-sdk/python_design.html, python_implementation.html): only the general rules that fit a desktop app (naming, errors and exception types, logging without secrets, type hints, docstrings, no mutable defaults, etc.), not the Azure client/service-specific ones;
- Microsoft Engineering Playbook, Python code review recipe (formatter, linter, type checker, pre-commit);
- Google Python Style Guide (language rules and style rules).
Where sources disagree, pick one and say why. Add project rules already in force: files <= 300 lines, no Linux-only code outside paths.py / core/platform.py / packaging, all UI strings via tr() in ru and en, never log signature images or full library paths, no unwrap-like bare except / silent failures.
Keep it practical: about 40-70 rules, grouped. The architect also states which rules the tools enforce and which are review-only.

## Step 2 (developer): tools
- Dev-only, pinned in [project.optional-dependencies] dev: ruff (lint + format) and mypy. No new runtime dependency. Check that wheels for CPython 3.14 exist; if a tool cannot be installed in your environment, stop with needs_human and say exactly which package and version.
- Configuration in pyproject.toml ([tool.ruff], [tool.ruff.lint] with the rule sets the guidelines name, [tool.mypy] strict or near-strict with stated exceptions for PySide6/PyMuPDF stubs).
- A test (tests/test_code_quality.py) that runs `ruff check`, `ruff format --check` and `mypy` on pdf_signer/ and tests/ and fails on any finding; skipped with a clear reason only when the tool is not installed.
- Update README (developer section): how to run them.

## Step 3 (developer): fix the code
- Bring every file in pdf_signer/ and tests/ in line with the guidelines, in small careful steps (one package at a time).
- Behaviour must not change: all existing tests keep passing unchanged in meaning; do not weaken or delete tests to make tools pass. Suppressions (noqa, type: ignore) only with a rule ID and a reason on the same line, and listed in the final report.
- Keep the 300-line limit; split files where needed.
- Do not touch the bundled fonts or licence files.

## Final report (developer, then each reviewer)
A table per rule group: rule ID, status (ok / fixed / suppressed with count), files touched. Tool output summary: ruff 0 findings, format clean, mypy 0 errors, full pytest count.

## Acceptance
- docs/python-guidelines.md exists with IDs, sources and checks.
- ruff check, ruff format --check, mypy: 0 findings; full test suite passes (241 or more).
- No functional change: the tester compares behaviour (saved PDF bytes for the existing bake tests, library load, UI tests) before and after.
- The user's live check: the app opens, the signature library is there, signing and saving work as before.
