Design approved by the user. Before step 1 the developer (or architect) corrects docs/python-guidelines.md with these source facts, checked by the orchestrator on 2026-11-28 against the live pages:

1. Replace the "Provenance note" with: "Sources checked 2026-11-28 against the live pages; Azure rules cited by their rule IDs."
2. Azure SDK (AZ), use the real rule IDs in the Source column:
   - keyword-only optional args: python-codestyle-optional-args, python-client-optional-arguments-keyword-only; max 5 positional: python-codestyle-long-args (PY-DEF-2, PY-DEF-3).
   - type hints on public API: python-codestyle-pep484; built-in generics: python-codestyle-use-builtin-generics (PY-TYPE-1, PY-TYPE-2). Note: AZ's python-codestyle-union-optional still prefers Optional/Union for old Pythons; we choose X | None on 3.14 (add to the decisions table).
   - logging: python-logging-usage, python-logging-nameed-logger (PY-LOG-1). python-logging-sensitive-info allows sensitive data at DEBUG only; we are stricter (never) - say so in PY-LOG-3.
   - errors: ValueError for validation from python-params-client-validation; python-errors-use-standard-exceptions (PY-ERR-4); chaining python-errors-use-chaining (PY-ERR-5).
   - __all__: AZ python-codestyle-public-api wants public names in __all__; our PY-DES-4 differs - record the choice in the decisions table.
   - AZ does NOT cover: mutable defaults (PY-DEF-1 -> GG 2.12, PEP8 only), properties cost (PY-DEF-9 -> GG 2.13 "cheap, straightforward, unsurprising"; AZ only python-codestyle-properties "properties instead of getters/setters"), pathlib (PY-STYLE-8 -> PRJ only). Remove AZ from those rows.
   - AZ docstring examples use Sphinx/reST fields; we choose Google sections - add to decisions.
   - AZ python-codestyle-static-methods ("do not use static methods"): decide adopt or not and record it.
3. Microsoft Engineering Playbook Python recipe (MS) recommends Pylint + Flake8 (flake8-docstrings, pep8-naming), Black/autopep8/yapf, Bandit, Pyright, pre-commit; it does not mention ruff or mypy. Add to the decisions table: ruff replaces Flake8 + Pylint + Black + Bandit (ruff E/W/F/N/D/PL/S rule sets cover them); mypy instead of Pyright (AZ python-tooling-mypy recommends mypy). Fix PY-TOOL rows accordingly.
4. Google (GG): line length 80 (3.2), imports modules only (2.2, exemptions typing/collections.abc), mutable global state 2.5, assert 2.4, power features 2.19 (add a short rule PY-DES-6 "avoid metaclasses, dynamic attribute tricks, import hacks"), logging 3.10.1, TODO 3.12. Use these section numbers in the Source cells.
5. Ruff codes: if a code in the table no longer exists in the pinned ruff (for example TRY200 was removed in favour of B904), fix the cell.
Then continue with the steps of docs/design/task-004.md.