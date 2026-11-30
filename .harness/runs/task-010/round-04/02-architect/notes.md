# Architect review, task-010 round 4 (scope: design steps 1-3)

Verdict: approved. I read the code and docs and did not run the test suite or the gate. The tester should run them.

Checked against docs/design/task-010.md section C and the scope change:
- `convert_types.py`: ConvertError, ConvertCancelled, ConverterUnavailable and the OfficeConverter protocol. `convert.py` re-exports the old names.
- `office/libreoffice.py` holds the LibreOffice converter. `converter_find.py` provides find_converters, find_converter, find_libreoffice and missing_converter_key, selected per OS with LibreOffice only.
- The `convert_to_pdf` chain: a shared deadline, the next converter on ConverterUnavailable, outdir cleared between tries, and the "convert.unavailable" and per-OS missing keys.
- Workspace removal retries 5 times.
- ru and en strings added. `convert_actions.py` uses the new lookup.
- Security fix 1: the Windows helper starts with CREATE_SUSPENDED, is assigned to the job object, then resumed (`runner.py:74`, `process_windows.py`).
- Security fix 2: `word_guard.py:127` bounds the central-directory walk before the entry limit.
- `run-from-source.md` marks CI results and screenshots as planned and pending.

Minor differences: the en text of `convert.unavailable` is shorter than the design's wording, and the missing-converter strings mention LibreOffice only, which fits this scope.

Not checked: I did not read the new tests in detail.

Out of scope and not judged: design steps 4-8.
