# Task 019 round 3 developer notes

## Read

Checked the approved export design and human decisions, product §§3.10, 4 and 5,
architecture, acceptance, Python guidelines, earlier handoffs, the current export
code, and the pinned openpyxl and PyMuPDF implementations. The three security
findings first reached the developer in the round 2 security handoff.

## Changed

- `pdf_signer/core/export/writer.py` now passes the existing private-export option
  to the atomic writer. The POSIX mode alone had no effect on the Windows
  staging branch. Private replacements on ACL-capable Windows volumes use the
  protected DACL established before writing export bytes (PY-ERR-7).
- `pdf_signer/core/export/write_xlsx.py` streams worksheet XML directly into the
  in-memory ZIP. openpyxl's normal save path leaves a plaintext worksheet file
  when the ZIP member write fails (PY-SEC-3, PY-ERR-7).
- `pdf_signer/core/export/extract.py` checks a conservative bound on pairs of
  candidate edges before calling PyMuPDF's table detector. The existing cell
  limit ran after the detector had materialized intersections and cells
  (PY-ERR-6).
- `tests/test_export_security.py` covers Windows stage dispatch and native
  ACL inheritance on creation and replacement, ZIP failure after worksheet
  serialization, and refusal before table detection.

## Design conflicts settled

- `docs/design/task-019.md:110` specifies the private POSIX mode but omits the
  Windows staging option. Reusing the existing option protects the same
  export without changing the atomic writer or Save.
- `docs/design/task-019.md:129` caps the resulting cells without a bound on
  intermediate table work. Export refuses with the existing localized
  `export.too_large` above 4,096 potential edge pairs, with no write. The
  estimate can refuse some vector-heavy pages even if they contain few actual
  intersections. The approved drawing-count skip still applies first.

## Checks

- Before the fixes, the three Linux regressions failed for the reported
  reasons. After the fixes, the same tests passed. The native DACL test is
  Windows-only.
- Ruff check and format check passed for app, tests and packaging. Strict
  mypy passed for 317 files. The standalone quality gate and security tests
  reported 9 passed and 1 skipped, including the Windows and macOS mypy views.
- `CI=true PDF_SIGNER_REQUIRE_LIBREOFFICE=1 QT_QPA_PLATFORM=offscreen python -m pytest -q -ra -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true`
  reported **1,000 passed, 20 skipped in 195.77 s**. The skips were native
  Windows/macOS tests, an opt-in desktop test and two unavailable Linux
  namespace probes. The real Linux source installer check ran.
- With `OPENPYXL_LXML=False`, the security, writer and extraction suites
  reported 28 passed and 1 skipped.
- PyInstaller 6.22.3 built and verified a 343,596,555-byte Linux bundle.
  The frozen DOCX and XLSX smoke passed with `PYTHONPATH` unset.
- The screenshot script captured the light and dark export dialogs under
  offscreen Qt. Native CI screenshot artifacts are pending.
- `git diff --check` passed.

## Check audit

The new type suppressions mark the untyped openpyxl import and writer base
boundaries (PY-TYPE-4). The Windows regression limits execution to the platform
with native ACLs and uses a resolved OS tool with separate arguments (PY-SEC-2).
The existing suppressions cover the approved exception name, deferred imports,
untyped packages, sensitive tracebacks, generated XML, Qt selectors and MuPDF's
positional alpha argument. The ZIP verifier's `NotImplementedError` handles
unsupported compression. The frozen smoke launcher runs the two export probes
before ordinary app startup when the test environment variable is present.

## Pending review and acceptance

The architect should review the edge-pair estimate and the pinned openpyxl
serializer integration. The orchestrator still runs the CI matrix and native
Windows and macOS arm64 Package jobs. Windows CI must exercise the DACL
regression natively. Human acceptance follows those jobs.

## Noticed, not touched

The pre-existing PDF Save path uses a POSIX mode with the shared writer, whose
Windows branch skips mode enforcement unless the protected export option is
selected (`pdf_signer/core/save.py:75`, `pdf_signer/core/fsutil.py:168`). The Windows protected-stage helper
retains its existing policy for FAT-family volumes without ACL support
(`pdf_signer/core/windows_export.py:18`).
