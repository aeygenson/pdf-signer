# Final review, task-010 round 4 (Steps 1-3)

Read: design, harness facts, security handoff, convert_archive.py, word_guard.py, process_windows.py (suspended launch present).
Not run: tests (earlier steps report 485 green, gate clean); no CI or real Windows/macOS available.

Verdict: approved for Steps 1-3 and both scoped security fixes (job containment before run; bounded ZIP central directory in the Word guard).

Changed (docs only): docs/design/task-010.md lines ~118-126 and the kill table cell now describe suspended launch + job assignment before resume (security's low finding).

Not fixed, follow-up: security's medium finding. convert_archive.py:59 (the Linux/LibreOffice format sniff, task 8 code) opens ZipFile without bounding the central directory. It is pre-existing, outside the scoped fix (which covers the Word guard), and Linux behaviour must not change. Put it in the Word/Pages task or a small separate task.

Deferred: live checks on Windows/macOS and CI/screenshots (Steps 4-8) are out of scope. This round's result is judged on tests. Nothing more for the user to do now.
