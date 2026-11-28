# task-004, architect, step 1

Files: `docs/python-guidelines.md` (about 70 rules, 11 groups, IDs, sources, checks, decisions where sources disagree, tool-enforced vs review-only) and `docs/design/task-004.md` (plan for steps 2-3).

Main decisions:
1. Ruff (lint + format, 88 columns) and `mypy --strict` are the gate, run by `tests/test_code_quality.py`. No pre-commit; the test is the gate.
2. Google docstring sections on the PEP 257 shape; logging with lazy `%` args; built-in generics and `X | None`; every function annotated.
3. Project rules (300 lines, cross-platform, tr(), no secret logs, no silent failures) are PY-PRJ-*, partly test-enforced, partly review-only.

**Limit, please read:** I had no web access, so I did NOT read the PEP, Azure, Microsoft or Google pages. The rules follow those sources as I know them. Links go to the documents (no section anchors, no quotes), and the doc says this at the top. The developer will check the ruff codes by running ruff and must correct the doc where a code differs. Someone with web access should skim the four sources once. If you want that done before development, say so and provide the text, and I will redo the source column.

Facts found: `pyproject.toml` requires Python 3.14. Dev extras hold only pytest and pytest-qt. The only broad except in `pdf_signer/` is `core/document.py:58`. There is no print and no suppression yet. The empty untracked files in the worktree (`package.json`, `.env.*`, lock files) are not part of the project; I ignored them.

Not run: nothing (docs only).
