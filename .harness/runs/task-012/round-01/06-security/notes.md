# Security review for task-012, round 1

## Read

Reviewed the project diff from `eaefa85`, task-010 Step 4 and its accepted risks, the task-012 design, the architecture and Python guidelines, and the touched process, conversion, archive and save code and tests. The round-1 handoffs show no earlier security rejection for this task.

Checked document paths and archive input, subprocess invocation and cancellation, process and document ownership, temporary workspace permissions and stale cleanup, source protection, the Save/reopen limit, localized errors and helper logs, dependencies and lock files, analyser suppressions, and the Homebrew retry. Script text is constant and the path tests cover punctuation and Cyrillic. The diff adds no dependencies, lock changes, secrets, or analyser suppressions. The Homebrew step still requires LibreOffice.

## Changed

Wrote only these inbox notes and the security handoff. The wheel was built from a tracked-source export in `/tmp`.

## Ran

- `python -m pytest -p no:cacheprovider -q -ra` with the repo venv and `QT_QPA_PLATFORM=offscreen` passed with 606 passed and 10 skipped. Two skips were Linux network namespace probes. The other eight require a native desktop, macOS, or Windows. The first run had two Ruff gate failures from my invalid `RUFF_NO_CACHE=1` setting. The successful rerun used `RUFF_NO_CACHE=true`.
- The focused converter, guard, boundary and real LibreOffice `.docx` checks passed with 96 passed.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, `mypy pdf_signer tests` and `git diff --check eaefa85 -- .github docs pdf_signer tests` passed.
- `python -m pip wheel --no-build-isolation --no-deps` built the wheel from the source export.
- A harmless prefixed Writer archive under a `.doc` suffix was recognized at the standard limit. With the limit lowered to 32 bytes for the check, the source copy wrote 171 bytes and the private-copy archive check subsequently rejected it.

## Not run

GitHub runner jobs are the orchestrator's check. Live Word and Pages automation and Windows process termination require the deferred real-OS checks. The macOS checksum retry was checked through its committed workflow and test. `pip-audit` was absent from PATH and the repo venv.

## Open

Rejected and returned to the developer. Separate PDF Signer processes can interleave the macOS Word security check and restore, leaving a document open with macros permitted. The handoff also records the macOS app identity gap, the prefixed ZIP copy limit gap, and stale Windows PID termination.
