# Architect, round 3: design updated

I added "Round 3 additions" (A, B and C), changed the Risks and added Step 6 in `docs/design/task-008.md`. I changed no code and ran no tests.

- **A. Offline:** native LibreOffice runs under `unshare --net --map-root-user` when a cached one-time probe works. Flatpak gets `--unshare=network`. Snap or a failed probe still converts, in `links-disabled` mode. The log has only the mode. The profile always disables link updating; the developer verifies the related keys on 26.2 and lists them. Tests: socket fake, fallback choice, flatpak argv, and a real test with an external image link against a local server that must see no request.
- **B. ZIP check:** accept only Writer content types (`[Content_Types].xml` docx/dotx, `mimetype` odt/ott). An xlsx renamed to .docx gives `convert.failed`.
- **C. Macros:** `DisableMacrosExecution=true` in the profile, plus a marker-file test.

The harness only lets me hand the work back through `needs_human`. Please confirm with "yes, to the developer" so the developer starts the one more round. This is not a new question.
