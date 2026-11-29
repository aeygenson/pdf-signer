# Architect review, task-008 round 1

Read: design, convert.py, convert_actions.py, runner/process_group greps, open_pdf/save/title wiring, test skips and noqa lines.
Not run: tests or gate (no shell in this role); the developer's 388-pass claim is unverified by me — the tester should run it.

Result: approved. The code follows the design.
- The converter lookup is a separate function, the source is copied into the temp dir, and the argv is as designed.
- The process-group kill, the temp-dir cleanup and the PY-LOG-3 logging are as designed.
- The UI has a progress dialog with Cancel; the previous document is untouched on cancel or error.
- Save names use `edited=`; `source=path or converted_from` is passed to `write()`.
- The filter, drop, Recent and desktop MimeType changes are in.

The skips and noqa lines are justified:
- soffice-missing skip, Linux-only skip.
- noqa for N818 (the approved `ConvertCancelled` name), S603, TRY301 and LOG007.

Small differences, not blockers:
- `_matches_format` (convert.py) is an addition to the design: it rejects mislabeled files up front, as `convert.failed`.
- The `TreeResult` types live in `share/process_group.py` instead of runner.py.

For the tester: check that the macro-security key was verified (the developer says it was) and that no `~lock` file is left next to the source in the real LibreOffice tests.
