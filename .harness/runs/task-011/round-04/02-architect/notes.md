# Architect review, round 4

Read: open_events.py, save_actions.py (document_operation), document.py (_open_windows_pdf), test_open_events.py.

- The file-open reentrancy fix is as designed: delivery is deferred while a document operation is on the UI stack, and requests are delivered in arrival order. The head request stays queued until delivery ends.
- The Windows PDF read is bounded to 128 MiB, requires a regular file, and detects size changes.
- Not run: tests and gate (no shell in this step). Native Windows/macOS CI results are still pending, as the developer noted.

Verdict: approved, next the tester.
