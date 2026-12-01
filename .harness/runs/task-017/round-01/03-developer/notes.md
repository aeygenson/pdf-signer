# Task 017 · developer · round 1

## Read

- Approved task design, including the audit order, save commit boundary and test cases. [Task design](../../../../docs/design/task-017.md)
- Product decision in the round 1 human handoff, task 004's legacy exception decision, design sections 9–10, Python guidelines and the Python guidelines skill.
- Source and existing tests for bake, whiteout, settings, atomic save, UI save, Qt callbacks and SQLite library startup.

## Changes

- Split the bake, stream audit and settings load phases. Removed their C901 and PLR0915 exceptions and settings' TRY004 and TRY301 exceptions. Added phase helpers in `core/bake_audit.py` and `core/whiteout_coverage.py` to keep Python files within 300 lines.
- Directory close and staging cleanup could raise after the replacement and turn a committed PDF into a reported failure. They now log after commit, and a close failure following failed replacement preserves the replacement error.
- The save UI had treated reopen failure as an ordinary open error and let later UI exceptions escape. It now shows a saved-file warning in English or Russian. Cleanup warnings in the filesystem layer stay in the log, so a completed save still shows the usual success status.
- Converted the app-owned flags to keyword-only arguments and adapted Qt signal connections. Split the group-permission test with its existing cases, assertions and IDs.
- Updated the rule cells and legacy table. `LibraryStorage.__init__` still opens SQLite and performs any required migration or recovery before returning, so the caller contract and PY-DEF-4 exception remain. Three existing UI scenarios retain their PY-DEF-2 size suppressions.
- The handoff lists all changed files. The inline suppression inventory below contains 172 entries, down from 193. No suppressions were added.

## Existing characterization coverage

- `test_whiteout_verification.py` covers hidden and clipped forms, repeated visible text, annotation appearances, optional layers and an unowned document payload. `test_whiteout_side_channels.py` covers image-only fallback and payload ownership. `test_whiteout_adversarial2.py` and `test_whiteout_adversarial3.py` cover rotations and retained side-channel text. The direct stream tests fill gaps in byte identity, clipped-form recursion, shared content streams, rotated layer auditing, payload page merging and retained-text errors.
- `test_bake_save.py` covers pending redactions. `test_forms_save.py` covers flattening, resource cleanup and visible output. The new bake cases cover missing signatures, MuPDF exception chaining and log privacy, font-name collisions, page rotation, widgets in both fallback paths and explicit failures during raster retry.
- Settings characterization covers malformed and deeply nested input, field rejection with preserved partial loads, unknown settings round-trip, normalization, directory selection and backup failure.

## Design conflicts settled

