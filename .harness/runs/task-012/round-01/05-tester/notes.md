# Tester notes, task-012 round 1

Read: design task-012, the converters, mac cleanup, script_run, convert copy, save and document code, and the existing tests.
Ran: full suite with the repo venv, 605 passed and 10 skipped, matching the developer. I did not check the Linux skips.
New test: tests/test_office_boundary.py, a ZIP copy of exactly the limit is allowed and limit+1 is refused. It passed, along with test_code_quality (ruff and mypy).
Mutations on a git-archive copy outside the project (deleted afterwards):
- `>` to `>=` on the Windows reopen limit: caught.
- `_unsafe.set()` removed: caught.
- cleanup retry reduced to 1: caught.
- Word guard disabled on Windows: caught.
- taskkill no longer runs on TIMEOUT: caught.
- `>` to `>=` on the ZIP copy limit: NOT caught by the existing tests; the new boundary test closes that gap.
Not testable: real Word/Pages runs, Automation permission, the group container, taskkill of a real instance, and CI (macOS cask retry, Windows and macOS runners). The deferred live checks remain.
Open: none from me.
