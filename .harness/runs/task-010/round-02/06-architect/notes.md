# Architect review, task-010 round 2 (developer: Word guard + runner)

Read: docs/design/task-010.md (sections B, C "Link-update guard", Steps), `office/word_guard.py`, `share/process_windows.py`, `share/runner.py`, test names in `tests/test_share_runner.py` and `tests/test_word_guard.py`.

Matches the design:
- `word_link_risk(path) -> bool`: the design's pure function. Unknown, corrupt or oversized packages count as a risk. Non-OOXML suffixes (`.doc`, `.rtf`) are refused. The zip is read in memory with size and entry limits. Any field element, external non-hyperlink relationship, linked OLE object or DTD is refused. This is stricter than the design (any field is refused, not only LINK/INCLUDE*), which is safe.
- Runner: `run_tree` has `capture` with a 64 KiB limit and `TreeResult.output`. On Windows it uses a job object (kill-on-close) with `taskkill /T /F` as a fallback, all argv lists with `shell=False`. `launch` has `ignore_exit_code` and the detach flags. `run` uses `CREATE_NO_WINDOW`. POSIX behaviour is unchanged. The kernel calls are behind a `JobApi` protocol, so Linux tests can use a fake.
- Tests exist for the guard (6 test functions) and for the runner (fake kernel, taskkill fallback, capture, ignore_exit_code).
- Nothing from Out of scope or Ask first was done. No new dependency.

Not run: I have no shell, so I did not run pytest or the gate myself. I am relying on the developer's report. The tester should run both.

Small notes (no change needed):
- `except OSError, ValueError:` is the Python 3.14 syntax, which is fine for this project.
- The `noqa` comments each carry a PY rule reason. The skips in `test_share_runner.py` are platform marks.
- `word_guard` is not yet wired into the Word converters. That belongs to Step 4, which comes later.
