# Architect, round 2 (after security rejection)

I checked the three security issues against `pdf_signer/library/migrate.py` (`_publish` at 84-96, `_move_to_backup` at 116-143). Each one is a real gap in the code and in my design. I did not run the code or the tests. I changed only `docs/design/task-016.md`, which is exactly 300 lines.

## Why needs_human
My role may not send work back to the developer, and the task cannot be accepted with a critical data-loss issue open. The fixes below change code and also add a Windows ACL behaviour, so I need your OK. Answer "yes" to accept all three.

## Design amendments (recommended)
1. **Critical, publish fallback (step 6).** When `os.link` is unsupported, `_publish` does a check-then-replace, which can overwrite a database that another process has already published and committed to. The new design takes an exclusive lock file `library.sqlite3.publish.lock` (`O_EXCL`, pid inside, stale if the pid is dead). It re-checks that the target is absent under the lock, then does `os.replace`. If the lock stays busy it fails safely and the legacy files remain in use. A paused holder keeps the lock, so no other process can publish or write before it finishes.
2. **High, Windows export ACL.** The export destination can be outside the profile, and Windows has no mode bits. The design now creates the empty temp file first and runs `icacls /inheritance:r /grant:r <user>:F` on it, before any bytes are written. `os.replace` keeps that ACL. If this fails on an ACL-capable volume (checked with `GetVolumeInformationW` and `FILE_PERSISTENT_ACLS`), the export aborts with an error. On FAT/exFAT it proceeds with the existing UI warning. No new dependency.
3. **Medium, stale `.pending` reservation (step 7).** A reservation whose owner is gone is deleted and its slot reused. The owner pid is stored inside the file; a dead pid, or a file older than 1 hour, counts as gone. A stop between reservation and rename then leaves no `.pending` marker and no extra `.1` suffix.

I added the matching tests to the Tests section and a step 6 to the Steps for the developer round.

## Still needs a real run
The Windows ACL test runs on CI only. Neither the tests nor the gate were run in this step.
