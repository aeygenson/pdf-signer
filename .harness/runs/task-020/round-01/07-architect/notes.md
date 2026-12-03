# Task 020 final review (architect)

Verdict: approved, handed to human for acceptance.

Read: docs/design/task-020.md, core/pagetext.py, the silenced-check lines in ui/, docs/acceptance.md rows.
Not run: tests/gate (no shell here); relied on the earlier steps' logs. CI and Package must be green on linux, windows and macos-arm before accepting.

- The code follows the design. `pagetext.py` matches the Interfaces (statuses, limits, `_FLAGS`, errors -> FAILED). acceptance.md has the two new rows.
- The three silenced checks are Qt override / signal noqa with reasons (N802, FBT001), not weakened checks.
- Security finding (medium, `pagetext.py:206`): `extractText()` runs before the MAX_CHARS check, so a dense page can stall hover once. The design already lists one uninterruptible MuPDF call as an accepted residual risk (like task 19). Results are cached, so it is not repeated on every mouse move. I do not count it as a design break. A possible later improvement is to extract off the GUI thread.

User should check (live): select text in a real PDF (Latin and Cyrillic, across lines/pages), Ctrl+C, paste into a text editor; double-click a word; Esc clears. Use "Select area" (Ctrl+Shift+C) around an unsaved signature and paste into an image editor (about 300 dpi). Text under a whiteout is not copied. Try on Windows and macOS, light and dark, and look at the CI screenshots.
