Architect review, round 2: approved.

Read: pdf_signer/ui/save_actions.py and tests/test_save_native_error_ui.py. I did not run the tests.

- The issue from the previous architect review is closed. `_POST_SAVE_ERRORS` now includes `pymupdf.mupdf.FzErrorBase`. It covers `PdfDocument.open`, `set_document` and the settings/recent step. Each of these shows the "file saved" warning (`save.saved_title` with `save.after_error`) and never "save failed".
- If `set_document` fails and the window did not take the new document, the cleanup `saved.close()` is guarded. A failure there is logged and no longer hides the warning.
- The new test covers a native error and an OSError after commit. It asserts the warning icon, title and text, that the old document is kept, and that the saved file is valid.
- Small note: `PdfOpenError` after commit shows `save.reload_failed` under the same "saved" title. This is consistent with the design.
