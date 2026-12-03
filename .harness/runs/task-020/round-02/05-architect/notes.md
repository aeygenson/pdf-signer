# Architect final review, task-020 round 2

Read: design, text_selection.py cache code (LRU of 8, cleared on forget/invalidate/close, kept on selection clear, as designed), harness facts, tester and security handoffs. I did not run the tests myself; I rely on the security step's report (suite, gate, frozen smoke green on Linux).

Result: the work matches the design. Round 2 fixed the cache so it survives presses. The remaining risk (a native MuPDF extraction on a very dense page can stall the GUI briefly) is the residual risk the design already accepts.

Sent to human for acceptance. The orchestrator should push the branch and confirm CI and Package are green on linux, windows and macos-arm. The user should check live:
1. Open a real PDF, drag over text across lines, press Ctrl+C (Cmd+C on macOS) and paste into a text editor. Check that the lines and Cyrillic text are intact.
2. Double-click a word. Check that Esc and clicking elsewhere clear the selection.
3. Add a signature, then use "Select area" (Ctrl+Shift+C) and paste into an image editor. Check that the unsaved signature is visible and the image is sharp (about 300 dpi).
4. Cover text with a whiteout and check that it is not copied.
5. Check the CI screenshots (light and dark) of the text selection and the area tool.
