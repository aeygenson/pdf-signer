# Task 019 round 4 developer handoff

## Read

- The approved task design, product spec and privacy rules, architecture, acceptance and Python guidelines. Reviewed the earlier handoffs and the round 4 security finding and human decision.
- Traced the document export writer, shared atomic staging, Windows ACL helpers and permission tests.

## Changed

- The overwrite defect came from selecting private staging solely by source encryption. An ordinary export could replace a restricted Windows destination with a file inheriting broader permissions from the folder.
- `core/export/writer.py` opts document export into DACL preservation. `core/fsutil.py` selects it when a Windows destination already exists. `core/windows_export.py` supplies its descriptor when creating the empty stage and compares the stage's access entries and inheritance protection before allowing any export bytes to be written. ACL failures surface through the existing bilingual export write error.
- `tests/test_export_security.py` extends the native Windows shared-directory regression with an overwrite from a real unencrypted PDF and compares the ACL and output bytes. Two portable cases inject a staging permission failure for ordinary and private exports and check that the original is intact and no stage remains.
- The deferred CRT import has an inline PY-IMP-5 suppression because the module is Windows-only. The late-destination test is skipped outside Windows because it exercises Windows rename semantics. The existing ACL integration test runs on Windows only. No stubs.

## Design conflicts settled

- The human approval supersedes the original design's shared-writer restriction for document export. PDF Save and library export keep their existing call paths.
- A Windows destination that appears during staging for a new export causes the final rename to fail. This avoids replacing a file whose DACL was never checked. Non-regular and reparse-point targets are refused because the selected entry and the object whose DACL is read can differ. Both cases have regression tests.

## Review focus

- Check the native owner-only regression and the existing atomic write and verification failure tests on Windows. The implementation compares the DACL entries and protection flag and ignores automatic inheritance bookkeeping flags. It refuses the overwrite if the resulting stage DACL differs.
- A concurrent external change to an existing destination between the DACL read and replacement can make the captured DACL stale.

## Ran on Linux

- Before the fix, the two injected ACL failure cases both failed because the old path overwrote the destination. Both pass with the fix.
- `CI=true PDF_SIGNER_REQUIRE_LIBREOFFICE=1 QT_QPA_PLATFORM=offscreen python -m pytest -q -ra --tb=short -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true` passed 1,013 tests with 21 skips in 215.23 seconds. Skips covered native platform tests, the opt-in desktop check and unavailable network namespace probes.
- `python -m pytest -q -ra tests/test_code_quality.py tests/test_export_security.py tests/test_library_export_permissions.py` passed 15 tests with four Windows-only skips. The first gate run exposed missing platform guards for the Windows-only ctypes APIs. The rerun passed all three mypy platform views.
- `python -m ruff check pdf_signer tests packaging`, `python -m ruff format --check pdf_signer tests packaging`, `python -m mypy pdf_signer tests` and `git diff --check` passed.
- Built with the project's PyInstaller `freezer_args`. The 343,601,827-byte Linux bundle passed resource validation and the frozen DOCX and XLSX smoke with `PYTHONPATH` unset for the app.
- The offscreen screenshot script rendered both export-dialog themes. CI screenshot artifacts are pending.

## Pending acceptance

- Native Windows ACL and rename tests, the three CI jobs, Windows and macOS arm64 Package, and human acceptance remain with the orchestrator. Linux uses source installation in CI.

## Noticed, not touched

No additional out-of-scope findings.
