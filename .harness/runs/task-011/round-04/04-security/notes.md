# Task 011 security review, round 4

Approved for the architect handoff. The round 3 file-open race is fixed. Two medium findings remain. Native CI and screenshot acceptance are pending.

## Read and checked

- Reviewed the project diff against `cba8d69`, the approved design, and the earlier security handoffs. The file-open guard spans save, save-as, open, and close, including nested modal loops. The regression test confirms that the original PDF retains two pages and the incoming file opens afterward. The Windows reader checks the opened handle and caps the byte read.
- Checked the ZIP directory bounds and Writer input path, macro/link settings, PDF save validation, and suspended Windows launch with job containment. The earlier ZIP compression and misleading offline-documentation findings are resolved. Windows and macOS retain the accepted LibreOffice network-access limitation.
- Reviewed CI permissions, pinned first-party actions, checkout credential handling, command arguments, logs, and artifact inputs. Capture uses a generated PDF and temporary profile. The approved desktop captures include the runner desktop. The workflow has no secret references or publishing steps.
- Reviewed the suppressions. The Qt override uses the required method name. Delayed imports follow profile isolation. Subprocess suppressions cover fixed executables and scripts with separate arguments. The Writer XML parser rejects DTDs and receives bounded input. The screenshot platform gates avoid running the Linux-specific offscreen check on native CI, where the screenshot step is required. The Linux share test exercises xdg-email only. No dependency manifest or lockfile changed.

## Changed

- Wrote this note and the security handoff. Project files were left untouched.

## Ran

- Linux with `PDF_SIGNER_REQUIRE_LIBREOFFICE=1` and `QT_QPA_PLATFORM=offscreen`: `python -m pytest -q -ra -p no:cacheprovider --basetemp <temporary-directory>` reported 531 passed and 10 skipped in 131.76 seconds. Seven cases require Windows or macOS, one requires a native Qt desktop, and two require Linux network namespace support. The suite includes the ruff gate and all three mypy platform views.
- Direct `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, and `mypy pdf_signer tests` passed. The project diff also passed `git diff --check`.
- `python -m pip wheel --no-build-isolation --no-deps` against a temporary source copy produced `pdf_signer-0.1.0-py3-none-any.whl`.
- Two temporary checks confirmed the findings below by lowering the respective limits without editing project files.

## Not run

- Native Windows and macOS jobs and screenshot artifacts are for the orchestrator to verify. The Linux interactive check is for the user. The local environment lacks `pip-audit`.

## Open findings

- Medium, `pdf_signer/ui/save_actions.py:149`. The new Windows limit can let Save or Save As commit an output the application then refuses to reopen. In the reduced-limit check, the destination grew from 792 to 796 bytes, Save returned false, and the previous document stayed active. Check the baked size before commit or use a backing store that can reload the saved output. PY-ERR-6 and PY-ERR-7.
- Medium, `pdf_signer/core/convert.py:108`. The existing conversion pipeline copies the source before the new ZIP size check. The reduced-limit check recorded a full copy before conversion rejected the archive. An oversized document supplied to a user can consume temporary disk and I/O before rejection. Bound the copy for ZIP candidates and keep the directory checks on the private copy. PY-ERR-4.
