# task-008 — design (architect, round 1)

Design: `docs/design/task-008.md`. I changed only that file. I ran no code or tests; this step is design only.

Main decisions:
1. **Copy-in.** The source is copied to a temp dir and the copy is converted, so LibreOffice's `.~lock` file never appears next to the source and the source stays byte-identical. The copy keeps the original file name, so spaces, Cyrillic and quotes are real argv cases.
2. **Process tree kill.** `runner.run` cannot cancel or kill a tree, so I add `run_tree` to `core/share/runner.py` (existing functions untouched). The process gets its own session and is killed with `killpg` on timeout, cancel and at the end. The converter lookup is one function (`find_converter`), so Windows and macOS plug in during task 9.
3. **Unsaved result.** The PDF is converted to bytes and opened with `path = None`. A new `converted_from` gives the title and the save name (`<name>.pdf`, or `<name>_signed.pdf` after edits). `open_pdf` stays the single entry point for dialog, drop, argv and Recent. The UI is a modal progress dialog with Cancel and a thread-pool worker, in new files because `main_window.py` is at 289 lines.

Things to know:
- Snap and flatpak LibreOffice are detected and tried but cannot be verified here; native `/usr/bin/soffice` is the tested path.
- I include a small `MimeType=` addition in `packaging/pdf-signer.desktop.in` so "Open with" lists the app for `.docx` etc. (listed under Ask first). Tell me if you do not want it.
- Macro safety is done by seeding the temporary profile with the highest macro security level. The developer must verify the exact key on LibreOffice 26.2.

Open: the user's live check on KDE/Wayland (see Tests) happens after the final review.
