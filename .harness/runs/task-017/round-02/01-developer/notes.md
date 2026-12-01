# Task 017, developer round 2

## Read

- Task design, parent design sections 9 and 10, Python guidelines and legacy table, task 004 human decision, and task 017 round 1 decisions and review handoffs.
- Save, document switching and close paths, existing post-commit UI and filesystem tests, and the private-group test diff.

## Changed

- `pdf_signer/ui/save_actions.py` handles native MuPDF errors in all three post-save handlers. When document switching fails before the new document is installed, a cleanup error logs its type and the original error still reaches the translated saved-file warning.
- `tests/test_save_native_error_ui.py` exercises a real save and document switch with native MuPDF and OS errors. It checks that cleanup is attempted, the previous document remains active, exactly one saved warning appears, and the committed PDF can be opened.
- Round 2 adds no skips or suppressions. The existing private-group guard skips Windows because the assertions need POSIX account and group APIs. Its two deferred imports preserve Windows collection.

## Verification

- Before the fix, `python -m pytest -q --tb=short tests/test_save_native_error_ui.py` failed twice. The native switch error escaped directly and the cleanup error masked the OS switch error.
- After the fix, `python -m pytest -q tests/test_save_native_error_ui.py tests/test_save_after_commit_ui.py tests/test_save_failed_replace_ui.py tests/test_fsutil_post_commit.py` passed all 19 cases. Review the single saved warning when both viewer reset and cleanup raise.
- `QT_QPA_PLATFORM=offscreen PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra` passed on Linux with 926 passed and 19 skipped in 165.35 seconds. The suite ran Ruff, mypy for Linux, Windows and macOS, and the 200-character node-ID check. Skips reflect native platform requirements, unavailable network namespaces and the opt-in desktop run.
- `ruff check pdf_signer tests packaging`, `ruff format --check pdf_signer tests packaging`, and `git diff --check` passed. The largest Python files have 300 lines.
- `python -m pip wheel --no-deps --no-build-isolation --no-index` built the wheel. An isolated install ran the actual application entry point offscreen, opened the sample PDF and saved its path to recent files.

## Open

- Remote CI on Linux, Windows and macOS ARM and Package/PyInstaller smoke on Windows and macOS ARM await the orchestrator. Round 1 human approval assigns the local wheel smoke to Linux, where the project ships no PyInstaller installer.

## Noticed, not touched

- `tests/test_library_private_group.py:60` checks for Windows after test setup. Security noted the ordering in round 1. The round 1 architect's rejection requested the post-save fix only.

## Remaining suppressions

The inventory has 172 locations. The legacy PY-DEF-4 exception also remains documented because callers rely on `Library()` completing SQLite load, migration and recovery before returning.

