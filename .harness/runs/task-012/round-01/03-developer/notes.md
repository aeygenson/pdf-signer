# task-012 developer notes

## Read

- The approved task-012 mapping, task-010 Step 4 and Q6, the human handoff, design §3.8 and §8a, the architecture rules, and the python-guidelines skill.
- The converter selection and process runner, Word guard, archive checks, Save and reopen flow, existing tests, and CI workflow.

## Changed

- `core/office/`, `converter_find.py`, and `platform.py` implement native discovery, the approved converter order, constant PowerShell and AppleScript with path arguments, helper status handling, and Word's pre-open guard. Windows discovery handles the uppercase environment keys Python supplies.
- macOS Word now snapshots automation security before opening a document and runs separate, uncancellable cleanup in a Python finally block. Two failed cleanup attempts disable Word for the session. Pages uses the shared cleanup runner on unsuccessful exports. Windows Word records the automation instance PID for bounded cleanup.
- `convert.py`, `zip_bounds.py`, and `office/stale.py` bound ZIP copies before and during transfer, keep directory checks on private copies, and remove abandoned owned workspaces.
- `document.py` and `save.py` share the Windows reopen limit. The previous Save path could commit baked bytes beyond the limit. The pre-commit check leaves the destination untouched.
- The macOS CI install step refreshes Homebrew metadata and backs off for up to four cask attempts. LibreOffice remains required. English and Russian messages and the deferred desktop checklist are updated.

## Design conflicts settled

- Task-010 §C (line 267) specifies a two-second macOS cancellation cleanup. Task-012 §5 (lines 70–77) explicitly supersedes it with the five-second uncancellable cleanup and one retry. The shared cleanup runner follows task-012.
- Task-012 §5 calls the final cleanup argument the document name. It carries the absolute private path so the scripts can distinguish a private copy from a user document with the same basename.
- Task-010 Q6 routes legacy `.dot` to LibreOffice. The desktop pipeline allows that suffix for LibreOffice only and retains the established Linux formats. The extra desktop suffixes are selectable under All files in the Open dialog.
- The Windows script requires a unique new /Automation PID before changing Word settings. PID 0, malformed PID data, and absent PID files leave the emergency kill path inactive. A non-regular input is rejected from the opened descriptor. POSIX opens use the nonblocking flag so an input FIFO cannot block before that check.

## Verification on Linux

- `PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra --durations=10 -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true` passed with 605 passed and 10 skipped.
- Focused regression tests for the changed paths. 101 passed.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, and `mypy pdf_signer tests` passed. The gate also exercised Windows and macOS mypy targets.
- `python -m pip wheel --no-build-isolation --no-deps .` built the wheel. `git diff --check` passed.
- Real LibreOffice availability and the searchable and signable `.docx` conversion test passed (2 tests). A separate smoke check used default Linux discovery and conversion, produced searchable PDF text, and confirmed the source bytes were unchanged.
- The macOS cask step ran against stubbed shell functions and passed both an eventual install and exhaustion of all four attempts.

## Pending verification

- The orchestrator runs GitHub CI on Linux, Windows, and Apple Silicon macOS.
- Live Word and Pages checks remain deferred. In particular, check Windows Word instance ownership and PID cleanup, macOS Word's scripting dictionary and group-container access, Automation permission, and shared-app cleanup after cancellation or timeout. The steps are in `docs/run-from-source.md`.
- The Linux skips cover unavailable native network namespaces and tests that require a real desktop or a different OS.

## Noticed, not touched

- `docs/architecture.md:331` still describes both macOS architectures. The active CI workflow and run-from-source instructions use Apple Silicon only.
