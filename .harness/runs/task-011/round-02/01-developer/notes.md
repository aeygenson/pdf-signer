# Task 011, round 2 developer

## Reviewed

- Read the task 10 and 11 designs, the human decision, the round 1 Security and Architect handoffs, and the relevant conversion code, regression tests, workflow, and Python guidelines. The two findings were first sent back at the end of round 1.
- Checked the flagged skips and suppressions in the existing task changes. The Linux offscreen smoke test is paired with required native capture in the Windows and macOS jobs. The screenshot script actively validates offscreen captures. The Qt override uses the Qt method name (PY-NAME-6), two screenshot imports wait until after profile isolation (PY-IMP-5), and subprocess suppressions cover fixed commands with separate arguments (PY-SEC-2). Round 2 added no skips or suppressions.

## Changed

- `pdf_signer/core/convert_archive.py:73` checks the bounded ZIP entry list before opening metadata. It allows stored and deflated entries and rejects encrypted entries and other compression methods. Previously an LZMA manifest could enter the decompressor despite the member read limit. Rejection uses the existing `convert.failed` path before launching a converter.
- `tests/test_convert_archive.py:34` covers both allowed methods and the rejection of LZMA metadata and a member with the encrypted flag set. Review the order of entry validation and metadata access.
- `docs/design.md:156` describes Linux isolation and the links-disabled profile with retained network access on Windows, macOS, and Linux without isolation. This reflects the approved Q2 residual risk.

## Verification

- Before the fix, `python -m pytest -q tests/test_convert_archive.py` reported 2 failed and 10 passed. Both new rejection cases were accepted. After the fix, all 12 passed. The documentation check reproduced the unconditional offline claim with a line-scoped `rg` search. The replacement was checked against `isolate_argv` and the Flatpak invocation.
- Targeted Open-with, shortcuts, app startup, ZIP bounds, archive, screenshot and workflow tests passed (37 passed).
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, and `mypy pdf_signer tests` passed. The formatter and mypy each checked 197 files. `python -m pip wheel --no-deps --no-build-isolation --wheel-dir <temporary-directory> .` built `pdf_signer-0.1.0-py3-none-any.whl`. `git diff --check` passed.
- The first full-suite run in the shared virtualenv gave 527 passed, 10 skipped and one screenshot subprocess import failure. The worktree was absent from the subprocess import path. The rerun with `PYTHONPATH="$PWD" PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra` gave 528 passed and 10 skipped in 137.19 seconds. It included real LibreOffice conversion, Linux offscreen capture, and all five gate checks. The ten skips covered eight native OS or desktop cases and two Linux network namespace tests whose capability probes failed.

## Pending external verification

- GitHub's four-runner matrix and its Windows/macOS native desktop tests and screenshot artifacts need orchestrator confirmation. The user's Linux live check also remains pending.

## Noticed, not touched

- Pre-existing trailing whitespace at `docs/design/task-011.md:193` appears in the diff against the round 1 baseline.
