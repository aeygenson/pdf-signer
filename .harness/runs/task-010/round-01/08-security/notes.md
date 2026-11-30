# Round 1 security review

## Findings

- **High, design.** The planned Windows Word sequence leaves link-update behavior to the current Word settings. Word can automatically resolve embedded OLE links at open when the corresponding setting is enabled. A document from an outside party could signal that it was opened. The user accepted the absence of network isolation while retaining the no-link-update requirement. Require a verified pre-open guard, or fall back before opening the document. See [the task design](../../../../docs/design/task-010.md#L217) and [Microsoft's Word option reference](https://learn.microsoft.com/en-us/office/vba/api/word.options.updatelinksatopen).
- **Medium, design.** The macOS Word procedure needs to carry the macro force-disable requirement into the actual pre-open sequence and specify cleanup for a shared Word instance. The table already states the intended policy.
- **Medium, verification.** Add a native Windows regression test for a reparse-point ancestor and verify that its target stays untouched. The current native-path round-trip uses ordinary directories. The POSIX symlink tests cannot substantiate the Windows reparse-point claim.

## Read and checked

Reviewed the project diff from `32c2867^` through `5ad8bbb`, the accepted human decisions, the task design and risks, and the existing settings, signature storage, atomic save and process-runner code that the changes rely on. Checked environment and registry inputs, private paths, link handling, subprocess arguments, error handling, logs and dependency declarations. No new secret literals or runtime or lockfile changes found. Platform probes do not start an executable. The Windows tree runner still fails closed at this stage. The tree kill, Office integrations and share mechanisms are planned for later steps.

Reviewed each indicated skip. The desktop skip requires an explicit native Qt run and currently selects no tests. Missing LibreOffice is a failure under the CI flag. The POSIX account, mode, ownership and FIFO guards preserve coverage where those APIs exist. Skipping existing symbolic-link and shell-script fixtures on Windows is appropriate for those fixtures. Native reparse-point coverage remains open. The new `PLC0415` suppression is limited to the guarded, Windows-only `winreg` import and has the required same-line PY-IMP-5 reason.

## Changes

Wrote only the two harness reports. No project files were edited.

## Commands and results

- `PYTHONDONTWRITEBYTECODE=1 PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -rs -p no:cacheprovider`: 440 passed, 2 skipped in 83.54 seconds using the existing Python 3.14 environment. The skips were the native network-namespace probe and the related LibreOffice test. The suite ran the ruff checks and all three mypy platform views.
- `python -m ruff check pdf_signer tests`, `python -m ruff format --check pdf_signer tests` and `python -m mypy pdf_signer tests`: all passed. Format and mypy covered 171 files.
- `python -m pip wheel --disable-pip-version-check --no-cache-dir --no-deps --no-build-isolation --no-index --wheel-dir <temporary directory> .`: built the wheel from a temporary copy of the committed source.
- `git diff --check 32c2867^ HEAD -- docs pdf_signer tests`: passed.

## Unverified

Windows and macOS native APIs, screenshots and CI remain unverified in this Linux review. Word and Pages automation, including macro and link behavior, has yet to be implemented and exercised. `pip-audit` is absent from the available Python environment.
