# Task 003 round 3 developer

**Read.** The human handoff and notes, the task design and relevant architecture sections, the round 2 storage handoffs, and the storage, settings and signature UI code and tests.

**Cause and fix.** The ancestor check treated every group-writable directory as shared. The common POSIX 775 private-group layout therefore opened an existing library as an empty, read-only library. The shared settings and library check now verifies the primary group, matching account and group names, and absence of other listed members and primary accounts. Both ancestors retain their modes. Shared groups, symlinks and foreign ownership still fail the appropriate checks, and the system-owned sticky-directory exception is retained. The library reports open failures in English and Russian in the status bar, Signature menu and Manage dialog.

**Files changed.** `core/fsutil.py`, `library/store.py`, `ui/signature_menu.py`, `ui/library_dialog.py`, both translation tables, and `docs/architecture.md`. Added `tests/test_library_private_group.py`.

**Verification.** The initial `python -m pytest -q tests/test_library_private_group.py` reproduced three failures before the fix. Focused storage, UI and open-document cutout checks passed (28 tests). Final `QT_QPA_PLATFORM=offscreen /tmp/pdf-task003-heif/bin/python -m pytest -q` passed all 233 tests, including the added case with another primary account. The offline wheel build with `python -m pip wheel --no-build-isolation --no-deps --no-index` succeeded. `git diff --check` passed. The project specifies no mandatory formatter or linter.

**For the tester.** Check the private group and warning on the installed app with the user's existing library. The automated checks use a temporary library and simulated group records. The user's CV and form check in Okular and Firefox was outside this run.

**Noticed, not touched.** The round 2 review already recorded the settings leaf read at `pdf_signer/settings.py:57` as a separate follow-up. This fix covers the shared ancestor check.
