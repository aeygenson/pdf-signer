# Architect review, task 014 round 2

Read: macos.py share(), the round 2 developer notes, and the regression test name. I did not run the tests.
Result: each share-sheet choice now uses an opaque ID tied to the current discovery. A missing or stale choice returns the unavailable error, so a same-title extension cannot get the file. This matches the design's intent; it replaces the title-derived IDs in section 2, which the developer noted.
The Mac live check stays for the user.
