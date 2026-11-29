# Task 007 security review, round 1

**Rejected.** Return to the developer for the flattened-whiteout privacy issue below.

## Read and checked

- Compared task changes against `f6531f5` and read the form design, architecture, Python guidelines, relevant human decisions, form core and UI, and the generated tests. Checked the existing page-selection, whiteout, authentication, save, and atomic file-replacement paths. Round 1 has no earlier security rejection.
- Traced PDF data into widget metadata, field edits, PDF names and strings, appearance streams, and the saved object graph. The application does not invoke MuPDF's JavaScript-enabling or field-action APIs. Checked that form logging uses counts and error types, the fixture passwords are test-only, and the writer uses the bundled font path. No package or lock-file changes, and no new subprocess or network path.
- Checked Save As source identity, staging and verification before replacement, rollback on form write errors, permission gating, and signature warnings. The existing save policy decrypts output. The staging file is private, and decrypted output requests mode 0600 where the platform supports it.
- Reviewed every new suppression under PY-TOOL-2. `form_actions.py:52` uses a positional Qt signal argument. `form_editors.py:138` and `:158` preserve Qt override names. `page_view.py:184` preserves the Qt override name and positional focus argument. `test_forms_write.py:23` intentionally uses Cyrillic. Each is narrow and has a rule ID and reason.

## Open findings

- **High · Covered form values can survive in a flattened whiteout.** `forms_save.py:15` restores catalog action references. Flattening checks widget annotations and clears the AcroForm entry, but it does not establish that removed field dictionaries are unreachable. A retained form action can reference a covered field outside the AcroForm tree. For example, a text field can display its value through vector outlines in its normal appearance. The redaction audit at `bake.py:106` gets no text terms from those outlines, and the dictionary scan at `whiteout_payloads.py:238` skips string inspection when there are no terms. The retained field dictionary can still hold the private value in `/V`. A recipient can recover the value from the saved PDF even when the whiteout covers the outlines. This is a new form-save path that relies on the old page-text audit. Track covered field objects and values before bake, then ensure the final PDF has no reachable covered field payload. Reject the save before committing if that cannot be established. PY-ERR-7 and the round 1 human decision on whiteout privacy apply. This finding is from static review. The existing whiteout test exercises a normal field with no separate retained reference.
- **Medium · The malformed-widget error guard starts after widget loading.** `forms_read.py:207` advances the PyMuPDF widget generator outside the `try` block. Errors during widget loading can escape as a Qt callback failure when highlights or navigation read the page. Handle the narrow parsing exceptions around widget enumeration and show a translated error or use a documented fallback without logging PDF contents. PY-ERR-3 and PY-ERR-6 apply.

## Changed

Only the two harness inbox reports.

## Ran

- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider` with the installed project virtual environment. **322 passed in 32.02s.**
- `ruff check --no-cache pdf_signer tests` passed. `ruff format --check --no-cache pdf_signer tests` reported 151 files already formatted. `mypy --cache-dir /dev/null pdf_signer tests` reported no issues in 151 files.
- `git diff --check f6531f5 HEAD -- docs pdf_signer tests examples` passed.
- `python -m pip wheel --no-cache-dir --no-build-isolation --no-deps --wheel-dir <temporary directory> .` built the wheel from a Git archive in a temporary directory.

## Did not run

- Dependency audit. `pip-audit` was absent from PATH and the project virtual environment.
- The KDE/Wayland live check in Firefox and Okular remains with the user.
