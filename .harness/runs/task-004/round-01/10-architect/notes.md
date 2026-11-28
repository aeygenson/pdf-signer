# Architect review, task-004 round 1

Read: design, pyproject.toml, tests/test_code_quality.py, developer notes (rule tables, suppression inventory), human decisions.
Not run: I have no shell, so I could not run ruff, mypy or pytest. The developer's numbers are unverified by me (ruff 0, format clean, mypy 0 errors, 244 passed). The tester must rerun them.

Checks against the design:
- Steps 1-7 done. Ruff and mypy are pinned in the dev extra. pyproject has the ruff rule sets, per-file ignores, strict mypy, and two scoped untyped-call exemptions (pymupdf, pytestqt.qtbot) with comments.
- The quality test runs the three commands with fixed list args and a timeout. It skips with a clear reason only when the module is missing.
- No bare `noqa` or `type: ignore` found in pdf_signer/ or tests/. The developer's inventory lists each with a rule ID and reason.
- The skips in test_scan_heif.py are existing conditional skips on codec support, not new weakening.
- The complexity exceptions (bake, whiteout, settings) follow the user's decision in round 1. They are listed as follow-ups.
- Files were split by responsibility (whiteout_raster, storage, overlay_*, etc.). The developer reports the largest file at 299 lines.
- The 241 original cases are retained, plus 3 quality cases (244). The developer reports byte-identical bake output except for trailer IDs.

Small deviations, none affecting behaviour:
- Three error tests now also match the error message (a tightening, not a weakening).
- The ERR-7 post-commit directory-close behaviour is kept as a legacy exception, per user approval.

Open for the user's live check: the app opens, the signature library is present, and signing and saving work as before.
