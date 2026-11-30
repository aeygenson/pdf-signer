# Security review, round 3

Approved the current increment under the security verdict rule. The findings below are medium or low. Task 10a is still in progress.

## Reviewed

- Compared the task's design, code, and tests with pre-task commit `217d245`. Read the round 1 security and round 2 tester handoffs and the recorded user decisions. The round 3 Word guard now refuses both forms of alternate-content import reported in round 2. Office automation is still planned, so this round provides evidence about the guard alone.
- Checked document and ZIP input, private storage and temporary files, subprocess arguments and cleanup, logging, and dependency changes. The changed subprocess sites use argv lists and `shell=False`. The taskkill path comes from the Windows system directory. The changed diagnostics carry fixed outcomes, and I found no new credentials or path/content logging. The dependency manifest and lockfile set are unchanged.
- Reviewed the four new or relocated suppressions. The registry import is Windows-only (PY-IMP-5), Expat requires the positional flag (PY-DEF-3), and the two subprocess suppressions cover the fixed taskkill invocation and the shell-free runner boundary (PY-SEC-2). Each has a same-line reason. The quality gate adds mypy checks for all three platform views.
- The skips cover platform APIs or fixtures such as POSIX permissions, accounts, FIFOs, symlink creation, executable scripts and signals, and native desktop availability. LibreOffice absence has a reason and can fail the future CI job when required. The current Windows storage round-trip does not exercise the junction boundary. The planned native junction test must protect a sentinel outside private storage.

## Findings

- **Medium** · `pdf_signer/core/share/runner.py:98` (PY-SEC-2, PY-ERR-3). Job assignment failure plus an already-exited wrapper skips the fallback and reports success. I verified that branch with a fake kernel and process. A fast launcher can leave its child running against the conversion workspace. Establish containment before the helper runs, and cover early wrapper exit under forced assignment failure.
- **Medium** · `pdf_signer/core/office/word_guard.py:127` (PY-ERR-4, PY-SEC-2). Python constructs ZIP member metadata before the guard enforces its entry limit. A document sender can induce a large allocation with an archive under the byte cap. Check entry count and central-directory size while reading bounded metadata, before letting ZipFile allocate its member list.
- **Medium** · `docs/design/task-010.md:262` (design 3.8, PY-ERR-3). On Cancel or timeout, killing osascript bypasses its handler that restores the previous shared Word automation security setting. The separately planned cleanup only closes the document or quits a new instance. Preserve restoration across cancellation and timeout, or treat Word as unavailable when the shared setting cannot be preserved.
- **Low** · `docs/run-from-source.md:68`. The guide describes the planned CI evidence and screenshot artifacts in the present tense. Mark them as planned until a run produces those results.

## Verification

- Ran `QT_QPA_PLATFORM=offscreen python -m pytest -q -p no:cacheprovider` with the existing Python 3.14 environment. **474 passed, 2 skipped** in 110.15 s, including the platform-view type checks and Word guard regressions.
- Ran `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, and `mypy pdf_signer tests`. All passed for 176 source files.
- Built the wheel with `python -m pip wheel --no-deps --no-build-isolation --no-cache-dir` from a Git archive in /tmp. The task diff passes `git diff --check`.
- `pip-audit` is unavailable locally. Windows and macOS APIs, actual Office apps, CI, and screenshots remain unverified in this Linux sandbox. The workflow and later platform integrations are still pending.
- Only these two harness reports were written in the workspace. No project code, tests, or docs changed.
