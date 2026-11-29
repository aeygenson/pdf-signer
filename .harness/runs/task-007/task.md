PDF Signer, task 7: fill AcroForm forms (docs/design.md 3.2, section 9 item 2, section 10 item 7).

Why: many everyday documents (rental contracts, school and bank forms) are PDFs with form fields. The user wants to type straight into those fields, save, and see the values in any other PDF program.

Source of truth: docs/design.md 3.2, 4, 8a, 9 (item 2); docs/architecture.md; docs/python-guidelines.md (all rules; the ruff/mypy gate must stay clean). Tasks 1-6 are done and merged. Build on them and do not restructure them (overlays, undo, save, page operations, share).

## What the user gets
1. When a PDF has AcroForm fields, the fields are highlighted on the page, with a light tint that works in both light and dark themes. A toolbar/View toggle turns the highlight off.
2. Clicking a field edits it right on the page:
   - text: single and multi-line, max length respected;
   - check box and radio button (one choice per group);
   - combo box (drop-down, editable if the field allows it) and list box.
   Latin and Cyrillic text must both work.
3. "Next field" (Tab) and "Previous field" (Shift+Tab) follow the document's field order across pages and scroll the field into view.
4. Form edits are part of the existing undo/redo and the unsaved-changes counter, the same way overlay edits are.
5. Save / Save as writes the values into the fields themselves, so the form stays a form. Firefox (pdf.js) and Okular must show the values, including Cyrillic. That means correct appearance streams and fonts, not only /V. The existing atomic save and "the original does not change on Save as" rules still hold.
6. "Make flat" (Save-as option or a File menu action) turns the fields into ordinary page content and removes them. The result looks the same as before. Overlays (text, date, signatures, whiteout) still bake as today, and they are drawn above flattened fields.
7. Fields that are read-only stay read-only (shown, not editable). Hidden fields stay hidden.

## Out of scope / must not happen
- XFA forms: no support. Show a translated message ("this form uses XFA; fields cannot be filled here"). The document can still be viewed and overlays still work.
- Never run JavaScript from the PDF: no calculate/format/validate/keystroke actions. Leave existing JS in the file untouched unless flattening removes it together with the fields.
- Digital signature fields (/Sig): never edit them. Show them, do not invalidate them more than any save does, and keep them as they are when saving. Warn the user before saving a document that has a filled (signed) /Sig field, because saving breaks that signature.
- No creating new fields, no field designer, no form submission or URL actions.
- No new runtime dependency without asking.

## Rules
- Form logic goes in a Qt-free core module (for example core/forms.py, split if it passes 300 lines). It reads the fields (name, type, page, rect, flags, options, value, tab order), applies edits, and writes or flattens them. The UI only presents it. Tests must not need a display for the core part.
- Page operations from task 2 (rotate/delete pages) must keep working on form PDFs. Rotated pages: the highlight and the editor sit exactly on the field. Deleting a page with fields removes them cleanly, with no dangling widgets in the saved file.
- Encrypted/password PDFs (existing password dialog) with forms: filling works if the document permits it. Otherwise fields are read-only, with a translated hint.
- Fonts: when a field's own font cannot show the typed characters (for example Cyrillic in Helvetica), use the bundled font from core/fonts.py for the appearance. Record what is done in design notes.
- Logs: field type/count only. Never field values or names (they are personal data; PY-LOG-3).
- Files <= 300 lines, all strings ru and en, ruff/mypy gate clean.

## Acceptance (tests plus the user's live check)
- Tests build form PDFs in code (PyMuPDF), with text (single/multi-line/max length/read-only), checkbox, radio group, combo (editable and not), list box, a /Sig field, on normal and rotated pages. Check that:
  - each field type is read correctly;
  - edits are written; reopening the file gives the same values;
  - Cyrillic and Latin round-trip and an appearance stream exists;
  - undo/redo works for field edits;
  - tab order is correct;
  - after flattening there are no widgets/AcroForm fields and the page renders the same as before (pixel comparison with a small tolerance);
  - a page with fields can be deleted;
  - an XFA-only document shows the message;
  - JavaScript is not executed;
  - the /Sig field is left unchanged and the warning is triggered.
- Put a small sample form PDF (made by a script in the repo, no personal data) in tests/fixtures or examples for the live check.
- The user's live check on KDE/Wayland: open the sample form, fill text (Cyrillic and Latin), tick a box, choose a radio and a list value, Tab through the fields, save, open the file in Firefox and Okular and see the values; then "Make flat", reopen, and see the fields are gone and the text is still visible.