- `pdf_signer/core/convert_archive.py:46` · `noqa: S314` · PY-SEC-1: The target rejects DTDs and input is bounded.
- `pdf_signer/core/convert_types.py:19` · `noqa: N818` · PY-NAME-3: Approved cancellation interface.
- `pdf_signer/core/convert_types.py:23` · `noqa: N818` · PY-NAME-3: Approved converter interface.
- `pdf_signer/core/datefmt.py:37` · `noqa: RUF001` · PY-PRJ-3: Accept Cyrillic date tokens.
- `pdf_signer/core/directory_lock.py:23` · `noqa: PLC0415` · PY-IMP-5: POSIX provides directory flock.
- `pdf_signer/core/directory_lock.py:46` · `noqa: PLC0415` · PY-IMP-5: Named mutexes are Windows-only.
- `pdf_signer/core/document.py:100` · `noqa: TRY301` · PY-ERR-8: Share the open failure cleanup.
- `pdf_signer/core/document.py:102` · `noqa: TRY301` · PY-ERR-8: Share the open failure cleanup.
- `pdf_signer/core/fsutil.py:21` · `noqa: PLC0415` · PY-IMP-5: POSIX-only module used on the POSIX branch.
- `pdf_signer/core/fsutil.py:22` · `noqa: PLC0415` · PY-IMP-5: POSIX-only module used on the POSIX branch.
- `pdf_signer/core/fsutil.py:188` · `noqa: PTH105` · PY-STYLE-8: Keep the existing replacement call at the commit boundary.
- `pdf_signer/core/office/word_guard.py:88` · `noqa: FBT003` · PY-DEF-3: Expat takes the final-input flag positionally.
- `pdf_signer/core/platform.py:64` · `noqa: PLC0415` · PY-IMP-5: The kernel process query is Windows-only.
- `pdf_signer/core/platform.py:83` · `noqa: PLC0415` · PY-IMP-5: Only Windows provides the registry API.
- `pdf_signer/core/share/host_env.py:40` · `noqa: S606` · PY-SEC-2: Share targets supply fixed URLs.
- `pdf_signer/core/share/macos_bridge.py:71` · `noqa: BLE001` · PY-ERR-2: Isolate untyped native failures at the dispatch boundary.
- `pdf_signer/core/share/macos_bridge.py:81` · `noqa: BLE001` · PY-ERR-2: Native scheduling failure is reported to the worker.
- `pdf_signer/core/share/macos_bridge.py:107` · `noqa: ANN401` · PY-TYPE-3: Untyped NSURL boundary.
- `pdf_signer/core/share/runner.py:69` · `noqa: S603` · PY-SEC-2: Caller supplies argv without a shell.
- `pdf_signer/core/share/runner.py:160` · `noqa: S603` · PY-SEC-2: Backend supplies an argument list without a shell.
- `pdf_signer/core/share/runner.py:190` · `noqa: S603` · PY-SEC-2: Backend supplies an argument list without a shell.
- `pdf_signer/core/share/service.py:80` · `noqa: BLE001` · PY-ERR-2: Guard the backend at the share worker boundary.
- `pdf_signer/core/whiteout.py:21` · `noqa: N818` · PY-NAME-3: Preserve the existing exception name used by the save flow.
- `pdf_signer/core/whiteout.py:285` · `type: ignore[no-any-return]` · PY-TYPE-4: PyMuPDF leaves the serialized bytes return untyped.
- `pdf_signer/core/windows_export.py:27` · `noqa: PLC0415` · PY-IMP-5: Only Windows exposes this ctypes API.
- `pdf_signer/core/windows_export.py:39` · `noqa: S603` · PY-SEC-2: Fixed OS tool with separate arguments.
- `pdf_signer/core/windows_export.py:54` · `noqa: PLC0415` · PY-IMP-5: Only Windows exposes volume ACL flags.
- `pdf_signer/core/windows_export.py:85` · `noqa: PLC0415` · PY-IMP-5: Only Windows exposes this ctypes API.
- `pdf_signer/core/windows_export.py:86` · `noqa: PLC0415` · PY-IMP-5: Only Windows provides CRT handle conversion.
- `pdf_signer/core/windows_export.py:107` · `noqa: PLC0415` · PY-IMP-5: Only Windows exposes this ctypes API.
- `pdf_signer/library/db.py:20` · `noqa: N818` · PY-NAME-3: The approved library design names this exception DbProblem.
- `pdf_signer/library/imaging.py:19` · `type: ignore[call-overload]` · PY-TYPE-4: Qt accepts str and rejects the stub's bytes on this overload.
- `pdf_signer/library/imaging.py:85` · `type: ignore[arg-type]` · PY-TYPE-4: Qt accepts str for the format in this binding.
- `pdf_signer/library/scan_source.py:26` · `noqa: PLC0415` · PY-IMP-5: Probe AVIF support on demand.
- `pdf_signer/library/scan_source.py:31` · `noqa: PLC0415` · PY-IMP-5: Probe the optional HEIF codec on demand.
- `pdf_signer/library/scan_source.py:177` · `noqa: PLC0415` · PY-IMP-5: Load Pillow only for phone image decoding.
- `pdf_signer/library/scan_source.py:183` · `noqa: PLC0415` · PY-IMP-5: Import only for HEIF decoding.
- `pdf_signer/library/transfer_io.py:42` · `noqa: TRY301` · PY-ERR-8: Both regular file checks map to the same import error.
- `pdf_signer/library/transfer_io.py:49` · `noqa: TRY301` · PY-ERR-8: Both regular file checks map to the same import error.
- `pdf_signer/themes.py:42` · `noqa: FBT003` · PY-DEF-3: Qt's property value is positional-only.
- `pdf_signer/ui/convert_worker.py:54` · `noqa: LOG007` · PY-LOG-3: Tracebacks can expose source paths.
- `pdf_signer/ui/form_editors.py:138` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/form_editors.py:158` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/icons.py:128` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/main_window.py:84` · `noqa: FBT003` · PY-DEF-3: Keep Qt's positional flag.
- `pdf_signer/ui/main_window.py:100` · `type: ignore[assignment]` · PY-TYPE-4: Keep the existing window action registry that shadows the Qt method.
- `pdf_signer/ui/main_window.py:271` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/main_window.py:276` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/main_window.py:280` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/open_events.py:34` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/overlay_items.py:104` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/page_item.py:38` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/page_item.py:48` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/page_item.py:53` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/page_item.py:58` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/page_item.py:68` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/page_view.py:70` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/page_view.py:81` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/page_view.py:140` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/page_view.py:150` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/page_view.py:157` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/page_view.py:164` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/page_view.py:171` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/page_view.py:184` · `noqa: N802, FBT001` · PY-NAME-6, PY-DEF-3: Qt focus traversal override.
- `pdf_signer/ui/page_view.py:264` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/page_view.py:279` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/render_queue.py:146` · `noqa: TRY301` · PY-ERR-8: Use the same render failure bookkeeping as a rasterization error.
- `pdf_signer/ui/render_queue.py:153` · `noqa: TRY301` · PY-ERR-8: Use the same render failure bookkeeping as a rasterization error.
- `pdf_signer/ui/scan_dialog.py:286` · `noqa: TRY301` · PY-ERR-8: Reuse the existing translated dialog warning path.
- `pdf_signer/ui/scan_preview.py:23` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/scan_view.py:55` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/scan_view.py:67` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/scan_view.py:73` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/scan_view.py:78` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/scan_view.py:84` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/search_bar.py:90` · `type: ignore[override]` · PY-TYPE-4: Preserve the existing search navigation method that shadows QWidget.move.
- `pdf_signer/ui/settings_dialog.py:69` · `noqa: FBT003` · PY-DEF-3: Qt's blockSignals argument is positional-only.
- `pdf_signer/ui/settings_dialog.py:71` · `noqa: FBT003` · PY-DEF-3: Qt's blockSignals argument is positional-only.
- `pdf_signer/ui/settings_dialog.py:97` · `noqa: FBT003` · PY-DEF-3: Qt's blockSignals argument is positional-only.
- `pdf_signer/ui/settings_dialog.py:102` · `noqa: FBT003` · PY-DEF-3: Qt's blockSignals argument is positional-only.
- `pdf_signer/ui/share_worker.py:53` · `noqa: BLE001` · PY-ERR-2: Recover at the worker boundary.
- `pdf_signer/ui/share_worker.py:63` · `noqa: BLE001` · PY-ERR-2: Recover at the worker boundary.
- `pdf_signer/ui/signature_menu.py:109` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/signature_menu.py:116` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/signature_menu.py:120` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/signature_menu.py:127` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/signature_paint.py:33` · `type: ignore[arg-type]` · PY-TYPE-4: Qt accepts str for the format in this binding.
- `pdf_signer/ui/signature_paint.py:49` · `type: ignore[arg-type]` · PY-TYPE-4: Qt accepts str for the format in this binding.
- `pdf_signer/ui/signature_paint.py:109` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/text_editor.py:40` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/thumbnail_delegate.py:29` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/thumbnails.py:50` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/thumbnails.py:93` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/thumbnails.py:99` · `type: ignore[override]` · PY-TYPE-4: Preserve the existing required role argument on this Qt callback.
- `pdf_signer/ui/toolbar_style.py:96` · `noqa: N802` · PY-NAME-6: Qt override.
- `pdf_signer/ui/tools.py:111` · `type: ignore[arg-type]` · PY-TYPE-4: Style controls supply their matching field name and value.
- `pdf_signer/ui/typed_dialog.py:160` · `noqa: TRY301` · PY-ERR-8: Reuse the existing translated dialog warning path.
- `tests/ci_installed.py:25` · `noqa: S603` · PY-SEC-2: Fixed tools and separate arguments.
- `tests/ci_screenshots.py:99` · `noqa: S603` · PY-SEC-2: Fixed programs and script, path passed separately.
- `tests/ci_screenshots.py:191` · `noqa: PLC0415` · PY-IMP-5: Isolate the home first.
- `tests/ci_screenshots.py:192` · `noqa: PLC0415` · PY-IMP-5: Isolate the home first.
- `tests/ci_smoke_built.py:19` · `noqa: N802` · PY-NAME-2: AppKit selector.
- `tests/ci_smoke_built.py:21` · `noqa: N802` · PY-NAME-2: AppKit selector.
- `tests/ci_smoke_built.py:29` · `noqa: N802` · PY-NAME-2: AppKit selector.
- `tests/ci_smoke_built.py:59` · `noqa: S603` · PY-SEC-2: Fixed PowerShell script and environment input.
- `tests/ci_smoke_built.py:110` · `noqa: S603` · PY-SEC-2: Executable and sample are separate arguments.
- `tests/ci_smoke_built.py:156` · `noqa: S603` · PY-SEC-2: Installed executable and fixed helper arguments.
- `tests/real_process_tree.py:28` · `noqa: S603` · PY-SEC-2: Fixed OS tools and test process IDs.
- `tests/scan_factory.py:30` · `noqa: S311` · PY-SEC-1: Use a fixed seed for reproducible paper texture in tests.
- `tests/test_adversarial_bake.py:169` · `noqa: PT017` · PY-DES-5: The test also permits direct success, so an exception is optional.
- `tests/test_adversarial_bake.py:170` · `noqa: PT017` · PY-DES-5: The test also permits direct success, so an exception is optional.
- `tests/test_adversarial_bake.py:171` · `noqa: PT017` · PY-DES-5: The test also permits direct success, so an exception is optional.
- `tests/test_bake_save.py:61` · `noqa: RUF001` · PY-PRJ-3: Preserve the Cyrillic or typographic test data.
- `tests/test_ci_screenshots.py:22` · `noqa: S603` · PY-SEC-2: Fixed script and separate test arguments.
- `tests/test_code_quality.py:13` · `noqa: S603` · PY-SEC-2: Collect the local suite with fixed arguments.
- `tests/test_code_quality.py:45` · `noqa: S603` · PY-SEC-2: Tool and arguments are fixed above.
- `tests/test_convert_libreoffice.py:56` · `noqa: S314` · PY-SEC-1: Read the installed LibreOffice schema.
- `tests/test_editing_ui.py:50` · `noqa: PLR0915` · PY-DEF-2: Keep this existing integration scenario and its ordered assertions together.
- `tests/test_editing_ui.py:103` · `noqa: RUF001` · PY-PRJ-3: Preserve the Cyrillic or typographic test data.
- `tests/test_editing_ui.py:244` · `noqa: RUF001` · PY-PRJ-3: Preserve the Cyrillic or typographic test data.
- `tests/test_editing_ui.py:245` · `noqa: RUF001` · PY-PRJ-3: Preserve the Cyrillic or typographic test data.
- `tests/test_forms_write.py:23` · `noqa: RUF001` · PY-PRJ-3: Exercise Cyrillic input.
- `tests/test_hand_fonts.py:29` · `noqa: RUF001` · PY-PRJ-3: Preserve the Cyrillic or typographic test data.
- `tests/test_hand_fonts.py:32` · `noqa: RUF001` · PY-PRJ-3: Preserve the Cyrillic or typographic test data.
- `tests/test_icons.py:245` · `noqa: S603` · PY-SEC-2: Use the current interpreter and fixed pip arguments.
- `tests/test_library_adversarial.py:150` · `noqa: S603` · PY-SEC-2: Fixed interpreter and test script.
- `tests/test_library_concurrency.py:46` · `noqa: S603` · PY-SEC-2: Fixed Python probe and separate arguments.
- `tests/test_library_concurrency.py:47` · `noqa: S603` · PY-SEC-2: Fixed Python probe and separate arguments.
- `tests/test_library_concurrency.py:93` · `type: ignore[arg-type]` · PY-TYPE-4: The wrapper forwards the unchanged commit arguments.
- `tests/test_library_export_permissions.py:47` · `noqa: S603` · PY-SEC-2: Resolved OS tool and separate arguments.
- `tests/test_library_export_permissions.py:63` · `noqa: S603` · PY-SEC-2: Resolved OS tool and separate arguments.
- `tests/test_library_hostile_import.py:103` · `type: ignore[attr-defined,unused-ignore]` · PY-TYPE-4: POSIX-only call, absent in the Windows typing view.
- `tests/test_library_hostile_import.py:120` · `type: ignore[arg-type]` · PY-TYPE-4: spy forwards
- `tests/test_library_private_group.py:62` · `noqa: PLC0415` · PY-IMP-5: Import POSIX-only modules after pytest applies the platform guard.
- `tests/test_library_private_group.py:63` · `noqa: PLC0415` · PY-IMP-5: Import POSIX-only modules after pytest applies the platform guard.
- `tests/test_library_publish.py:153` · `noqa: S603` · PY-SEC-2: Fixed Python probe with a separate path argument.
- `tests/test_library_storage_security.py:205` · `noqa: S603` · PY-SEC-2: Run a fixed test probe with the current interpreter.
- `tests/test_library_store.py:204` · `noqa: S108` · PY-SEC-3: This literal is test data and is never opened.
- `tests/test_library_transfer.py:240` · `type: ignore[arg-type]` · PY-TYPE-4: Forward the exact injected arguments before simulating failure.
- `tests/test_links.py:63` · `noqa: S108` · PY-SEC-3: This literal is test data and is never opened.
- `tests/test_open_document_cutout.py:21` · `noqa: PLR0915` · PY-DEF-2: Keep this existing integration scenario and its ordered assertions together.
- `tests/test_open_document_cutout.py:76` · `type: ignore[call-overload]` · PY-TYPE-4: Runtime Qt accepts str for the buffer format.
- `tests/test_overlay_model.py:40` · `noqa: RUF001` · PY-PRJ-3: Preserve the Cyrillic or typographic test data.
- `tests/test_overlay_model.py:43` · `noqa: RUF001` · PY-PRJ-3: Preserve the Cyrillic or typographic test data.
- `tests/test_overlay_model.py:61` · `noqa: RUF001` · PY-PRJ-3: Preserve the Cyrillic or typographic test data.
- `tests/test_overlay_model.py:65` · `noqa: RUF001` · PY-PRJ-3: Preserve the Cyrillic or typographic test data.
- `tests/test_overlay_model.py:95` · `noqa: RUF001` · PY-PRJ-3: Preserve the Cyrillic or typographic test data.
- `tests/test_packaging_launcher.py:31` · `noqa: S603` · PY-SEC-2: Fixed helper command.
- `tests/test_packaging_metadata.py:127` · `noqa: S603` · PY-SEC-2: Fixed script and separate arguments.
- `tests/test_password_pdf.py:19` · `noqa: S105` · PY-SEC-4: Synthetic fixture text used exclusively by tests.
- `tests/test_real_windows.py:35` · `noqa: S603` · PY-SEC-2: Fixed mklink arguments and a separate working directory.
- `tests/test_render_typed.py:11` · `noqa: RUF001` · PY-PRJ-3: Preserve the Cyrillic or typographic test data.
- `tests/test_render_typed.py:18` · `type: ignore[arg-type]` · PY-TYPE-4: Qt accepts str for the PNG format.
- `tests/test_render_typed.py:36` · `type: ignore[arg-type]` · PY-TYPE-4: Qt accepts str for the PNG format.
- `tests/test_render_typed.py:40` · `type: ignore[arg-type]` · PY-TYPE-4: Qt accepts str for the PNG format.
- `tests/test_scan_ui.py:17` · `noqa: PLR0915` · PY-DEF-2: Keep this existing integration scenario and its ordered assertions together.
- `tests/test_signature_bake.py:102` · `noqa: RUF001` · PY-PRJ-3: Preserve the Cyrillic or typographic test data.
- `tests/test_signature_bake.py:131` · `type: ignore[arg-type]` · PY-TYPE-4: Qt accepts str for the PNG format.
- `tests/test_signature_ui.py:84` · `noqa: RUF001` · PY-PRJ-3: Preserve the Cyrillic or typographic test data.
- `tests/test_signature_ui.py:254` · `noqa: RUF001` · PY-PRJ-3: Preserve the Cyrillic or typographic test data.
- `tests/test_tester_private_group.py:24` · `noqa: PLC0415` · PY-IMP-5: Import POSIX-only modules after pytest applies the platform guard.
- `tests/test_tester_private_group.py:25` · `noqa: PLC0415` · PY-IMP-5: Import POSIX-only modules after pytest applies the platform guard.
- `tests/test_tester_private_group.py:87` · `noqa: PLC0415` · PY-IMP-5: Import POSIX-only modules after pytest applies the platform guard.
- `tests/test_thumbnail_panel.py:113` · `noqa: FBT003` · PY-DEF-3: Qt receives the wheel inversion flag positionally.
- `tests/test_thumbnail_pixels.py:25` · `noqa: S603` · PY-SEC-2: Run a fixed test probe with the current interpreter.
- `tests/test_viewer.py:235` · `noqa: FBT003` · PY-DEF-3: Qt receives the wheel inversion flag positionally.
- `tests/test_whiteout_adversarial3.py:13` · `noqa: S105` · PY-SEC-4: Synthetic fixture text used exclusively by tests.
- `tests/test_whiteout_side_channels.py:12` · `noqa: S105` · PY-SEC-4: Synthetic fixture text used exclusively by tests.
- `tests/thumbnail_probe.py:99` · `noqa: FBT003` · PY-DEF-3: Qt receives the wheel inversion flag positionally.
- `tests/thumbnail_probe.py:117` · `noqa: T201` · PY-LOG-1: JSON on stdout is the thumbnail probe output consumed by pytest.
- `packaging/bundle_build.py:39` · `noqa: S603` · PY-SEC-2: Tool arguments are passed separately.
- `packaging/check_pins.py:39` · `noqa: S603` · PY-SEC-2: Run pip via the current interpreter.
