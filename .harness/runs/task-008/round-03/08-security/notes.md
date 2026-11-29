# Task 008, round 3 security review

## Reviewed

- Compared the task changes against `ab21768`, checked the applicable design and Python rules, and read the prior security rejection and the user's round 3 fallback decision.
- Traced dialog, drag-and-drop, command-line and Recent paths through conversion, PDF validation and Save As. The source is copied into a private workspace. LibreOffice receives absolute paths as individual arguments without a shell and uses a separate profile. Process-group tests cover cancellation, timeout and wrapper exit. The save path uses an atomic replacement and checks for aliases to the source on the initial Save As.
- Checked launcher selection, temporary profile, output validation, translated errors, and conversion logging. The child output is discarded and conversion logs contain the extension, mode and outcome. No new credentials or dependency and lockfile changes were found.
- Reviewed the flagged suppressions. The subprocess suppression covers structured argv. The worker omits tracebacks to protect path privacy. The cancellation-name and shared exception-logging suppressions are narrow. The archive XML parser bounds the manifest and rejects DTD declarations. The integration XML parser reads the installed LibreOffice schema. The lookup test name containing `skip_lookup` is not a skip.
- The installed LibreOffice 26.2.7.3 schema confirms the explicit macro-disable flag. The seeded profile test and the schema test provide the verification alternative recorded in the approved design. No macro marker was run. The fallback linked-image test passed with no request to its local server.

## Ran

- `QT_QPA_PLATFORM=offscreen python -m pytest -q -rs -p no:cacheprovider` in the project virtual environment, with tool caches redirected to temporary storage. **410 passed, 2 skipped** in 58.65 seconds. The passing suite includes Ruff lint, Ruff format, and mypy.
- `unshare --net --map-root-user true` returned “Operation not permitted” in this sandbox. The native isolated socket and isolated linked-image checks were the two skips. The fallback linked-image check ran.
- `python -m pip --no-cache-dir wheel --no-deps --no-build-isolation` built the wheel from a temporary source snapshot. `git diff --check ab21768` passed.
- A benign LibreOffice-generated Excel 97 workbook renamed to `.doc` converted and rendered its cell text. This is outside the supported Writer formats. The earlier rejection covered ZIP-based formats, and the new ZIP check addresses that part.

## Open

- **Medium** · `pdf_signer/core/convert.py:125` admits legacy Excel through the shared OLE container signature. Identify a supported Word format before handing off an OLE container and preserve genuine legacy Word support. See PY-SEC-2 and the task's Writer format boundary.
- **Medium** · `pdf_signer/core/convert.py:115` reopens the source after checking its type. A local actor with write access to the source directory can swap the entry between the check and the copy. A FIFO replacement can leave copy-in blocked before the subprocess timeout starts and keep the conversion busy after Cancel. Validate the opened file descriptor and use an open strategy that cannot block on a swapped-in FIFO. This finding is from source review. See PY-SEC-2 and the task's bounded conversion requirement.
- Native isolation on a capable host, live Snap and Flatpak conversion, and the user's KDE/Wayland and Okular checks remain unverified. The links-disabled fallback follows the explicit round 3 user decision.
- `pip-audit` was unavailable in the shell and project virtual environment. No dependency update required changelog review.

## Changed

- Wrote the requested notes and handoff. No project files changed.
