# Security review · task-017, round 2

**Approved for the architect.** No high or critical findings. The round 1 post-save warning issue is closed.

## Read and checked

- Reviewed the project diff from `edb6054`, the task design, sections 9 and 10 of the parent design, the task 4 human decision, and the earlier handoffs. Checked how PDF content, recent-file entries, and the selected destination flow through parsing, path checks, verification, and replacement. The bake and stream splits retain layer and form audit order, ownership checks, the original bytes used for payload verification, and recursive rechecking. Whiteout remains a visual cover. The documented destination-change race and interruption between replacement and confirmation still apply.
- Settings still checks ancestors before reading JSON, backs up malformed contents, and preserves valid fields. The approved `TypeError` handling is consistent with the characterized JSON cases. Private library storage still opens and recovers eagerly under the existing constructor contract. The diff adds no command execution, SQL construction, or logging of passwords, PDF contents, or full paths.
- Staging permissions, pre-replacement verification, and the commit point are preserved. A failed replace remains a save failure. Post-commit close and sync errors are logged. The UI now catches native MuPDF errors during reload, viewer switching, and subsequent UI work. A cleanup error before the viewer takes the new document cannot mask the warning. English and Russian both identify a committed file as saved.
- The three production complexity suppressions and the settings TRY004/TRY301 suppression are gone. No new suppressions were added. Matched all 172 remaining inline suppressions in source against the inventory, including locations, rule IDs, and reasons. The two moved PY-IMP-5 suppressions guard POSIX-only imports. The three long UI scenarios and the eager SQLite constructor are documented in the legacy table. [Complete verified suppression inventory](../round-02/01-developer/notes.md#remaining-suppressions)
- Dependency declarations, constraints, packaging code, and workflow files have no task diff. No installed `pip-audit` was available.

## Ran

- `QT_QPA_PLATFORM=offscreen PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra -p no:cacheprovider` with an isolated pytest temp directory gave **926 passed, 19 skipped** in 161.82 seconds. The skips cover native platform checks, unavailable network namespaces, and the opt-in desktop test.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, `mypy pdf_signer tests`, and `git diff edb6054 --check` passed.
- `python -m pytest -q -p no:cacheprovider tests/test_code_quality.py tests/test_file_size.py tests/test_save_native_error_ui.py tests/test_save_after_commit_ui.py tests/test_save_failed_replace_ui.py tests/test_fsutil_post_commit.py` gave **26 passed** offscreen. This includes file size, node ID length, and mypy for Linux, Windows, and macOS.
- Ran the three new characterization files using `python -m pytest -q -p no:cacheprovider` in a temporary copy of `edb6054`. **51 passed**. Replacing only the current save handler with the round 1 version from `899bfee` in another temporary copy caused both native-error regression cases to fail for the expected reasons. A separate fault injection at the original `FormInteraction.rebuild` site produced exactly one saved-file warning and left a readable committed PDF.
- `python -m pip wheel --no-deps --no-build-isolation --no-index` built the Linux wheel from a temporary archive. The wheel installed into a temporary directory. The installed `python -m pdf_signer` opened the sample PDF offscreen and recorded it in recent files before the smoke harness timed out the running GUI.

## Open

- **Low, PY-PRJ-2.** The existing Windows skip was moved after settings and SQLite setup. A setup failure can fail this POSIX-only case before the skip. The POSIX assertions remain intact. [Platform guard](../../../../tests/test_library_private_group.py#L60)
- **Low.** The design is 222 lines, above the requested 200-line limit. [Task design](../../../../docs/design/task-017.md#L201)
- Remote CI on Linux, Windows, and macOS ARM and native Package smoke on Windows and macOS ARM remain unverified here. The orchestrator owns those runs and approved the Linux wheel smoke for local verification. [Orchestrator decision](../round-01/04-human/handoff.json)

## Changed

Wrote the two inbox reports. Project source, tests, and design were read-only during this review.
