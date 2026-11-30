# Security review, round 3

**Verdict: approved.** No high or critical findings. One medium macOS cleanup ownership gap remains.

## Reviewed

- Compared the 35 project-file changes against pre-task commit `eaefa85`. Read the approved designs, architecture, Python guidelines, prior security handoffs and round-2 human decisions.
- Checked converter discovery and fallback, fixed script texts and path arguments, Word's guard and macro-disable readback, private copies, Windows process identity checks, macOS close and restore behavior, and the stale-folder scope. Checked cleanup and conversion logging for document contents, secrets and full paths.
- Checked all four follow-ups in code and tests. The macOS Word lock now coordinates separate PDF Signer processes. Cleanup runs independently of cancellation. Static ZIP candidates, including a prefixed ZIP with a legacy suffix, are bounded before copy and directory validation runs on the private copy. Windows Save checks the baked size before commit. The macOS CI install retries and still requires LibreOffice.
- The moved `S603` suppression in `runner.py` retains its PY-SEC-2 reason. The same argv-based call uses `shell=False` and runs under the bounded runner. The macOS lock test skips Windows because it exercises POSIX `flock`. No dependency or lockfile changes. `pip-audit` was unavailable locally.

## Open issue

- **Medium** · `pdf_signer/core/office/mac_cleanup.py:55` and `:78` · A stopped probe is used as proof of launch ownership. If the user starts Word or Pages after the probe and then cancels before the helper starts, cleanup can quit the user's app when it has no open documents. The same sequence is possible on a helper timeout. The default quit prompt is preserved. Round 1 identified the stopped-snapshot issue, and the round-2 decision accepted a quit-and-relaunch race while retaining the rule that PDF Signer quits only an app it started. This case needs no relaunch. Skip quit when launch ownership is unknown, and cover the stopped-probe, user-start, cancelled-helper sequence (PY-DOC-4, PY-DES-5). This is a source-level finding pending native verification.

## Verification

- `QT_QPA_PLATFORM=offscreen python -m pytest -q -ra -p no:cacheprovider` with the shared project venv passed: **624 passed, 10 skipped**. The skips cover desktop and native OS tests and two unavailable network namespace checks. Ruff lint and format and strict mypy for Linux, Windows and macOS passed as part of the suite.
- Focused office tests, the wheel build in `test_wheel_contains_bundled_icons`, and a real Linux LibreOffice `.docx` conversion with a second session running passed: **94 passed** with `PDF_SIGNER_REQUIRE_LIBREOFFICE=1`.
- `git diff eaefa85 --check` passed. Wrote only the two harness inbox files. No commit or push.
- Round-3 GitHub CI remains for the orchestrator. Word and Pages were unavailable for native checks here. The deferred live checks in `docs/run-from-source.md` remain open.
