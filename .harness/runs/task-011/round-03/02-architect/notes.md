# Architect review, task-011 round 3

Read: round 2 human findings, developer round 3 notes, .github/workflows/ci.yml, pdf_signer/core/document.py. I did not re-run the tests; I relied on the developer's log (529 passed, 10 skipped on Linux).

All six findings from the human rejection are addressed in the code:
1. The build backend is installed from `build-system.requires` before the suite.
2. The screenshot subprocess now gets the checkout as cwd and import path.
3. The xdg-email share tests are Linux-only.
4. The Windows hang is fixed by reading the PDF into memory on Windows only (`document.py:63`), so Linux is unchanged. The full-suite step now uses `-v -ra`, a 180 s watchdog, and a 20 min step timeout.
5. The macOS cask install retries once after `brew update` and then fails with a clear message.
6. The setup-python and upload-artifact pins are updated.

Only first-party pinned actions, `permissions: contents: read`, and the triggers match the design.

Notes:
- The Windows in-memory read (`document.py:63`) is a small OS-specific spot in core. It is justified, but it should be listed in docs/architecture.md if it is not already.
- The Windows fix cannot be proven on Linux, so a green four-runner CI is still needed.

Pending for the user or orchestrator: push the branch and check that CI is green on all four runners, with light and dark screenshot artifacts from Windows and macOS. On Linux, quickly check that a PDF and a .docx still open and that the shortcuts work.
