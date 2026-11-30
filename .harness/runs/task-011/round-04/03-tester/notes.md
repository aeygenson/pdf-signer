Tester round 4.
Ran: full suite on Linux (offscreen, includes the ruff/mypy gate test): 531 passed, 10 skipped (the skips are the Windows/macOS-only tests).
Read: open_events.py deferral and the new test test_file_open_waits_for_save_confirmation.
Mutation, run in a temp copy: I replaced the document_operation_active check with `if False`. The new test fails, so it does guard the deferral.
Not run: CI on Windows/macOS (not visible to me).
