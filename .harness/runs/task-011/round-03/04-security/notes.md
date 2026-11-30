# Task 011 security review, round 3

**Rejected.** A file-open event can change the active PDF during save confirmation while the save still targets the original PDF. This is a new finding. The earlier security handoffs cover ZIP preflight and documentation, and the earlier Windows save failure concerned an open file handle.

## Findings

- **High.** `pdf_signer/ui/open_events.py:54` schedules delivery into Qt's event loop, including the nested loop of a modal dialog. `pdf_signer/ui/save_actions.py:37–46` keeps the original PDF's destination across overwrite confirmation. At line 103, the write reads the current document again. I confirmed the mismatch offscreen with two generated PDFs, a Qt modal dialog and a stubbed write. The original remained the overwrite destination and the incoming PDF was active. The check made no overwrite. The production write can replace the original with the incoming PDF. Defer file-open delivery across document transactions and cover a request arriving during save confirmation (PY-ERR-7).
- **Medium.** `pdf_signer/core/document.py:66` adds an unbounded whole-file allocation on Windows before PDF validation. Large user-supplied files can exhaust memory. Preserve the source-handle release with a bounded read and translated failure or a private seekable snapshot (PY-ERR-4, PY-ERR-6). This is a code finding. I did not run a resource-exhaustion check.

## Read and checked

- Compared the project diff against `cba8d69`, reviewed the approved designs and earlier security handoffs, and traced command-line and Qt file opens into validation, discard and save. The file-open handler adds no path logging. Reviewed the Windows stream change against source identity and atomic save.
- Checked the shared ZIP size, entry-count and central-directory guards before `ZipFile`. The Writer preflight rejects encrypted entries and compression methods outside STORED and DEFLATED before reading metadata. Conversion still uses a private workspace and a profile that disables macros and link updates. The design records the accepted network exposure where isolation is unavailable. Reviewed existing PDF link and form handling for JavaScript execution and the Windows job assignment before process resume.
- Checked CI triggers, read-only repository permissions, first-party SHA-pinned actions, disabled checkout credential persistence, separate command arguments, and artifact inputs. The screenshot script uses a generated PDF and isolated settings. The approved desktop capture can show the runner desktop. Screenshot failure propagates to the job. Dependency manifests and lockfiles did not change. `pip-audit` was unavailable on PATH and in the shared Python environment.
- Reviewed the flagged suppressions. The file filter uses the Qt override name (PY-NAME-6). The two delayed screenshot imports let the script isolate settings first (PY-IMP-5). Four new subprocess suppressions cover fixed executables or scripts, separate arguments and timeouts (PY-SEC-2). The XML parser uses bounded input and rejects DTDs (PY-SEC-1). The offscreen screenshot branch captures and validates images. Its Linux-only test is paired with native capture steps on Windows and macOS. The round 3 share test mark scopes the fixture to the Linux xdg-email backend.

## Ran

- Linux on Python 3.14.4, `python -m pytest -q -ra -p no:cacheprovider -o faulthandler_timeout=120 --basetemp=/tmp/task011-r3-pytest` with `QT_QPA_PLATFORM=offscreen`, `PDF_SIGNER_REQUIRE_LIBREOFFICE=1` and `PYTHONPATH` set to this checkout. **529 passed, 10 skipped in 130.94 s.** Eight skips required native OS or desktop access and two required unavailable network isolation. The run included real LibreOffice conversion and all quality-gate cases.
- Ran six focused modules with `PYTHONPATH` unset, including screenshot, file-open, document, ZIP and LibreOffice presence tests. **39 passed.**
- Direct `ruff check`, `ruff format --check` and `mypy` passed for `pdf_signer tests`. `git diff cba8d69 --check -- . ':!.harness'` also passed.
- Built `pdf_signer-0.1.0-py3-none-any.whl` with `python -m pip wheel --no-deps --no-build-isolation` from a temporary archive of the committed source.

## Changed and pending

Wrote only the two harness inbox reports. The orchestrator still needs to verify the four GitHub runners and Windows/macOS screenshot artifacts. Those native runs and the user's Linux live check were outside this review environment.
