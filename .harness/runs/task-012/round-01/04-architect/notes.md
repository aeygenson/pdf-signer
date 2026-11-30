# Architect review, task-012 round 1

Verdict: approved. Next role: tester.

What I read: the design, `word_windows.py`, `word_macos.py`, `script_run.py`, `ci.yml` (macOS install step), and the `document.py` and `save.py` limit code. The new test files exist, and `tests/test_ci_workflow.py` covers the retry text. I only grepped the other modules and tests, and did not read them in full.

What matches the design:
- **Windows Word:** the link-risk guard runs before any process starts. The script is a constant passed through `-EncodedCommand`, and paths go in env values only. After cancel, time-out or failure the pid file is read, validated as digits, and `taskkill` is run.
- **macOS Word (follow-up 1):** a read-only probe runs first and anything unexpected makes Word unavailable. The cleanup runs in a `finally` after every outcome, including cancel and time-out. If the cleanup cannot be confirmed, the module sets `_unsafe` and Word stays disabled for the session.
- **Follow-up 3:** `reopen_limit_exceeded` and `WINDOWS_PDF_LIMIT` are exported from `document.py`. `save_pdf` refuses before writing.
- **Follow-up 4:** the macOS install step retries up to 4 times, runs `brew update` between attempts, waits 30, 60 and 90 s, prints the `::error::` text and uses a 15-minute timeout.
- **Follow-up 2:** `ZIP_PACKAGE_LIMIT` is in `zip_bounds.py` and used from `convert.py`, `convert_archive.py` and `word_guard.py`.
- Helper modules `detect.py`, `stale.py`, `mac_cleanup.py` and `pages_macos.py` exist, and `convert.py` references `remove_stale`.

I did not run the suite or the gate myself; the tester should.

Small notes, not issues:
- The macOS Word probe runs inside the conversion deadline, so up to about 5 s of the time-out is spent on it.
- Real Word and Pages runs stay unproven until the user's deferred live check in `docs/run-from-source.md`.
