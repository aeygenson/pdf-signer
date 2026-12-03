# PDF Signer acceptance

The **CI matrix** is Linux, Windows x64 and macOS on Apple Silicon (macos-arm).
The **Package** smoke runs install the Windows installer and copy the macOS app from its disk
image. Linux exercises the source installer in CI. These are the checks for section 9 of
[the design](design.md#9-критерии-приёмки-как-проверяем).

| Criterion | Automated checks | Systems | Live check |
| --- | --- | --- | --- |
| 1. Open and scroll a 100+ page PDF | `tests/test_acceptance_viewer.py::test_open_and_scroll_120_pages` times the first render, a jump to page 110 and a ten-step scroll. | CI matrix | Scroll feel. |
| 2. Save filled form values | `tests/test_acceptance_forms.py::test_form_widget_values_survive_save_as` reads text, a checkbox and a choice from saved widgets. `tests/test_forms_ui.py::test_buttons_and_choice_editors_use_live_fields` exercises the interactive editors. | CI matrix | Form values in another viewer. |
| 3. Preserve overlay positions and sizes | `tests/test_acceptance_overlay_roundtrip.py::test_overlays_keep_pdf_position_and_size` reads Latin and Cyrillic text, date, check mark, and two people's signatures and initials from the PDF. | CI matrix | Overlay geometry in another viewer. |
| 4. Keep typed and scan-cut signatures across restart with transparent paper | `tests/test_acceptance_signatures.py::test_reopened_signatures_bake_with_transparent_paper` reloads a fresh library, checks image masks and compares saved pixels with the page background. | CI matrix | Transparency in another viewer. |
| 5. Place on rotated pages and persist page edits | `tests/test_acceptance_pages.py::test_rotated_placement_and_page_edits_survive_save` checks both quarter-turn orientations, then reopens after rotation and deletion. | CI matrix | Inspect rotated output in another viewer. |
| 6. Switch ru/en and light/dark live | `tests/test_i18n.py::test_catalogues` checks catalogue parity and literal translation calls. `tests/test_acceptance_i18n.py::test_language_and_theme_switch_in_existing_window` checks the window, settings, library and scan dialog while switching and opens the typed-signature dialog in each language. | CI matrix | Native controls and following the system appearance. |
| 7. Insert dates with the current format | `tests/test_acceptance_date.py::test_date_format_change_is_used_in_saved_pdf` checks ISO and the selected format with a fixed date. | CI matrix | Covered by automation. |
| 8. Preserve the original on Save As and on failed Save | `tests/test_editing_save_ui.py::test_save_as_and_prompts` checks source bytes after Save As. `tests/test_acceptance_save.py::test_failed_save_preserves_open_source` checks the source hash, cleanup and error after an in-place Save. `tests/test_save_failed_replace_ui.py::test_failed_replacement_keeps_target_and_says_failed` checks failure messaging in both languages. | CI matrix | Covered by automation. |
| 9. Test PDF writing, the library and background separation | `tests/test_bake_save.py::test_baked_positions_redaction_and_subset`, `tests/test_library_store.py::test_mutations_and_restart`, and `tests/test_from_scan.py::test_scan_separates_ink_and_handles_four_independent_cuts`. | CI matrix | Covered by automation. |
| 10. Open Cyrillic DOCX and ODT and save a signed PDF | `tests/test_acceptance_office.py::test_writer_document_opens_and_saves_signed_pdf` checks live LibreOffice conversion, the signed name, PDF text and source hash. `tests/test_convert_libreoffice.py::test_real_writer_conversion_can_be_searched_and_signed` embeds a signature image. `tests/test_convert_ui_missing.py::test_missing_converter_shows_install_hint_without_launching_job` covers missing converters. | CI matrix | Word and Pages where installed. |
| 11. Register the installed application | `tests/test_acceptance_install_linux.py::test_install_sh_registers_clean_profile` checks an isolated real install. `tests/test_packaging_metadata.py::test_macos_plist_lists_alternate_handlers` checks generated metadata. `tests/ci_smoke_built.py` exercises the built app and calls `tests/ci_installed.py` to check the Windows registry and installed macOS plist. | Linux CI and Windows/macOS Package. Metadata tests run across the CI matrix. | Menu and Open With entries, first launch, and native handoff. |
| PDF export to Word, Excel, Writer and Calc (3.10) | `tests/test_export_extract.py` reads all four formats back. Export tests cover resource limits, cancellation, source identity and atomic writing. Screenshot CI captures the export dialog in light and dark. `tests/ci_smoke_built.py` exports DOCX and XLSX with the frozen app. | CI matrix and Windows/macOS Package | Check an edited PDF in Word, Excel, LibreOffice and Google Docs/Sheets. |
| Text copy (3.1) | `tests/test_pagetext.py` and `tests/test_text_select_ui.py` cover mixed Latin and Cyrillic text, rotation, zoom, links, form and overlay priority, and whiteout masking. Screenshot CI captures the text selection in light and dark. | CI matrix | Paste text from a real PDF into a text editor. |
| Area copy (3.3) | `tests/test_area.py` and `tests/test_area_tool_ui.py` verify PNG pixels, unsaved overlays, rotation, and the 25 MP and 12,000 px caps. Screenshot CI captures the area tool in light and dark. | CI matrix | Paste a region with an unsaved signature into an image editor. |

To run the Linux installer check locally, set `CI=true` and run
`python -m pytest -q tests/test_acceptance_install_linux.py --durations=1` as a regular user.
CI enables the check on Linux and requires LibreOffice in the full matrix.

## Residual risks

Whiteout is a visual cover, not redaction. A user who changes or removes a file in the split
second between verification and replacement can still race a save. A process stopped immediately
after replacement may leave a saved file without confirmation. A library edit can be rejected
when two app instances write to the library at the same instant. Render timing and PyMuPDF
read-back complement the live checks in other viewers.
If someone else changes the destination's Windows permissions during the seconds an export
overwrites it, the new file gets the permissions captured at the start of the export.
Copying text omits characters intersecting current whiteouts. An undo or other user action
immediately before copying can change which whiteouts are active. A single MuPDF text extraction
or render on a hostile page can still stall the viewer while the library call completes.

## Live checklist

- Drag across lines in a real PDF, copy and paste into a text editor. Check the line breaks
  and that a covered word is omitted. Repeat with Cmd+C on macOS.
- Use Select area over an unsaved signature and paste into an image editor. Check the
  signature, image orientation and paper colours on Linux, Windows and macOS.

- Export an edited text PDF in all four formats. Open the results in Word, Excel and LibreOffice,
  then import them in Google Docs and Sheets. Check the approximate layout, signature and typed text
  in word-processing files and the table cells in spreadsheets.

Use only a build from the project's canonical repository at a commit a maintainer reviewed, as
described in [install.md](install.md). Do not apply the SmartScreen or Gatekeeper steps below to
a download from any other source.

### Windows

- Start the unsigned installer and the app through **More info → Run anyway** if SmartScreen prompts. Setup completes and Start shows PDF Signer.
- Choose **Open with → PDF Signer** for PDF, DOCX and ODT. Each opens. Double-click opens it in PDF Signer when you have selected PDF Signer as the default.
- Open the filled and signed PDFs in Firefox and Acrobat. Form values appear, marks and signatures retain their positions and sizes, and the paper remains transparent.
- Scroll a 100+ page PDF using the wheel and scrollbar. Pages keep up without visible stutter.
- If Word is installed, open a Cyrillic DOCX and save a signed PDF. Cyrillic survives and the original is unchanged.
- Share a saved PDF by mail. The default client opens a draft with the PDF attached.
- Uninstall from Installed apps. The app is removed and user settings and signatures remain.

### macOS

- Copy the app to Applications and use **Open** or **Open Anyway** if Gatekeeper prompts. The app starts.
- Choose PDF Signer in Finder's **Open With** for PDF, DOCX and ODT, then drop a PDF onto the Dock icon. Each document opens.
- Open filled, signed and rotated output in Preview. Form values, placement, size, transparency and rotation match PDF Signer.
- Scroll a 100+ page PDF on the trackpad. Pages keep up without visible stutter.
- If Pages is installed, open a Cyrillic document with the Pages converter. Cyrillic survives conversion and the signed PDF saves.
- Share a saved PDF using Apple Mail. A compose window opens with the PDF attached.
- Toggle light, dark and system themes and switch ru/en. The running window updates and system mode follows macOS appearance.

### Linux

- Run `./install.sh` as a clean regular user. PDF Signer appears in the app menu and the file manager's **Open With** for PDF, DOCX and ODT.
- Open filled, signed and rotated output in Firefox and Okular. Values, positions, sizes, transparency and rotation match PDF Signer.
- Scroll a 100+ page PDF using the wheel and scrollbar. Pages keep up without visible stutter.
- Share a saved PDF via xdg-email with a supported default client. A draft opens with the PDF attached.
- With KDE Connect installed and a paired device reachable, open Share. The device appears as a destination.
