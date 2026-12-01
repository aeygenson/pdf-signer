# Security review · task-017, round 1

**Approved for handoff to the architect.** No high or critical security findings. The medium finding below leaves one part of the post-save acceptance criterion open.

## Read and checked

- Compared the task diff with pre-task commit `edb6054`, the task design, design items 9 and 12, and the task-004 human decision. Checked the relevant PDF, filesystem, settings, library, UI, and test code.
- Bake still audits layers, forms, annotations, images, and saved text in the prior order. The stream audit retains original versus layer-enabled bytes, captures forms before blanking, probes after blanking, and preserves owner tracking, fallback and recursive rechecking. Whiteout remains a visual cover. The documented destination race and loss of confirmation if the process terminates after commit remain residual risks.
- Settings retains its app-path and explicit-path ancestor checks, partial application, backup and normalization. The design's accepted TypeError handling is preserved. SQLite construction still opens or recovers eagerly. The refactor adds no command or SQL execution path. No secrets, document content or full paths were added to application warning messages. Staging creation, permissions, verification and replacement order are preserved.
- The three targeted production complexity suppressions and the legacy settings TRY004/TRY301 line are gone. The remaining task-table entries match the code. I compared all **172** inline suppressions with the [developer inventory](../round-01/03-developer/notes.md#remaining-inline-suppressions). Every location, rule ID and reason matches. The library test's two PLC0415 suppressions retain the same POSIX-only import rationale and all POSIX assertions. The Windows skip now runs after setup.
- Dependency declarations, lock files and build workflows have no task diff. No installed `pip-audit` was available.

## Open findings

- **Medium, PY-ERR-7 / PY-ERR-6.** Native MuPDF errors from viewer rebuild can escape after the PDF commits. A local fault injection at `FormInteraction.rebuild` during a real save propagated `FzErrorBase`, left a readable PDF, and showed zero dialogs. The existing UI test injects `OSError` at the switch step. This gap also existed before the task. Include native rebuild errors in the saved-file warning path and test that case. [Save handler](../../../../pdf_signer/ui/save_actions.py#L178)
- **Low, PY-PRJ-2.** On Windows, the POSIX library test now creates settings and SQLite state before reaching its existing skip. Setup failure can override the skip. Apply the guard before setup. [Library test](../../../../tests/test_library_private_group.py#L60)
- **Low.** The approved task design is 222 lines, exceeding the requested 200-line limit. [Task design](../../../../docs/design/task-017.md)

## Ran

- Full Linux suite via `QT_QPA_PLATFORM=offscreen PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra -p no:cacheprovider` with an isolated pytest temp directory. **924 passed, 19 skipped** in 161.37 seconds. Skips were platform, namespace and opt-in desktop checks.
- `python -m pytest -q -p no:cacheprovider tests/test_code_quality.py tests/test_file_size.py` gave **7 passed**. This includes test node ID length and mypy views for Linux, Windows and macOS. Standalone `ruff check`, `ruff format --check` and `mypy` on `pdf_signer tests` all passed.
- Three characterization test files copied into a temporary checkout of `edb6054` and run with pytest. **51 passed**.
- `python -m pip wheel --no-deps --no-build-isolation --no-index` and isolated wheel installation passed. `python -m pdf_signer` launched the installed app offscreen and recorded the sample PDF in recent files.
- `git diff edb6054 --check` passed.

## Changed and pending

Wrote the two inbox files only. Local frozen installers and remote CI/Package were outside this review run. The round-1 orchestrator decision assigns Linux, Windows and macOS ARM CI and Windows/macOS ARM installer smoke to the orchestrator. Those workflow results remain pending here. [Orchestrator decision](../round-01/04-human/handoff.json)
