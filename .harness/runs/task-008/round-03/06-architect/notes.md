# Architect review, task-008 round 3

Verdict: approved, next tester.

## Read
- docs/design/task-008.md, Round 3 additions A, B and C.
- pdf_signer/core/convert.py, convert_archive.py and converter_find.py.
- The test names and the key parts of tests/test_convert_isolation.py, test_convert_archive.py and test_convert_libreoffice.py.

## Matches the design
- A (offline):
  - Native launchers get `unshare --net --map-root-user` after a cached probe (`network_namespace_launcher`).
  - Flatpak argv has `--unshare=network`.
  - Snap, or a failed probe, falls back to `links-disabled` and does not refuse.
  - The log line has only the extension and the mode.
  - The profile seeds `Writer/Content/Update` `Link=2`, `Field` and `Chart`.
  - The real-LibreOffice test with a local HTTP server runs in both modes.
- B (ZIP check): `is_writer_archive` decides by content, not suffix.
  - `mimetype` must be ODF text or an ODF text template.
  - `[Content_Types].xml` must name a Word main part that exists in the archive.
  - DTDs are rejected, the manifest size is capped, and a corrupt ZIP returns False, so `convert.failed` is raised before any process starts.
- C (macros): the profile seeds `DisableMacrosExecution=true` and `MacroSecurityLevel=3`.
  - There is no marker-file macro test. The design allows the fallback when an inert macro document cannot be built reliably: a profile-content check plus a check that the key exists in the installed LibreOffice schema (`main.xcd`). The schema test exists.
  - The developer's notes should state this reason explicitly.

## Small remarks, not blocking
- `except A, B:` without parentheses is valid on Python 3.14, which the project requires.
- The `noqa` comments and skips carry reasons. The skips apply only when the environment lacks a capability.

## Not run
I have no shell in this role, so I did not run pytest, ruff or mypy myself. The developer reports 410 passed and 2 skipped. The tester should rerun the full suite and the gate.
