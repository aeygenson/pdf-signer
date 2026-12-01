PDF Signer, task 18 (plan item 13): polish, full acceptance run per design.md section 9 on all three systems.

Why: items 1-12 are merged (tasks 1-17). Item 13 is the polish pass before the next level (item 14). The user's Mac live check is planned around 2026-12-07; Windows live checks later. This task makes everything that a machine can check run on CI on linux, windows and macos-arm, and prepares a short checklist for what only a person can check.

Source of truth: docs/design.md section 9 (acceptance criteria 1-11) and section 10 item 13; docs/architecture.md; docs/python-guidelines.md; docs/install.md.

## Scope
1. Acceptance map: for each criterion 1-11 of section 9, name the automated tests that prove it (existing or new), on which systems they run, and what is left for a person. Put it in docs/acceptance.md (<= 200 lines). Where a criterion has no automated end-to-end test, add one (for example: 100+ page PDF opens and scrolls within a time budget measured generously; form fill round trip read back by PyMuPDF; Latin and Cyrillic text, date, check mark, signatures and initials of two people placed and read back at the same position and size; typed and scan-cut signatures survive restart with no white box in the saved PDF; rotated page placement; rotate/delete saved; ru/en and light/dark switch without restart with no untranslated strings; date format; Save As leaves the original unchanged and a failed Save leaves the file intact; .docx/.odt with Cyrillic open, sign, save to <name>_signed.pdf; installed app: menu/"Open with" entries per system, checked where CI can check them).
2. The tests run on CI on linux, windows and macos-arm (CI workflow) and the installed-app checks in the Package workflow (windows, macos-arm), with no new workflow and no new runner. Linux install.sh check runs where CI can run it.
3. Fix real bugs the acceptance tests find (smallest change; report each).
4. Small leftovers from earlier reviews (low severity), fix if small: the POSIX-only skip in tests/test_library_private_group.py happens before setup; the validator mapping in pdf_signer/settings.py becomes read-only; bring `bake` orchestration closer to ~40 lines if it is safe (security reviews); docs/design/task-017.md trimmed to <= 200 lines; the page_links.py docstring at line ~45; a test for the xdg-email share hook if missing.
5. Live checklist for the user: docs/acceptance.md ends with a short list per system (Windows, macOS, Linux) of what a person must check by hand (visual result in another viewer such as Firefox/Okular/Preview/Acrobat, scrolling feel, "Open with", first start with Gatekeeper/SmartScreen, Apple Mail share), each one line with the expected result.

## Orchestrator constraints
- The architect writes a short task design (docs/design/task-018.md, <= 200 lines); the orchestrator approves it, or asks the user if it needs a product decision or a dependency.
- ONE developer round for the work; remaining rounds are for review and real CI fixes, which the orchestrator runs by pushing the task branch (CI and Package on linux, windows, macos-arm).
- At the end the architect hands the result to the human for acceptance (do not finish the task directly): the orchestrator accepts only after CI and Package are green on all three systems.
- No behaviour change except real bug fixes. No new dependencies. No workflow changes unless a test cannot run otherwise (then ask first).

## Rules
- Files <= 300 lines, strings ru and en, gate clean. Test node IDs <= 200 characters.
- Timing tests use generous budgets so slow CI runners do not flake; they measure, not guess.
- The installed (PyInstaller) app keeps working: the built-app smoke tests stay green.
- User rule: whiteout is a visual cover, not redaction. Rare races caused by the user's own action in a split second are documented as residual risks.

## Acceptance
- docs/acceptance.md maps all 11 criteria to tests or to the live checklist.
- Full suite and gate green locally on Linux; CI and Package green on linux, windows and macos-arm.
