# Final review, task-008 round 3 (architect)

Verdict: approved, next human (the live check is still needed).

Read: docs/design/task-008.md, pdf_signer/core/convert.py (copy, format check, output check), the security handoff.
Not run: tests (the tester's round 3 log shows 410 passed, 2 skipped with reasons). I changed no files except these notes.

Security's two medium findings are narrow hardening beyond the approved design, not gaps in it. I accepted both as known residual risks:
- A legacy OLE file such as an Excel .xls renamed to .doc converts. The design checks content only for ZIP formats (.docx/.odt). The user opens the file themselves, and it runs in an isolated, offline, macro-free profile. The result is only a PDF of the cell text. Candidate for a later task.
- `_copy_source` uses `stat()` and then `copyfile`. This is a race that needs a local actor with write access to the source directory, who could swap in a FIFO. The Cancel path still kills the process. Candidate for a later task: open with O_NONBLOCK and fstat.

Isolation (offline), ZIP content check, macro settings, the separate temp profile, argv-only calls and the PDF output check are built as designed.

## Please check (live, KDE/Wayland)
1. File → Open and drag-and-drop a real Cyrillic .docx. It should open as an unsaved PDF.
2. Sign it. Save should offer `<name>_signed.pdf` next to the source and never the .docx path. Check the result in Okular.
3. With LibreOffice already open on another file, open a .docx. Both should work.
4. Start converting a large document and press Cancel. `pgrep -a soffice` should show nothing of ours.
5. Check that no `.~lock` file is left next to the source.
6. With LibreOffice uninstalled or hidden from PATH, opening a .docx should show the "Install LibreOffice: sudo apt install libreoffice-writer" message.
