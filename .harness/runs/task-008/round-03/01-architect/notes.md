# Architect, round 3 (final review): needs_human

I read `convert.py` and the design (Risks, lines 213-222). I ran no tests. I rely on the round 2 tester's run (391 passed) and did not repeat it.

## Why I stop
The security findings are valid. I cannot send them back as `rejected`, because that verdict is not allowed for my role. Finding 1 also needs a design decision.

1. **Offline (high).** task.md says "headless, offline". My design only wrote "link updating is not explicitly tested" under Risks. That was a gap in the design, not only in the code. `run_tree` inherits the network. Nothing blocks a remote link or image fetch, which would show a contract author that it was opened.
2. **XLSX renamed to .docx converts (medium).** `_has_office_format` accepts any ZIP file (`convert.py:96`). This is a code defect against the design's scope, which excludes xlsx/pptx/ods.
3. **Macro level only checked as text (medium).** The profile sets `MacroSecurityLevel=3` (`convert.py:22`). Level 3 still allows trusted-location macros, and the test only checks the config text.

## Decisions for you (my recommendation is yes to each)
1. Enforce offline per launcher:
   - Native: wrap in `unshare --net --map-root-user` when it works, probed once. If it is not available, refuse to convert and show a translated message. Do not convert with network access.
   - Flatpak: add `--unshare=network`.
   - Snap: refuse, because it cannot be isolated. Detect only, as designed.
   - Also seed the profile to disable link updating: `Writer/Content/Update/Link=2` (never) plus `DisableMacrosExecution`.
   - Test with a fake converter that tries a socket and must fail, and with a real LibreOffice test that has an external image link.
2. ZIP content check: open the zip, read `[Content_Types].xml` or `mimetype`, and accept only Writer types (docx/dotx, odt/ott). Valid cross-suffix files keep working (an .odt saved as .docx, for example).
3. Set `DisableMacrosExecution=true` in the profile. Test with a document with an inert macro marker and check that the marker file is never written.

If you answer yes, I will add these three items to `docs/design/task-008.md`. The developer then fixes them in one more round (the design Steps are otherwise all done).
