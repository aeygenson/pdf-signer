# Task 007 security review, round 3

**Verdict `approved`.** The user accepted the previously reported residual risk. There are no remaining unaccepted high or critical findings from this review.

## Reviewed

- Compared the task changes against `f6531f5` and confirmed the project code, tests, and design are unchanged since the round 3 security review at `f75973d`. Read the design, architecture, Python guidelines, and prior security and human handoffs.
- Traced untrusted PDF data through widget parsing, permissions, validation and PDF encoding, rendering, JavaScript preservation, signature warnings, page selection, flattening, whiteout checks, atomic replacement, and the save-before-share path. Reviewed error handling, path and process boundaries, staged file permissions, and field-data logging. Checked sample and test data for secrets. The task changed neither runtime dependencies nor lockfiles.
- Checked the five new suppression lines under PY-TOOL-2. The form-actions and page-view lines account for positional Qt callbacks, the two form-editor lines preserve Qt override names, and the test line allows intentional Cyrillic. Each is narrow and includes a rule ID and reason.

## Accepted residual risk

On ordinary and flattened saves after deleting a page, a surviving annotation can independently reference a deleted widget’s appearance stream. That stream can remain in the output and can contain field text. The deletion audit in `pdf_signer/core/forms_audit.py:90` collects the widget and value references and omits the appearance subtree. The user accepted this in round 3. The architect should record it under Risks in `docs/design/task-007.md`, with a possible later shared audit of removed widgets and their appearance subtrees for whiteout and page deletion.

## Verification

- `QT_QPA_PLATFORM=offscreen python -m pytest -q -p no:cacheprovider` passed all 352 tests in 36.00 seconds using the existing development environment. The system Python lacked pytest and the initial PATH lacked Ruff.
- `ruff check --no-cache pdf_signer tests`, `ruff format --no-cache --check pdf_signer tests`, `mypy --cache-dir /tmp/task007-security-mypy pdf_signer tests`, and `git diff --check f6531f5 -- docs examples pdf_signer tests` passed. Formatting and mypy checked 153 files.
- `python -m pip wheel --no-build-isolation --no-deps --wheel-dir <temporary output> .` built the wheel from a temporary archive of HEAD. `pip-audit` was unavailable on the development PATH. The KDE/Wayland live check in Firefox and Okular remains pending with the user.

Wrote only the two inbox reports.
