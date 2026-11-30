Round 3 architect review: approved.

Read: tests/test_share_macos.py. Round 3 changed only this file. The routing test that writes a real file (line 264) now drops the `"` character on Windows, which can't be in a filename. It is parametrised, so both cases are covered. The other Cocoa tests never create the file, so they are unaffected. No code or design change.

Not run: tests or CI. The tester and CI will verify.

Still open: the Mac live check by the user (about 2026-12-07).