- [Task design line 16](../../../../docs/design/task-017.md#L16) calls for committing tests first. The developer instructions assign commits to the harness. The initial characterization ran before any production split, and all characterization tests also passed using an isolated copy of the original source.
- [Task design lines 169–173](../../../../docs/design/task-017.md#L169) list two wheel-event flags. The pre-existing [thumbnail probe](../../../../tests/thumbnail_probe.py#L99) also calls the same positional Qt API and retains its PY-DEF-3 reason, consistent with the [rule cell](../../../../docs/python-guidelines.md#L116).
- [Task design lines 142–147](../../../../docs/design/task-017.md#L142) cover reopen and follow-up work. The saved-file warning also covers known errors during the intervening document switch and the success status update. [Settings persistence](../../../../pdf_signer/ui/main_window.py#L259) already logged and consumed its normal write errors, so the save flow explicitly requests propagation to the saved-file warning. Tests pin the switch and real settings-write failure.

## Verification

- Characterization against original code from `git archive HEAD`: 51 passed. The first tests-first run had 48 cases, and three additional bake exits were later checked against that same baseline.
- Save regression tests before the fix: 9 failed on the specified post-commit paths, 2 passed on already-correct paths. The focused verification after the fix passed, and the full suite includes the additional switch and settings-write cases.
- The phased runs exposed a long parametrized test ID and typing issues from extracted helpers. The long payload now has a short explicit ID, PyMuPDF iteration uses the existing typed-cast pattern, and the POSIX guard stays with the account API calls for Windows mypy.
- Local wheel build via `python -m pip wheel --no-deps --no-build-isolation --no-index` passed. An isolated installation opened a sample PDF offscreen via `python -m pdf_signer` and recorded it in recent files.
- Final Linux run from the task worktree using the main venv, with `QT_QPA_PLATFORM=offscreen PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra`: **922 passed, 19 skipped** in 160.62 seconds. The skips are the native network namespace probes, opt-in desktop test and Windows/macOS-only tests.
- `ruff check pdf_signer tests packaging`, `ruff format --check pdf_signer tests packaging`, the Linux/Windows/macOS mypy targets and the 200-character node-ID check passed in the suite. The largest Python files have 300 lines. `git diff --check` passed.

## Open verification

- The local frozen-app smoke could not start because `python -m PyInstaller --version` reports that PyInstaller is missing from the available venv. PyInstaller 6.22.3 is already pinned in `pyproject.toml:20`. The wheel smoke exercised startup and file-open flow in the installed Python package.
- Remote CI and Package are assigned to the orchestrator. CI has Linux, Windows and macOS ARM runners. The Package matrix and installed-app smoke currently support Windows and macOS ARM. [Package workflow](../../../../.github/workflows/package.yml#L29)
- Recommended decision: make the pinned build tool available in an isolated environment and use a local Linux frozen-app launch check for Linux packaging verification. Run CI on its existing three runners and Package on its existing two runners.
- Security review should trace visible extraction, OCG audit bytes, form blanking and probing, original-byte payload verification and affected-page fallback in that order. Tester should also verify that the reload warning preserves the active edits and that a failed replacement keeps the original target and error.

## Noticed, not touched

- `.github/workflows/package.yml:29` defines installer jobs for Windows and macOS ARM. `tests/ci_smoke_built.py:200` accepts those two installer platforms.

## Remaining inline suppressions

- `pdf_signer/core/convert_archive.py:46` · PY-SEC-1 · `noqa: S314` · The target rejects DTDs and input is bounded.
- `pdf_signer/core/convert_types.py:19` · PY-NAME-3 · `noqa: N818` · Approved cancellation interface.
- `pdf_signer/core/convert_types.py:23` · PY-NAME-3 · `noqa: N818` · Approved converter interface.
- `pdf_signer/core/datefmt.py:37` · PY-PRJ-3 · `noqa: RUF001` · Accept Cyrillic date tokens.
- `pdf_signer/core/directory_lock.py:23` · PY-IMP-5 · `noqa: PLC0415` · POSIX provides directory flock.
- `pdf_signer/core/directory_lock.py:46` · PY-IMP-5 · `noqa: PLC0415` · Named mutexes are Windows-only.
- `pdf_signer/core/document.py:100` · PY-ERR-8 · `noqa: TRY301` · Share the open failure cleanup.
- `pdf_signer/core/document.py:102` · PY-ERR-8 · `noqa: TRY301` · Share the open failure cleanup.
- `pdf_signer/core/fsutil.py:21` · PY-IMP-5 · `noqa: PLC0415` · POSIX-only module used on the POSIX branch.
- `pdf_signer/core/fsutil.py:22` · PY-IMP-5 · `noqa: PLC0415` · POSIX-only module used on the POSIX branch.
- `pdf_signer/core/fsutil.py:188` · PY-STYLE-8 · `noqa: PTH105` · Keep the existing replacement call at the commit boundary.
- `pdf_signer/core/office/word_guard.py:88` · PY-DEF-3 · `noqa: FBT003` · Expat takes the final-input flag positionally.
- `pdf_signer/core/platform.py:64` · PY-IMP-5 · `noqa: PLC0415` · The kernel process query is Windows-only.
- `pdf_signer/core/platform.py:83` · PY-IMP-5 · `noqa: PLC0415` · Only Windows provides the registry API.
- `pdf_signer/core/share/host_env.py:40` · PY-SEC-2 · `noqa: S606` · Share targets supply fixed URLs.
- `pdf_signer/core/share/macos_bridge.py:71` · PY-ERR-2 · `noqa: BLE001` · Isolate untyped native failures at the dispatch boundary.
- `pdf_signer/core/share/macos_bridge.py:81` · PY-ERR-2 · `noqa: BLE001` · Native scheduling failure is reported to the worker.
- `pdf_signer/core/share/macos_bridge.py:107` · PY-TYPE-3 · `noqa: ANN401` · Untyped NSURL boundary.
- `pdf_signer/core/share/runner.py:69` · PY-SEC-2 · `noqa: S603` · Caller supplies argv without a shell.
- `pdf_signer/core/share/runner.py:160` · PY-SEC-2 · `noqa: S603` · Backend supplies an argument list without a shell.
- `pdf_signer/core/share/runner.py:190` · PY-SEC-2 · `noqa: S603` · Backend supplies an argument list without a shell.
- `pdf_signer/core/share/service.py:80` · PY-ERR-2 · `noqa: BLE001` · Guard the backend at the share worker boundary.
- `pdf_signer/core/whiteout.py:21` · PY-NAME-3 · `noqa: N818` · Preserve the existing exception name used by the save flow.
- `pdf_signer/core/whiteout.py:285` · PY-TYPE-4 · `type: ignore[no-any-return]` · PyMuPDF leaves the serialized bytes return untyped.
- `pdf_signer/core/windows_export.py:27` · PY-IMP-5 · `noqa: PLC0415` · Only Windows exposes this ctypes API.
- `pdf_signer/core/windows_export.py:39` · PY-SEC-2 · `noqa: S603` · Fixed OS tool with separate arguments.
- `pdf_signer/core/windows_export.py:54` · PY-IMP-5 · `noqa: PLC0415` · Only Windows exposes volume ACL flags.
- `pdf_signer/core/windows_export.py:85` · PY-IMP-5 · `noqa: PLC0415` · Only Windows exposes this ctypes API.
- `pdf_signer/core/windows_export.py:86` · PY-IMP-5 · `noqa: PLC0415` · Only Windows provides CRT handle conversion.
- `pdf_signer/core/windows_export.py:107` · PY-IMP-5 · `noqa: PLC0415` · Only Windows exposes this ctypes API.
- `pdf_signer/library/db.py:20` · PY-NAME-3 · `noqa: N818` · The approved library design names this exception DbProblem.
- `pdf_signer/library/imaging.py:19` · PY-TYPE-4 · `type: ignore[call-overload]` · Qt accepts str and rejects the stub's bytes on this overload.
- `pdf_signer/library/imaging.py:85` · PY-TYPE-4 · `type: ignore[arg-type]` · Qt accepts str for the format in this binding.
- `pdf_signer/library/scan_source.py:26` · PY-IMP-5 · `noqa: PLC0415` · Probe AVIF support on demand.
- `pdf_signer/library/scan_source.py:31` · PY-IMP-5 · `noqa: PLC0415` · Probe the optional HEIF codec on demand.
- `pdf_signer/library/scan_source.py:177` · PY-IMP-5 · `noqa: PLC0415` · Load Pillow only for phone image decoding.
- `pdf_signer/library/scan_source.py:183` · PY-IMP-5 · `noqa: PLC0415` · Import only for HEIF decoding.
- `pdf_signer/library/transfer_io.py:42` · PY-ERR-8 · `noqa: TRY301` · Both regular file checks map to the same import error.
- `pdf_signer/library/transfer_io.py:49` · PY-ERR-8 · `noqa: TRY301` · Both regular file checks map to the same import error.
- `pdf_signer/themes.py:42` · PY-DEF-3 · `noqa: FBT003` · Qt's property value is positional-only.
- `pdf_signer/ui/convert_worker.py:54` · PY-LOG-3 · `noqa: LOG007` · Tracebacks can expose source paths.
- `pdf_signer/ui/form_editors.py:138` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/form_editors.py:158` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/icons.py:128` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/main_window.py:84` · PY-DEF-3 · `noqa: FBT003` · Keep Qt's positional flag.
- `pdf_signer/ui/main_window.py:100` · PY-TYPE-4 · `type: ignore[assignment]` · Keep the existing window action registry that shadows the Qt method.
- `pdf_signer/ui/main_window.py:271` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/main_window.py:276` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/main_window.py:280` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/open_events.py:34` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/overlay_items.py:104` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/page_item.py:38` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/page_item.py:48` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/page_item.py:53` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/page_item.py:58` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/page_item.py:68` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/page_view.py:70` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/page_view.py:81` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/page_view.py:140` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/page_view.py:150` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/page_view.py:157` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/page_view.py:164` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/page_view.py:171` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/page_view.py:184` · PY-NAME-6, PY-DEF-3 · `noqa: N802, FBT001` · Qt focus traversal override.
- `pdf_signer/ui/page_view.py:264` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/page_view.py:279` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/render_queue.py:146` · PY-ERR-8 · `noqa: TRY301` · Use the same render failure bookkeeping as a rasterization error.
- `pdf_signer/ui/render_queue.py:153` · PY-ERR-8 · `noqa: TRY301` · Use the same render failure bookkeeping as a rasterization error.
- `pdf_signer/ui/scan_dialog.py:286` · PY-ERR-8 · `noqa: TRY301` · Reuse the existing translated dialog warning path.
- `pdf_signer/ui/scan_preview.py:23` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/scan_view.py:55` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/scan_view.py:67` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/scan_view.py:73` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/scan_view.py:78` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/scan_view.py:84` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/search_bar.py:90` · PY-TYPE-4 · `type: ignore[override]` · Preserve the existing search navigation method that shadows QWidget.move.
- `pdf_signer/ui/settings_dialog.py:69` · PY-DEF-3 · `noqa: FBT003` · Qt's blockSignals argument is positional-only.
- `pdf_signer/ui/settings_dialog.py:71` · PY-DEF-3 · `noqa: FBT003` · Qt's blockSignals argument is positional-only.
- `pdf_signer/ui/settings_dialog.py:97` · PY-DEF-3 · `noqa: FBT003` · Qt's blockSignals argument is positional-only.
- `pdf_signer/ui/settings_dialog.py:102` · PY-DEF-3 · `noqa: FBT003` · Qt's blockSignals argument is positional-only.
- `pdf_signer/ui/share_worker.py:53` · PY-ERR-2 · `noqa: BLE001` · Recover at the worker boundary.
- `pdf_signer/ui/share_worker.py:63` · PY-ERR-2 · `noqa: BLE001` · Recover at the worker boundary.
- `pdf_signer/ui/signature_menu.py:109` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/signature_menu.py:116` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/signature_menu.py:120` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/signature_menu.py:127` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/signature_paint.py:33` · PY-TYPE-4 · `type: ignore[arg-type]` · Qt accepts str for the format in this binding.
- `pdf_signer/ui/signature_paint.py:49` · PY-TYPE-4 · `type: ignore[arg-type]` · Qt accepts str for the format in this binding.
- `pdf_signer/ui/signature_paint.py:109` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/text_editor.py:40` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/thumbnail_delegate.py:29` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/thumbnails.py:50` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/thumbnails.py:93` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/thumbnails.py:99` · PY-TYPE-4 · `type: ignore[override]` · Preserve the existing required role argument on this Qt callback.
- `pdf_signer/ui/toolbar_style.py:96` · PY-NAME-6 · `noqa: N802` · Qt override.
- `pdf_signer/ui/tools.py:111` · PY-TYPE-4 · `type: ignore[arg-type]` · Style controls supply their matching field name and value.
- `pdf_signer/ui/typed_dialog.py:160` · PY-ERR-8 · `noqa: TRY301` · Reuse the existing translated dialog warning path.
- `tests/ci_installed.py:25` · PY-SEC-2 · `noqa: S603` · Fixed tools and separate arguments.
- `tests/ci_screenshots.py:99` · PY-SEC-2 · `noqa: S603` · Fixed programs and script, path passed separately.
- `tests/ci_screenshots.py:191` · PY-IMP-5 · `noqa: PLC0415` · Isolate the home first.
- `tests/ci_screenshots.py:192` · PY-IMP-5 · `noqa: PLC0415` · Isolate the home first.
- `tests/ci_smoke_built.py:19` · PY-NAME-2 · `noqa: N802` · AppKit selector.
- `tests/ci_smoke_built.py:21` · PY-NAME-2 · `noqa: N802` · AppKit selector.
- `tests/ci_smoke_built.py:29` · PY-NAME-2 · `noqa: N802` · AppKit selector.
- `tests/ci_smoke_built.py:59` · PY-SEC-2 · `noqa: S603` · Fixed PowerShell script and environment input.
- `tests/ci_smoke_built.py:110` · PY-SEC-2 · `noqa: S603` · Executable and sample are separate arguments.
- `tests/ci_smoke_built.py:156` · PY-SEC-2 · `noqa: S603` · Installed executable and fixed helper arguments.
- `tests/real_process_tree.py:28` · PY-SEC-2 · `noqa: S603` · Fixed OS tools and test process IDs.
- `tests/scan_factory.py:30` · PY-SEC-1 · `noqa: S311` · Use a fixed seed for reproducible paper texture in tests.
- `tests/test_adversarial_bake.py:169` · PY-DES-5 · `noqa: PT017` · The test also permits direct success, so an exception is optional.
- `tests/test_adversarial_bake.py:170` · PY-DES-5 · `noqa: PT017` · The test also permits direct success, so an exception is optional.
- `tests/test_adversarial_bake.py:171` · PY-DES-5 · `noqa: PT017` · The test also permits direct success, so an exception is optional.
- `tests/test_bake_save.py:61` · PY-PRJ-3 · `noqa: RUF001` · Preserve the Cyrillic or typographic test data.
- `tests/test_ci_screenshots.py:22` · PY-SEC-2 · `noqa: S603` · Fixed script and separate test arguments.
- `tests/test_code_quality.py:13` · PY-SEC-2 · `noqa: S603` · Collect the local suite with fixed arguments.
- `tests/test_code_quality.py:45` · PY-SEC-2 · `noqa: S603` · Tool and arguments are fixed above.
- `tests/test_convert_libreoffice.py:56` · PY-SEC-1 · `noqa: S314` · Read the installed LibreOffice schema.
- `tests/test_editing_ui.py:50` · PY-DEF-2 · `noqa: PLR0915` · Keep this existing integration scenario and its ordered assertions together.
- `tests/test_editing_ui.py:103` · PY-PRJ-3 · `noqa: RUF001` · Preserve the Cyrillic or typographic test data.
- `tests/test_editing_ui.py:244` · PY-PRJ-3 · `noqa: RUF001` · Preserve the Cyrillic or typographic test data.
- `tests/test_editing_ui.py:245` · PY-PRJ-3 · `noqa: RUF001` · Preserve the Cyrillic or typographic test data.
- `tests/test_forms_write.py:23` · PY-PRJ-3 · `noqa: RUF001` · Exercise Cyrillic input.
- `tests/test_hand_fonts.py:29` · PY-PRJ-3 · `noqa: RUF001` · Preserve the Cyrillic or typographic test data.
- `tests/test_hand_fonts.py:32` · PY-PRJ-3 · `noqa: RUF001` · Preserve the Cyrillic or typographic test data.
- `tests/test_icons.py:245` · PY-SEC-2 · `noqa: S603` · Use the current interpreter and fixed pip arguments.
- `tests/test_library_adversarial.py:150` · PY-SEC-2 · `noqa: S603` · Fixed interpreter and test script.
- `tests/test_library_concurrency.py:46` · PY-SEC-2 · `noqa: S603` · Fixed Python probe and separate arguments.
- `tests/test_library_concurrency.py:47` · PY-SEC-2 · `noqa: S603` · Fixed Python probe and separate arguments.
- `tests/test_library_concurrency.py:93` · PY-TYPE-4 · `type: ignore[arg-type]` · The wrapper forwards the unchanged commit arguments.
- `tests/test_library_export_permissions.py:47` · PY-SEC-2 · `noqa: S603` · Resolved OS tool and separate arguments.
- `tests/test_library_export_permissions.py:63` · PY-SEC-2 · `noqa: S603` · Resolved OS tool and separate arguments.
- `tests/test_library_hostile_import.py:103` · PY-TYPE-4 · `type: ignore[attr-defined,unused-ignore]` · POSIX-only call, absent in the Windows typing view.
- `tests/test_library_hostile_import.py:120` · PY-TYPE-4 · `type: ignore[arg-type]` · spy forwards
- `tests/test_library_private_group.py:62` · PY-IMP-5 · `noqa: PLC0415` · Import POSIX-only modules after pytest applies the platform guard.
- `tests/test_library_private_group.py:63` · PY-IMP-5 · `noqa: PLC0415` · Import POSIX-only modules after pytest applies the platform guard.
- `tests/test_library_publish.py:153` · PY-SEC-2 · `noqa: S603` · Fixed Python probe with a separate path argument.
- `tests/test_library_storage_security.py:205` · PY-SEC-2 · `noqa: S603` · Run a fixed test probe with the current interpreter.
- `tests/test_library_store.py:204` · PY-SEC-3 · `noqa: S108` · This literal is test data and is never opened.
- `tests/test_library_transfer.py:240` · PY-TYPE-4 · `type: ignore[arg-type]` · Forward the exact injected arguments before simulating failure.
- `tests/test_links.py:63` · PY-SEC-3 · `noqa: S108` · This literal is test data and is never opened.
- `tests/test_open_document_cutout.py:21` · PY-DEF-2 · `noqa: PLR0915` · Keep this existing integration scenario and its ordered assertions together.
- `tests/test_open_document_cutout.py:76` · PY-TYPE-4 · `type: ignore[call-overload]` · Runtime Qt accepts str for the buffer format.
- `tests/test_overlay_model.py:40` · PY-PRJ-3 · `noqa: RUF001` · Preserve the Cyrillic or typographic test data.
- `tests/test_overlay_model.py:43` · PY-PRJ-3 · `noqa: RUF001` · Preserve the Cyrillic or typographic test data.
- `tests/test_overlay_model.py:61` · PY-PRJ-3 · `noqa: RUF001` · Preserve the Cyrillic or typographic test data.
- `tests/test_overlay_model.py:65` · PY-PRJ-3 · `noqa: RUF001` · Preserve the Cyrillic or typographic test data.
- `tests/test_overlay_model.py:95` · PY-PRJ-3 · `noqa: RUF001` · Preserve the Cyrillic or typographic test data.
- `tests/test_packaging_launcher.py:31` · PY-SEC-2 · `noqa: S603` · Fixed helper command.
- `tests/test_packaging_metadata.py:127` · PY-SEC-2 · `noqa: S603` · Fixed script and separate arguments.
- `tests/test_password_pdf.py:19` · PY-SEC-4 · `noqa: S105` · Synthetic fixture text used exclusively by tests.
- `tests/test_real_windows.py:35` · PY-SEC-2 · `noqa: S603` · Fixed mklink arguments and a separate working directory.
- `tests/test_render_typed.py:11` · PY-PRJ-3 · `noqa: RUF001` · Preserve the Cyrillic or typographic test data.
- `tests/test_render_typed.py:18` · PY-TYPE-4 · `type: ignore[arg-type]` · Qt accepts str for the PNG format.
- `tests/test_render_typed.py:36` · PY-TYPE-4 · `type: ignore[arg-type]` · Qt accepts str for the PNG format.
- `tests/test_render_typed.py:40` · PY-TYPE-4 · `type: ignore[arg-type]` · Qt accepts str for the PNG format.
- `tests/test_scan_ui.py:17` · PY-DEF-2 · `noqa: PLR0915` · Keep this existing integration scenario and its ordered assertions together.
- `tests/test_signature_bake.py:102` · PY-PRJ-3 · `noqa: RUF001` · Preserve the Cyrillic or typographic test data.
- `tests/test_signature_bake.py:131` · PY-TYPE-4 · `type: ignore[arg-type]` · Qt accepts str for the PNG format.
- `tests/test_signature_ui.py:84` · PY-PRJ-3 · `noqa: RUF001` · Preserve the Cyrillic or typographic test data.
- `tests/test_signature_ui.py:254` · PY-PRJ-3 · `noqa: RUF001` · Preserve the Cyrillic or typographic test data.
- `tests/test_tester_private_group.py:24` · PY-IMP-5 · `noqa: PLC0415` · Import POSIX-only modules after pytest applies the platform guard.
- `tests/test_tester_private_group.py:25` · PY-IMP-5 · `noqa: PLC0415` · Import POSIX-only modules after pytest applies the platform guard.
- `tests/test_tester_private_group.py:87` · PY-IMP-5 · `noqa: PLC0415` · Import POSIX-only modules after pytest applies the platform guard.
- `tests/test_thumbnail_panel.py:113` · PY-DEF-3 · `noqa: FBT003` · Qt receives the wheel inversion flag positionally.
- `tests/test_thumbnail_pixels.py:25` · PY-SEC-2 · `noqa: S603` · Run a fixed test probe with the current interpreter.
- `tests/test_viewer.py:235` · PY-DEF-3 · `noqa: FBT003` · Qt receives the wheel inversion flag positionally.
- `tests/test_whiteout_adversarial3.py:13` · PY-SEC-4 · `noqa: S105` · Synthetic fixture text used exclusively by tests.
- `tests/test_whiteout_side_channels.py:12` · PY-SEC-4 · `noqa: S105` · Synthetic fixture text used exclusively by tests.
- `tests/thumbnail_probe.py:99` · PY-DEF-3 · `noqa: FBT003` · Qt receives the wheel inversion flag positionally.
- `tests/thumbnail_probe.py:117` · PY-LOG-1 · `noqa: T201` · JSON on stdout is the thumbnail probe output consumed by pytest.
- `packaging/bundle_build.py:39` · PY-SEC-2 · `noqa: S603` · Tool arguments are passed separately.
- `packaging/check_pins.py:39` · PY-SEC-2 · `noqa: S603` · Run pip via the current interpreter.
