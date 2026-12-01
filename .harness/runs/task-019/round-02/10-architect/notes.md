Architect review (round 2): approved, next tester.

Read: design, core/export/*, ui/export_actions.py, write_xlsx.py, verify.py, launcher hook, pins/constraints/THIRD_PARTY, acceptance row. I did not run the suite (the architect cannot run it).

Checked against the design:
- The module layout, interfaces (ExportFormat, ExportError, Guard, Extractor, stepper, write worker) and the translation keys exist.
- Every PyMuPDF call stays on the GUI thread, one page per tick. Only the pure-Python writers and the atomic write run on the worker.
- The source is the baked snapshot, and the export refuses a destination that is the source.
- xlsx cells are set to data_type "s".
- ODF writes `mimetype` first, stored.
- The pins match across pyproject.toml, both constraints files and THIRD_PARTY.md.
- All files are <= 300 lines (the largest is test_export_extract.py at 299).
- The acceptance row is added.

The harness flags (silenced checks) all have a stated reason: N818 for the approved ExportCancelled name, untyped openpyxl, deferred imports, LOG007 to keep tracebacks out of logs, and trusted XML in tests.

The launcher hook is 3 lines. It is gated on the env var PDF_SIGNER_EXPORT_SMOKE plus one argument, and it has no user-visible flag. That is within the "test-only hook" allowance.

For the tester:
- Confirm the full suite and the gate on Linux.
- Check the hostile, cancel and write-failure tests.
- The live check by the user stays open: open the four files in Word, Excel and LibreOffice.
