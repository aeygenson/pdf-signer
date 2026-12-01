# Task 019 security review, round 4

## Decision needed

`needs_human`. Require permission preservation through the Windows overwrite commit, or explicitly accept concurrent destination permission changes as a limitation. I recommend requiring preservation or a safe refusal for that overwrite. The existing regression covers the stable owner-only destination requested by the orchestrator.

- Round 2 security found inherited access on Windows staging for encrypted sources at `pdf_signer/core/export/writer.py:57`. Round 3 routed new private exports through protected staging.
- Round 4 security found ordinary exports could widen an owner-only destination's access at `pdf_signer/core/export/writer.py:62`. The orchestrator required both ordinary and private overwrites to inherit the selected destination's access restrictions before writing bytes.
- Round 4 development implemented capture and stage comparison at `pdf_signer/core/windows_export.py:40–47` and explicitly recorded that the captured DACL can become stale. The architect and tester approved the stable-destination flow.
- At `pdf_signer/core/fsutil.py:201`, the overwrite commits the staged DACL without checking the destination again. If an administrator revokes an account's read access after capture, the replacement can restore that access to the newly exported contents. This finding follows from code inspection and Windows API semantics. A native concurrency check remains pending. [Microsoft GetNamedSecurityInfo documentation](https://learn.microsoft.com/windows/win32/api/aclapi/nf-aclapi-getnamedsecurityinfow) · [Microsoft file security documentation](https://learn.microsoft.com/windows/win32/fileio/file-security-and-access-rights)

## Checked

- Compared task changes against `2b1781c` and read the product spec, task design and risks, architecture, acceptance, Python guidelines and earlier security and human decisions. Traced dialog and smoke inputs, source identity, PDF resource checks, whiteout handling, extraction, the writer, verification and commit. PDF-derived text stays out of paths and commands. Cells are strings, ODF values are escaped, archive member names come from the writers, and XLSX streams worksheets into the ZIP. The approved design retains cooperative deadlines between native MuPDF calls. No committed secret was identified. The password use in export tests is a fixture.
- Reviewed the flagged suppressions and skips. Imports are deferred or platform-specific. The pinned openpyxl internals lack type markers. Log suppressions keep tracebacks out of export error logs. XML suppressions apply to generated test data, and the subprocess suppressions use separate arguments. The POSIX replacement suppression retains the existing atomic call. The two Windows-only skips require native ACL or rename behavior. The ZIP verifier's unsupported-compression exception handler and the exercised frozen smoke hook are intentional.
- Compared the five added exact dependency pins with both platform constraints and third-party notices. Existing pins were untouched and there is no dependency lockfile diff. `python -m pip check` passed. `pip-audit` was unavailable.

## Ran on Linux

- `CI=true PDF_SIGNER_REQUIRE_LIBREOFFICE=1 QT_QPA_PLATFORM=offscreen python -m pytest -q -ra --tb=short -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true` reported 1,013 passed and 21 skipped in 198.42 s, including the quality gate. Skips cover native platform tests, unavailable network namespace probes and the opt-in desktop test.
- `QT_QPA_PLATFORM=offscreen python -m pytest -q -ra tests/test_export_security.py tests/test_export_round3_probes.py tests/test_export_round4_probes.py tests/test_export_tester_probes.py` reported 28 passed and 2 Windows-only skips.
- `ruff check` and `ruff format --check` passed for `pdf_signer tests packaging`. `mypy pdf_signer tests` passed for 309 files. `git diff --check 2b1781c` passed for project files.
- Built the Linux PyInstaller bundle with the checked-in `freezer_args` and launcher. Resource verification passed. The 343,601,827-byte bundle passed the frozen DOCX and XLSX smoke checks with `PYTHONPATH` unset.

Native Windows ACL testing, remote CI, native Package runs and CI screenshot artifacts remain unverified. The checked-in Package matrix lists Windows and macOS arm64. The Linux build above was local. Wrote only these two inbox reports.
