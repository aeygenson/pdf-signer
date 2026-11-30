PDF Signer, task 11 (part 10a-5 of the Windows/macOS work): "Open with", shortcuts, and CI on three systems with window screenshots.

Why: the user has no Windows machine or Mac. GitHub's virtual Windows and macOS machines are the only real-OS check, so CI comes first, before the Word/Pages and share parts (user decision 2026-11-30: "Yes, CI first").

Source of truth: docs/design/task-010.md (approved by the user, all decisions accepted). This task implements ONLY its Steps 7 and 8:
- section E "Open with, shortcuts" (create_window, ui/open_events.py FileOpenFilter installed before the window is ready, ui/shortcuts.py sequences(), the one-line MainWindow._action change);
- section G "CI" (.github/workflows/ci.yml, tests/ci_screenshots.py, docs) and section H (real-OS tests marked real_desktop / windows_only / macos_only), with Tests 9 and 10 from the Tests section;
- "What CI proves and what it does not": update it for what exists after this task.
Also docs/design.md 3.8/3.9, 8a; docs/architecture.md; docs/python-guidelines.md (gate stays clean). docs/design.md section 10 item 10 shows the split. Steps 1-3 are merged (task 10). Steps 4-6 (Word/Pages, Windows share, macOS share) are later tasks: do not start them. Build on the merged code and do not restructure it.

## Small follow-ups from task 10's Security review (include them)
- LibreOffice ZIP preflight: bound the ZIP central directory/size in core/convert_archive.py the same way word_guard.py now does, with a test.
- Update the out-of-date comment/doc about the runner (suspended launch + job containment on Windows).

## CI details (user wishes and orchestrator constraints)
- Runners: ubuntu-24.04, windows-2025, macos-15, macos-15-intel (the orchestrator checked these labels exist). Python 3.14. LibreOffice installed on every runner (apt / choco / brew) and its presence checked (PDF_SIGNER_REQUIRE_LIBREOFFICE=1), so the real conversion test runs on all three systems.
- Full pytest suite plus the ruff/mypy gate on every runner. Then, on Windows and macOS, the real_desktop tests and the screenshots on the runner's real desktop session (not offscreen): the main window with a sample PDF in light and dark theme, the toolbar, and one open menu. Upload them as workflow artifacts. A screenshot that fails must fail the job.
- Triggers: pull_request, push to main, AND push to branches matching harness/** so the orchestrator can push the task branch mid-run and see real CI results before the PR exists. Also workflow_dispatch.
- Only first-party actions (checkout, setup-python, upload-artifact), pinned; no secrets; permissions: contents: read; nothing is published.
- The harness agents cannot see CI. The orchestrator will push the task branch and report CI results (logs, failing jobs) back to the developer. Design the workflow so a failure names the exact step and test.

## Rules
- OS-specific code only where docs/architecture.md allows it. Linux behaviour must not change except the new Open-with event handling, which must also work on Linux (no-op where there is no such event).
- Files <= 300 lines, strings ru and en, gate clean. No new runtime dependency.
- User rule: whiteout is a visual cover, not redaction; do not reopen redaction topics. Do fix real issues (injection, overwriting the source, secrets in logs, running macros/JS).

## Acceptance
- Tests: Tests 9 and 10 from the design; the ZIP preflight bound; the full suite and the gate green locally on Linux.
- CI green on all four runners, with screenshot artifacts from Windows and macOS (light and dark). The orchestrator checks this on GitHub and shows the screenshots to the user. No live check on Windows/Mac by the user (no machines yet); the deferred steps stay in docs/run-from-source.md.
- On Linux a quick live check by the user: the program still opens a PDF and a .docx as before, and the shortcuts work as before.
