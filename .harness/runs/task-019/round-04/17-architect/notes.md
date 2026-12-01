# Final review, task-019 round 4

Read the design and the earlier handoffs. Per the user's decision (2026-12-01) I added the Windows-permissions race as an accepted residual risk: one entry in Risks in docs/design/task-019.md, and one in Residual risks in docs/acceptance.md. I changed no code and ran no tests.

The earlier steps (architect, tester, security) approved the result, and security's only finding was this accepted risk. I did not re-run the suite. Linux tests were reported passing by the tester, and the Windows DACL path was unverified locally.

For the user's acceptance:
- The orchestrator should run CI and Package on linux, windows and macos-arm. They must all be green, including the built-app smoke tests and the export-dialog screenshots (light and dark).
- Then run the live check from docs/acceptance.md. Export an edited text PDF (with signature and typed text) to .docx, .xlsx, .odt and .ods. Open the results in Word, Excel and LibreOffice, and import them in Google Docs and Sheets. Check the approximate layout and the table cells.
