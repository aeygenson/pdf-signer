# Architect review, round 3

Read: docs/design/task-012.md, word_windows.py, share/runner.py, tests/test_office_boundary.py.

- The Windows Word converter now raises ConverterUnavailable (fallback to LibreOffice) only for a verified PowerShell startup denial. That means Popen failing with winerror 5, 577 or 1260 (TreeOutcome.START_DENIED), or a native denial exit code with empty stdout. This matches the design (lines 40 and 144).
- A non-zero exit with other codes, or any output that includes the marker line, stays a failure with no fallback. The test is parametrized across five cases, including the negatives.
- The runner honours Cancel and time-out before reporting START_DENIED.
- The "check silenced" flag on runner.py is the existing `noqa: S603` with a PY-SEC-2 reason. The same pattern is used at lines 160 and 190. No weakening.

Not run: tests or the gate (review only). The real Word and Pages runs stay unproven until the user's deferred live check.
