# Task 015 security review, round 4

## Reviewed

- Read the project diff from `b9e22d1`, the task design and Python guidelines, the earlier security handoffs and human decisions, and the existing file-open, profile, conversion, and Windows mail code used by the frozen launcher.
- The workflow uses SHA-pinned first-party actions, read-only repository permissions, and checkout without persisted credentials. No workflow binds signing credentials. The marked signing hook runs on a main push, skips with no credentials, and fails closed if configured before signing is implemented. The install guide points users to a reviewed commit on the canonical repository's main branch. The round-4 test catches dot and bracket references, context serialization, folded expressions, case variants, and secret inheritance.
- Windows writes per-user Open With registrations and quotes the executable and document arguments separately. macOS declares alternate handlers. The installer does not target the settings and signature store. The frozen launcher accepts only the exact MAPI helper prefix, leaves other arguments to the existing app, and has a test that imports this worktree even when the interpreter comes from another checkout.
- Platform constraints pin the installed package set and the workflow checks it. There is no lock-file diff. The approved version-only resolution remains. PyInstaller 6.22.3 is past the affected ranges in the two recent upstream bootloader advisories reviewed. The Inno revision history's security fix for a PowerShell example concerns a script this installer does not use. [PyInstaller changelog](https://pyinstaller.org/en/v6.22.3/CHANGES.html) [Bootloader advisories](https://github.com/pyinstaller/pyinstaller/security/advisories) [Inno Setup revision history](https://jrsoftware.org/files/is6-whatsnew.htm)
- Reviewed the harness suppression flags. S603 at `packaging/bundle_build.py:39`, `packaging/check_pins.py:39`, `tests/ci_installed.py:25`, `tests/ci_smoke_built.py:59`, `:110`, `:156`, `tests/test_packaging_launcher.py:31`, and `tests/test_packaging_metadata.py:127` covers argument-list subprocess calls with no interpolation into a shell program. PowerShell source is fixed and receives the PID via the environment. The smoke subprocess is bounded by open, close, and cleanup deadlines. N802 at `tests/ci_smoke_built.py:19`, `:21`, and `:29` preserves the native AppKit selectors (PY-NAME-2). The flagged main guards are entry-point guards. The signing placeholder deliberately fails closed, and the earlier narrow assertion was replaced by workflow-wide and signing-step checks. The existing missing-dev-tool skip did not trigger in the gate. These exceptions are consistent with PY-SEC-2 and PY-TOOL-2.
- Reviewed the design risks around unsigned artifacts, the windowed executable, macOS ad-hoc signing, artifact size and native dependencies, disk-image cleanup, and update/uninstall races. The install guide retains the whiteout limitation. The pre-existing 358-line architecture document has a one-line replacement. New files are within 300 lines.

## Changed

Only these harness notes and the handoff. No project files changed.

## Ran

- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 MYPY_CACHE_DIR=/tmp/pdf-review-mypy RUFF_CACHE_DIR=/tmp/pdf-review-ruff /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q -o cache_dir=/tmp/pdf-review-pytest` reported **714 passed, 17 skipped**. The focused packaging and quality run reported **40 passed**, including Ruff lint, Ruff format, and all three mypy platform views.
- `python -m pip wheel --no-deps --no-build-isolation --wheel-dir <temporary output> <temporary source snapshot>` built `pdf_signer-0.1.0-py3-none-any.whl`. Both native build entry points refused the Linux host at their platform guards. `python -m pip check` and `git diff --check b9e22d1 -- . ':!.harness'` passed. `pip-audit` was unavailable. `pip check` verifies dependency consistency.
- Read GitHub's run records. At `e263e88`, both package smoke tests passed, the Windows setup measured 51.0 MiB and the DMG 71.2 MiB, and both installer artifacts were listed. Downloaded and inspected the two screenshot artifacts from that run. Both show the built app displaying the sample PDF. The source CI for the same commit passed on Linux, Windows, and macOS arm64. [Package run](https://github.com/aeygenson/pdf-signer/actions/runs/46482225135) [Source CI run](https://github.com/aeygenson/pdf-signer/actions/runs/46482225782)

## Open verification

The newest runs visible during review were queued at the round-3 commit `ce7f6f2`. Native CI for the round-4 revision is unverified. The harness runs used a branch push, which skips the main-only workflow step. The credential-free CLI skip was verified by the local tests. The user's Finder and Explorer file association, browser-download Gatekeeper and SmartScreen, real mail compose, and interactive uninstall checks remain open.

Security comparison with the earlier handoffs found no unresolved high or critical issue.
