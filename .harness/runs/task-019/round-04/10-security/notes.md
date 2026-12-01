# Task 019 round 4 security review

## Reviewed

- Reviewed the project diff from `2b1781c`, the product spec and task design, and the existing Save and Windows staging helpers. Followed the untrusted PDF through preflight, bake, extraction, and the writers. Checked the dialog-selected destination, source identity checks, ZIP verification, cancellation, and stage cleanup. Normal export stays local. The approved frozen smoke hook takes its input and output paths from the invoking process.
- Checked the whiteout warning and fallback, text-only spreadsheet cells, escaped ODF XML, internally assigned ZIP paths, and privacy-safe exception logging. The password in the regression is synthetic. The 60-second guard remains cooperative across the GUI-thread MuPDF calls, as approved.
- Checked the five new exact pins in the manifest and both platform constraints against installed metadata. No existing dependency pins or lockfile changed. `pip check` passed. `pip-audit` was unavailable, so no advisory scan ran.
- Reviewed all added suppressions. The rule IDs cover untyped openpyxl APIs, deferred imports, cancellation naming, fixed subprocess argv, writer-generated XML, traceback privacy, and MuPDF's positional argument. The only new platform skip requires native Windows ACLs. The ZIP verifier catches unsupported compression, and the smoke entry point runs the frozen writer checks.

## Decision required

The repeated root cause is the shared Windows atomic writer's ordinary staging branch, which inherits the parent directory's access control list.

- In round 2, Security raised the case where a password-protected PDF could leave a plaintext stage or replacement readable by other accounts. The reference was `pdf_signer/core/export/writer.py:57`.
- In round 3, Developer and Architect accepted routing encrypted-source exports to the protected stage. That fix is present. The Windows-only regression in `tests/test_export_security.py:65` exercises creation and replacement with `private=True`.
- In round 4, `pdf_signer/ui/export_actions.py:135` and `pdf_signer/core/export/writer.py:62` still choose staging based solely on source encryption. If a user overwrites an owner-only Office file with an export from an unencrypted PDF, `pdf_signer/core/fsutil.py:175` creates a stage with the parent ACL and `pdf_signer/core/fsutil.py:188` replaces the destination with it. Another account with inherited read access can read confidential export content. The test setup is an ACL-capable Windows directory with inheritable read access for another principal and an existing owner-only export inside it. Compare the destination ACL before and after an unencrypted-source overwrite. A Linux routing probe verified branch selection only. The Windows ACL consequence follows from the file creation and rename semantics. [Microsoft file security documentation](https://learn.microsoft.com/en-us/windows/win32/fileio/file-security-and-access-rights)

Recommend authorizing the developer to preserve the destination's access restrictions on the stage before any confidential bytes are written, or refuse the overwrite if those restrictions cannot be preserved. Cover the case on native Windows. The inherited behavior predates this task in PDF Save. This decision concerns the new export path.

## Changed and verified

- Wrote only the two harness reports.
- `pytest -q tests/test_export_security.py tests/test_export_round3_probes.py tests/test_export_round4_probes.py` reported 13 passed and one native Windows skip. The XLSX failure regression left no worksheet stage. The grid regression verified that the over-budget page skips detection, keeps its text and image, and allows detection on the following page.
- `CI=true PDF_SIGNER_REQUIRE_LIBREOFFICE=1 QT_QPA_PLATFORM=offscreen python -m pytest -q -ra --tb=short -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true` reported 1,010 passed and 20 skipped in 204.65 seconds, including the quality gate. Skips covered native platform APIs, the opt-in desktop test, and unavailable network namespace probes.
- Ruff lint and format checks passed for `pdf_signer tests packaging`. `mypy pdf_signer tests` passed for 309 files. `git diff --check` passed.
- The Linux PyInstaller build using `freezer_args` verified bundled resources and produced a 343,599,027-byte bundle. The frozen DOCX and XLSX smoke passed with `PYTHONPATH` unset. The offscreen screenshot script generated both export-dialog themes.
- Native Windows ACL observation, native CI and Package runs, and CI screenshot artifacts remain pending.
