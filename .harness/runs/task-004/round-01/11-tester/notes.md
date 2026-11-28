# Tester notes, task-004 round 1

Ran (venv copy with pinned ruff 0.15.7, mypy 1.19.1, pillow-heif 1.9.0, in a temp dir, deleted afterwards):
- ruff check pdf_signer tests: all passed. ruff format --check: 112 files formatted.
- mypy pdf_signer tests: no issues in 112 files (with pillow-heif installed).
- full pytest: 244 passed (241 + 3 heif tests when pillow-heif is present). Without pillow-heif: 241 passed, 3 skipped, and the mypy quality test fails on the missing `pillow_heif` import. That is an environment gap: pillow-heif is a declared runtime dependency (pyproject.toml:14) but is missing from the shared .venv. This is not a code defect.
- Behaviour check: the BASE-commit tests (merge-base with main), run against the new pdf_signer, gave 239 passed. The 2 failures need repo-root resources (fonts/licences), which my copy lacked. They also pass in the full run in the repo.
- Skip/suppression flags: the heif skips are conditional on a missing codec, each with a reason. Suppressions I sampled carry a rule ID and a reason (PY-DEF-2/3, PY-ERR-8). The quality-test skip applies only when a tool is not installed.
- Not run: mutation checks of the changed conditions (a quality test that shells out to tools gave no useful target); the live GUI check is for the user.
