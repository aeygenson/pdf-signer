Final review, round 3: rejected.

The design (docs/design/task-010.md, Steps 1-8) is only partly built. I checked the tree, not only the handoffs.

Done:
- Step 1: platform.py, paths.py per OS, and test marks.
- Step 2: Windows runner (job object).
- Part of step 4: office/word_guard.py, including the altChunk fix.

Missing:
- Step 3: converter refactor, a per-OS converter_find, and convert(src, outdir, cancel).
- Step 4: word_windows, word_macos and pages_macos.
- Steps 5 and 6: the Windows and macOS share backends.
- Step 7: open-file event and shortcuts.
- Step 8: .github/workflows/ci.yml and the screenshot script. The .github folder does not exist.
- Without these, the user gets no Word, Pages or LibreOffice conversion on Windows or macOS, no share, no CI, and no Dock open-file handling.

Open security findings, to fix in the next developer rounds:
- runner.py:98: the Windows job is assigned after launch. If the wrapper exits early and containment fails, taskkill is never called. Contain before running the helper, and test it.
- word_guard.py:127: ZipFile reads the whole central directory before the entry limit is checked. Bound it first.
- design, macOS Word: Cancel or time-out kills osascript and skips the restore of automation security. Make the restore survive Cancel and time-out, or make the backend unavailable.
- docs/run-from-source.md:68: it describes CI results and screenshots as existing. Mark them as planned until a run produces them.

Not run by me: tests (the final review reads the code only).

Next: developer continues with step 3 onward, one step per round.
