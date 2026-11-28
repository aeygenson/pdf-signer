---
description: Python rules of this project (docs/python-guidelines.md) and the ruff/mypy gate
---
All Python in pdf_signer/ and tests/ follows docs/python-guidelines.md (rule IDs PY-*).
- New and changed code follows every rule; cite the rule ID in review issues.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests` and `mypy pdf_signer tests` must report nothing (tests/test_code_quality.py runs them; dev tools are pinned in [project.optional-dependencies] dev).
- Suppressions only with the rule ID and a reason on the same line; never a blanket noqa.
- Existing legacy exceptions (listed in the guidelines) stay until the planned rewrite task; do not add new ones without a reason in the report.
- Files stay <= 300 lines; no Linux-only code outside paths.py, core/platform.py and packaging/.
