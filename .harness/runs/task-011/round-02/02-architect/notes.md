# Architect review, task-011 round 2

Read: `pdf_signer/core/convert_archive.py`, `tests/test_convert_archive.py` (grep), `docs/design.md` 3.8, my round 1 notes. I ran no tests.

Verdict: approved.

- Medium finding fixed: `convert_archive.py:73-78` rejects encrypted entries and any method other than STORED or DEFLATED. This is the same rule as `word_guard.py`. `tests/test_convert_archive.py` now has an LZMA rejection test (line 45) and an encrypted-entry test (line 50).
- Low finding fixed: `docs/design.md` 3.8 now says when Linux network isolation applies (Flatpak or an available network namespace). Otherwise only the profile settings that disable link updates apply, and the network stays reachable. It names the accepted risk Q2 in task-010.
- The ZIP bound is documented in 3.8: 64 MiB, 2048 entries, 2 MiB central directory.

Not checked here: the full suite, the gate and the CI runs. The developer says Linux ran green; the tester and security have already looked at the rest.

For the user after the final review: on Linux, open a PDF and a .docx and check that the shortcuts work as before. CI results on the four runners and the Windows/macOS screenshots come from the orchestrator.
