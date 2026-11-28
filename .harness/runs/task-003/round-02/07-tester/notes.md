# Tester, round 2 (HEIC/HEIF/AVIF import)
Read: scan_source.py, pyproject.toml, THIRD_PARTY.md, tests/test_scan_heif.py.
Ran: full suite with offscreen Qt using the main repo venv (imports the worktree code): 204 passed, 0 skipped (-rs shows none), so the skip calls in test_scan_heif.py are guarded fixtures and did not trigger here.
Added tests/test_tester_heif_extra.py (5 tests, pass): truncated HEIC and AVIF give ScanError, HEIC with alpha is flattened on white, PNG named .heic gives a clean result or error, missing .avif gives "unreadable".
Not done: mutation checks in a temp copy (skipped for time). The Pillow and pillow-heif dependencies were an explicit user decision (human step, round 2), pinned, licences listed.
Open: nothing found. Live check with a real phone HEIC photo stays with the user.
