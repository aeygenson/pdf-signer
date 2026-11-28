# task-004: Python guidelines, ruff and mypy

## Goal
A written rule set (`docs/python-guidelines.md`, about 70 rules with IDs, sources, checks) and
dev tools (ruff, mypy) that enforce it by a test. All existing Python is brought in line with no
behaviour change.

## Out of scope
New features; behaviour change; restructuring designs of tasks 1-3; runtime dependencies;
pre-commit config; fonts and licence files; CI.

## Changes
- `docs/python-guidelines.md` (this step, done).
- `pyproject.toml`: dev extras add pinned `ruff`, `mypy` (check CPython 3.14 wheels; if not
  installable, stop `needs_human` naming package and version). `[tool.ruff]` line-length 88,
  target py314; `[tool.ruff.lint] select` per the guidelines notes; `per-file-ignores` for
  `tests/` (`D`, `S101`, `ANN` on fixtures only if justified); `[tool.mypy]` strict, with
  per-module overrides for `PySide6.*`, `fitz`/`pymupdf` documented in comments.
- `tests/test_code_quality.py`: runs the three commands via `subprocess` with
  `sys.executable -m ruff|mypy`, list args, timeout, asserts return code 0 and shows output;
  `pytest.skip` with reason if the module is missing (`importlib.util.find_spec`).
- `README.md` developer section: the three commands.
- Fix code package by package, in this order: `core/`, `library/`, `strings/` + top-level
  modules, `ui/`, `tests/`. Run the full suite after each package.

## Interfaces
None new. Only the test above. Public function signatures stay the same (only annotations added).

## Behaviour on failure
Tool missing: quality test skipped with a reason. A tool finding fails the test and prints the output.
Formatter changes are mechanical; rerunning is idempotent.

## Tests
Existing suite (241+) unchanged in meaning. Tester: before/after comparison of baked PDF
bytes for bake tests (compare on `main` vs branch), library load, UI tests; `ruff check`,
`ruff format --check`, `mypy` clean; no test deleted or weakened (diff of assertions).
User live check: app opens, signature library present, sign and save as before.

## Risks
- Strict mypy with PySide6/PyMuPDF may need many narrow overrides; keep them per module and listed.
- Annotation fixes can hide behaviour changes (for example reordering, default values); developer
  must not touch logic. `except Exception` at `core/document.py:58` needs review under PY-ERR-2.
- Splitting files that formatting pushes past 300 lines: split by responsibility.
- The guidelines were written without web access; sources need one skim (see the note in the doc).

## Ask first
New runtime dependency; raising the 300-line limit; disabling a rule group wholesale; a change
that needs a behaviour change to satisfy a rule (stop `needs_human`).

## Steps
1. Tools: pyproject config, quality test, README; get the tools running; record the baseline
   count of findings per rule group in notes.
2. Fix `core/`; 3. `library/`; 4. `strings/`, top-level modules; 5. `ui/`; 6. `tests/`.
   Each step: full pytest green, files under 300 lines.
7. Final report tables per rule group (ID, ok/fixed/suppressed count, files), plus the list of
   suppressions and tool output summary.
