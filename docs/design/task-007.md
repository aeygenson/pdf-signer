# task-007: AcroForm forms (fill, save, make flat)

Source: `docs/design.md` 3.2, 4, 8а, 9 (item 2), 10 (item 7); `docs/architecture.md`;
`docs/python-guidelines.md`. Builds on tasks 1-6; nothing there is restructured.

## Goal
A PDF with AcroForm fields shows them with a light tint. The user clicks a field and types
on the page (text, check box, radio, combo, list), moves with Tab / Shift+Tab, and undoes
or redoes like any other edit. Save and Save as write the values into the fields themselves
(correct appearance streams, Cyrillic works in Firefox/Okular). "Save flattened copy as…"
turns every field into ordinary page content and removes the fields.

## Out of scope
XFA (message only); running any PDF JavaScript; editing /Sig fields; creating fields or a
field designer; form submit / URL / reset actions and push buttons; rich-text field
formatting (plain text is written, `/RV` dropped on edit); password-flagged and
file-select text fields (shown, read-only); a new runtime dependency; changes to overlay,
undo, page-operation, share code beyond the hooks listed under Changes.

## Decisions (made by the architect; recommended, no answer needed)
1. **Form edits are applied to the live in-memory `pymupdf.Document`** (never to the file on
   disk) by our own xref-level writer. MuPDF then renders the new value, and `export_bytes()`
   already carries it. The overlay model is untouched. Undo writes the old value back.
2. **We never call MuPDF field APIs that can fire JS** (`Widget.update()`, `field_value =`,
   `pdf_set_field_value`). Reading uses `page.widgets()`; writing uses `xref_set_key`,
   `update_stream`. Nothing in the file is executed or removed (except flatten, below).
3. **Make flat is a save variant**, not an in-memory change: File → "Save flattened copy as…"
   runs Save as with `flatten=True`, default name `<name>_flat.pdf`, never overwrites the
   source. Current form values and overlays are baked into that copy. Nothing to undo.
4. **/XFA present → form support is off for the whole document** (also hybrid files): no
   highlight, no editors, translated notice. Viewing and overlays work.
5. **/Sig fields on flatten**: their visible appearance is baked like the others and the
   signature is gone; the stronger warning `form.sig_flatten_warning` is shown first.
6. **Tab stops** are the editable fields only (read-only, /Sig, hidden are skipped). A radio
   group is one stop (selected widget, else the first).
7. **Fonts**: keep the field's own font only if it is a standard-14 font and the text is
   encodable in cp1252; otherwise the bundled DejaVu Sans (`core/fonts.py`, as for overlays)
   is embedded for this field's appearance **and** put into the field's `/DA` and the
   AcroForm `/DR`, so other programs that regenerate the appearance keep Cyrillic.
   Characters DejaVu lacks are refused at input (like overlay `sanitize_text`).

## Changes
New core modules (no Qt except `forms_undo.py`; each ≤ 300 lines, split further if needed):

- `pdf_signer/core/forms_model.py`: `FieldKind`, `FormField`, `FieldChange`, `FormError`,
  constants (field-flag bits, `MAX_VALUE_CHARS = 10_000`).
- `pdf_signer/core/forms_read.py`: pymupdf widget → `FormField`; inheritance of `/FT /Ff /V
  /DA /Q /MaxLen /Opt` through `/Parent`; canonical rect; tab ordering.
- `pdf_signer/core/forms.py`: `FormDocument` facade (below): XFA, permissions, per-page
  cache, validation, `apply`, `next_field`, `signed_count`.
- `pdf_signer/core/forms_write.py`: writes `/V`, `/AS`, `/I`, `/RV` removal, calls the
  appearance builder; button, text, choice paths.
- `pdf_signer/core/forms_fonts.py`: font choice rule, embedding DejaVu once per write
  (fresh full font each time, new unused resource name, never reuse a subset from an
  earlier save), `/DR` and `/DA` updates, text measuring, PDF string encoding.
- `pdf_signer/core/forms_appearance.py` (+ `forms_layout.py` for line wrapping / comb if
  over 300 lines): builds `/AP /N` form XObjects: `/BBox`, `/Matrix` for `/MK /R`, `/MK /BG`
  and `/BC` fill and border, `/Tx BMC … EMC` text, `/Q` alignment, auto font size when the
  `/DA` size is 0, multi-line wrapping, comb cells, combo display text, list box rows with
  the selected rows highlighted, and a generated check / dot when a button lacks an on-state
  appearance.
- `pdf_signer/core/forms_save.py`: `prepare_forms(out, *, flatten) -> bool` used by bake
  (prune orphan fields, `/NeedAppearances` handling, flatten); returns True when an embedded
  form font exists so bake subsets fonts.
- `pdf_signer/core/forms_undo.py`: `ChangeFields(QUndoCommand)`.

Existing files (small, listed hooks only):
- `core/document.py`: `PdfDocument.forms` property returning a `FormDocument` bound to the
  live document and `order` (≤ 10 lines).
- `core/bake.py`: new keyword `flatten: bool = False`; right after `out.select(...)` call
  `text_added |= prepare_forms(out, flatten=flatten)`. If the file would pass 300 lines,
  move `_unused_font_name`/`_check_pending_redactions` into a new helper module (behaviour
  unchanged).
- `ui/save_actions.py`: `write(target, *, overwrite, flatten=False)`, `save_as(*, flatten=False)`;
  at the start of `write`, if `document.forms.signed_count()` ask `confirm(tr("form.sig_warning"))`
  (or `form.sig_flatten_warning` when flattening); Cancel → return False. Applies to Save,
  Save as and Share's save-first (they all pass `write`). Default name `<stem>_flat.pdf`
  for flatten (`core/save.py: default_save_name(document, suffix="_signed")`).
- `ui/editing.py`: create the forms controller; add `Editing.finish_edits() -> bool` (finish
  overlay text, then finish the active form editor) and use it at every existing
  `finish_text(commit=True)` call site (save, save as, discard, undo/redo, rotate, delete).
- `ui/page_view.py`: attribute `forms: FormInteraction | None`; in `set_document` call
  `self.forms.rebuild()` after `self.overlay.rebuild()`; in the mouse-press path call
  `forms.press(event)` only when `overlay.press` returned False (overlay graphics and armed
  tools keep priority); key presses go to `forms.key(event)`; ShortcutOverride accepted
  while a form editor has focus.
- `ui/render_queue.py`: `invalidate(index)` drops one page's cached raster and schedules it.
- `settings.py`: new field `form_highlight: bool = True` (default, no migration).
- `strings/en.py`, `strings/ru.py`: keys below.

New UI modules:
- `ui/form_actions.py`: `FormActions` (menu "Form", actions `form.next` Tab, `form.prev`
  Shift+Tab, View-menu and toolbar toggle `form.highlight`, File-menu `form.flatten`),
  the permanent status-bar notice label, enable/disable, `retranslate()`.
- `ui/form_layer.py`: `FormInteraction` (hit test, current field, tab stepping, pushes
  `ChangeFields`, scroll into view with `ensureVisible`), `FormHighlight` item per page.
- `ui/form_editors.py`: one editor per kind inside a `QGraphicsProxyWidget` parented to the
  `PageItem` at the field's display rect: `QLineEdit` (`setMaxLength`), `QPlainTextEdit`
  (truncate at max length), `QComboBox` (editable only if the field is), `QListWidget`
  (extended selection only if multi-select). Check box / radio need no editor: a click
  toggles. Tab/Backtab are handled by the editor's event filter and call the controller.

Highlight: `QPalette.Highlight` at alpha ≈ 45 fill, ≈ 120 border (works on light and dark
themes and with "dark pages"); read-only and /Sig fields get a grey tint and no hand cursor;
the current field gets a 2 px accent border. Z-layer `FORM_LAYER = 10` (exists). Never part
of a saved file.

Examples: `tests/form_factory.py` builds form PDFs with PyMuPDF (`build_form_pdf(path, *,
rotation=0, ...)`); `examples/make_sample_form.py` (thin script, adds the repo root to
`sys.path`) writes `examples/sample_form.pdf` (committed, no personal data).

## Interfaces
```python
class FieldKind(StrEnum): TEXT, CHECKBOX, RADIO, COMBO, LIST, SIGNATURE, UNSUPPORTED

type FieldValue = str | tuple[str, ...]   # buttons: on-state name, "" = off; LIST: export values

@dataclass(frozen=True)
class FormField:
    xref: int            # widget annotation
    field_xref: int      # object holding /V (radio kids and unison kids share it)
    page: int            # source page index
    rect: Rect           # canonical (see architecture §3)
    kind: FieldKind
    name: str            # fully qualified; never logged
    editable: bool       # False if read-only flag, /Sig, UNSUPPORTED, no permission, XFA
    multiline: bool; max_length: int; comb: bool
    combo_edit: bool; multi_select: bool
    options: tuple[tuple[str, str], ...]   # (export, display)
    on_state: str        # buttons, "" otherwise
    value: FieldValue
    font_size: float     # 0 = auto
    order: int           # position in the document's tab order

@dataclass(frozen=True)
class FieldChange: field_xref: int; old: FieldValue; new: FieldValue

class FormError(Exception): key: str    # translation key

class FormDocument:
    xfa: bool
    can_fill: bool                                # permissions & (PDF_PERM_FORM | PDF_PERM_ANNOTATE)
    notice: str | None                            # "form.xfa" | "form.no_permission" | None
    def has_fields(self) -> bool                  # False when xfa
    def fields(self, source_page: int) -> list[FormField]   # visible only, tab order
    def ordered(self, order: tuple[int, ...]) -> list[FormField]  # across displayed pages
    def next_field(self, order, current: FormField | None, step: int) -> FormField | None
    def clean_text(self, field: FormField, text: str) -> tuple[str, bool]
    def check(self, change: FieldChange) -> None  # raises FormError
    def apply(self, changes: Sequence[FieldChange]) -> set[int]   # returns changed source pages
    def signed_count(self) -> int                 # /Sig fields with a /V
```
Rules:
- **Kinds**: `/FT /Tx` → TEXT (flags: multiline bit 13, password bit 14 → UNSUPPORTED,
  file select bit 21 → UNSUPPORTED, comb bit 25 only with `/MaxLen`); `/Btn` → pushbutton
  (bit 17) UNSUPPORTED, radio (bit 16) RADIO, else CHECKBOX; `/Ch` → COMBO (bit 18) or LIST,
  editable combo bit 19, multi-select bit 22; `/Sig` → SIGNATURE.
- **Visible**: skip widgets with `/F` Hidden (2) or NoView (32), and rects under 2 × 2 pt.
  Hidden fields stay in the file untouched.
- **Read-only**: `/Ff` bit 1, or `can_fill` False, or XFA. A read-only field is listed
  (`editable=False`).
- **Canonical rect**: from the raw `/Rect` using the same cropbox arithmetic as
  `core/links._blocked_hotspots` (not from `widget.rect`). A test checks, for rotations
  0/90/180/270 and a cropbox offset, that `PageGeometry.rect_to_display(field.rect)` equals
  MuPDF's `widget.rect`.
- **Tab order** per page: the page's `/Tabs` — `R` rows (top-to-bottom, then left-to-right,
  rows within 2 pt are one row), `C` columns; otherwise (including `S`) the `/Annots` order.
  Pages follow `document.order`. `next_field` wraps around at the ends; `current=None`
  starts at the first (step +1) or last (step −1) editable field from the first displayed
  page. Radio group = one stop.
- **Validation (`check`)** raises `FormError`: `form.readonly` (not editable, /Sig),
  `form.value_invalid` (button value not `""`/on-state; COMBO non-editable or LIST value not
  an export value; LIST with several values and not multi-select; wrong value type),
  `form.too_long` (above `max_length` or `MAX_VALUE_CHARS`). `clean_text` does NFC, `\r\n`→`\n`,
  removes control characters, single line: newline → space, truncates to max length, drops
  characters DejaVu lacks (`fonts.has_glyph`); the bool says something was dropped.
- **Writes** (`apply`): validate all changes first, then write; a failure part-way restores the
  already written fields (old values) and raises `FormError("form.failed")`. Idempotent: the
  same changes twice give the same state.
  - TEXT/COMBO: `/V = get_pdf_str(value)`, delete `/RV`, rebuild `/AP /N`.
  - LIST: `/V` string or array of export values, `/I` sorted indexes, rebuild `/AP /N`.
  - CHECKBOX/RADIO: `/V` name on the field (parent), `/AS` on every kid: its on-state if equal
    to the value else `/Off`. Radio with `/Ff` NoToggleToOff (bit 15) cannot be switched off by
    clicking the selected one. If a kid has no appearance stream for its on-state, generate one.
  - On the first write, if `/AcroForm /NeedAppearances` is true: rebuild the appearance of
    every TEXT/COMBO/LIST field that has a non-empty `/V`, then set the flag to false (so no
    viewer re-renders with a font lacking Cyrillic). Documented limit: values that JS formatting
    would have shown differently appear raw.
  - Never touches `/Sig` fields, `/AA`, `/A`, `/OpenAction`, `/Names`.
- **`prepare_forms(out, *, flatten)`** (runs on the bake copy right after `select`):
  1. *Prune*: collect the `/Annots` xrefs of the remaining pages; walk `/AcroForm /Fields`
     recursively; drop kids not in that set and parents left with no kids; filter `/CO`;
     rewrite arrays with `xref_set_key`. If no field remains, delete `/AcroForm`.
  2. *Flatten* (only if `flatten`): `out.bake(annots=False, widgets=True)` (verify the call
     exists in the pinned PyMuPDF; if not, bake each widget's `/AP /N` into the page
     content by hand). Then delete `/AcroForm` (this also drops `/XFA`). Post-check: no
     `/Widget` annotation on any page and no `/AcroForm`; else `SaveError("save.failed")`.
     Catalog-level JS is left as it is.
  3. Return True if the form font resource exists (bake then subsets fonts).
- **Appearance**: `/AP << /N <stream> >>`, stream dict `/Type /XObject /Subtype /Form /BBox
  /Resources << /Font << /<name> <ref> >> >>`; text content `/Tx BMC q BT /<name> <size> Tf
  <r g b> rg … <hex string> Tj ET Q EMC`. Hex strings only; std-14 text is cp1252 bytes,
  DejaVu text is two-byte glyph ids from `Font.has_glyph(ord(ch))` (CID font, Identity-H).
  Single line: baseline centred in the height, shrink size to fit when auto; multi-line: wrap
  at word boundaries with the font's own widths, line height `size × 1.15`, auto size 12.

UI behaviour:
- Click on an editable field (no tool armed, no overlay hit): TEXT/COMBO/LIST open the
  editor; CHECKBOX/RADIO toggle at once (`ChangeFields`, one command; a radio change is one
  command covering the group). Read-only / /Sig: no editor, tooltip `form.readonly` /
  `form.signature`.
- Editor commit: Enter (single line) / focus loss / Tab / Shift+Tab / another click / `finish_edits`;
  multi-line: Enter inserts a newline; Escape cancels. Combo non-editable commits on activation;
  single-select list commits on click. An unchanged value pushes no command.
- Tab / Shift+Tab: commit, `next_field`, scroll with `ensureVisible`, open the editor (buttons
  get the accent frame; Space toggles). No fields → status message `form.none`.
- After each apply (also from undo/redo): `renders.invalidate(page)` for the returned pages and
  `forms.refresh()`. The undo stack index and clean state drive the existing "unsaved" title.
- Notice: permanent status-bar label from `FormDocument.notice`; text `form.xfa` or
  `form.no_permission`.
- Rotated pages: items are placed from `document.geometry(index).rect_to_display(field.rect)`;
  `PageView.set_document` rebuilds them after every rotate/delete/undo.

Strings (same keys in `en.py` and `ru.py`; `tests/test_i18n.py` is the gate):
`form.menu`, `form.next`, `form.prev`, `form.highlight`, `form.flatten` (Save flattened copy
as… / Сохранить плоскую копию как…), `form.edit` (undo label), `form.xfa` ("This form uses
XFA; fields cannot be filled here." / "Эта форма использует XFA; поля здесь заполнить
нельзя."), `form.no_permission`, `form.readonly`, `form.signature`, `form.none`,
`form.unsupported_char`, `form.too_long`, `form.value_invalid`, `form.failed`,
`form.sig_warning` ("This document has a signed signature field. Saving changes the file and
breaks that signature. Continue?"), `form.sig_flatten_warning` (also says the signature is
removed).

## Behaviour on failure
- Open: XFA or a read-only/restricted file never raises; fields are listed non-editable and
  the notice shows. A broken field (bad `/Rect`, non-finite numbers, missing `/FT`) is skipped
  and counted; one debug log with the count only.
- `apply` failure part-way: already written fields are restored, error `form.failed`, nothing
  pushed on the undo stack, status message shown.
- Bake/flatten failure: `SaveError("save.failed")`; the existing atomic write keeps the
  original; Save as never touches the source; running the same save twice gives the same file.
- Crash half-way: only a stray temp file (existing behaviour); the live document is in memory.
- Page deleted: its fields vanish from `fields()`/highlights; saved file has no dangling
  widgets (prune). Undo of the delete brings them back; form undo entries on a deleted page
  still work (they act on the live document).
- Logs: only counts and kinds (`"form fields: %d, kinds: %s"`) and `type(error).__name__`.
  Never names, values, option text (PY-LOG-3).

## Tests
Core (no display; `tests/form_factory.py` builds all PDFs in code with PyMuPDF and raw
`xref_set_key` where `add_widget` cannot, e.g. radio groups, /Sig, XFA, JS):
- Read: each kind (text single / multi-line / max length / read-only / comb, checkbox, radio
  group of three, combo editable and not, list single and multi, /Sig empty and signed,
  push button → UNSUPPORTED); inherited `/Ff /DA /V` from a parent; hidden and tiny widgets
  skipped; options pairs `[export, display]`.
- Rects on rotations 0/90/180/270 and cropbox offset match MuPDF's `widget.rect` after
  `rect_to_display`.
- Tab order: `/Annots` order, `/Tabs R`, `/Tabs C`, across pages with a deleted page and
  wrap-around; read-only, /Sig and hidden skipped; radio group one stop.
- Write + reopen from bytes: every kind keeps its value; Latin and Cyrillic (and mixed) text;
  `/AP /N` exists and its stream is non-empty; DejaVu embedded (font descriptor has a font
  file) when Cyrillic is in a Helvetica field, `/DA` and `/DR` updated; Latin-only keeps
  Helvetica and embeds nothing; rendering the saved page differs from the empty one inside the
  field rect and the ink width is within 20 % of `forms_fonts` predicted width; Cyrillic and Latin strings of the
  same length render different pixels; max length and unsupported glyphs refused/dropped;
  radio switch writes `/V` and exactly one `/AS`; checkbox without an on-state appearance gets
  one; multi-line wraps; `/MK /R 90` field gets the right `/Matrix`.
- `NeedAppearances` true: first write rebuilds appearances and clears the flag.
- Undo/redo: `ChangeFields` on a `QUndoStack` (offscreen) restores the old value exactly and
  the stack's clean state matches; double redo is idempotent.
- Flatten: `prepare_forms(flatten=True)` → no widgets, no `/AcroForm`, `page.widgets()` empty,
  render equals the pre-flatten render (mean abs diff ≤ 2/255 and ≤ 0.5 % of pixels differ by
  more than 40) on normal and rotated pages and with a Cyrillic value; hidden field not drawn;
  overlay text baked after flattening is above it (a whiteout/overlay over a flattened field
  shows the overlay on top, and whiteout leaves no covered text — via redaction or the
  existing raster fallback).
- Delete a page with fields: saved file has no widget whose `/P` is missing and every field in
  `/AcroForm /Fields` reaches a widget in some page's `/Annots`; remaining fields keep values;
  deleting all fields' pages removes `/AcroForm`; fields with kids on two pages lose only one kid.
- XFA-only document: `xfa`, `notice == "form.xfa"`, `has_fields()` False, `apply` raises
  `form.readonly`; the viewer still opens it and overlays still bake.
- Permissions: encrypted file (user password, no form/annotate permission) → `can_fill` False,
  all fields non-editable, `notice == "form.no_permission"`; with owner password fields are editable.
- JavaScript: a file with a calculate `/AA /C` on field A that would set field B, a doc-level
  `/Names /JavaScript` and an `/OpenAction` JS: open, read, edit A, bake. B's value and
  appearance are unchanged, all JS strings are byte-identical in the output. If MuPDF is
  found to run JS on open or render, the developer stops with `needs_human`.
- /Sig: a signed sig field's `/V` dict (`/Contents`, `/Filter`, `/SubFilter`, `/ByteRange`)
  and its rect are equal before and after save; `check` refuses edits to it;
  `signed_count()` is 1 and 0 for an empty sig field.
- Existing suites unchanged and green; `tests/test_file_size.py`, `tests/test_i18n.py`
  (key parity, placeholders, every `tr("…")` literal exists), `tests/test_code_quality.py`;
  ruff + mypy gate clean.
- Logging test (as `test_adversarial_bake` style): fill a field with a marker string and a
  field named with a marker, run open/edit/save/flatten, assert neither marker is in any log.

UI (pytest-qt, offscreen):
- Highlight items exist for visible fields and match the field rect on a 90°-rotated page;
  toggle hides/shows them and is saved in settings; editor rect equals the highlight rect.
- Click → editor → type Cyrillic → Enter pushes one command; undo/redo and the window title
  (modified/clean) follow; max length stops input; read-only and /Sig do not open editors.
- Checkbox click toggles; radio click selects one and clears the other in one undo step.
- Tab / Shift+Tab walk the order across pages and scroll the field into view; Tab inside an
  editor commits and moves.
- Rotate and delete a page with fields via `PageActions` keeps highlights on the right places
  and undo restores them.
- Saving a document with a signed /Sig field asks first (patch `QMessageBox`), Cancel writes
  nothing; "Save flattened copy as…" produces `<name>_flat.pdf` and the source is byte-equal.
- XFA notice label text is the translation in both languages.

User's live check (KDE/Wayland), file `examples/sample_form.pdf`: open it; see the tinted
fields (switch light/dark theme; toggle highlight off and on); type Latin and Cyrillic into
the text fields, a long text in the multi-line field, try to exceed the 5-character field;
tick the check box; pick a radio option and a list value; choose from both combos (type a
free value in the editable one); Tab and Shift+Tab through all fields incl. the rotated
second page; Ctrl+Z / Ctrl+Shift+Z; Save as `filled.pdf`; open it in Firefox and Okular and
confirm all values incl. Cyrillic; then File → "Save flattened copy as…", reopen: no fields
(no tint, clicking does nothing) and the text is still visible; confirm the original sample
file is unchanged.

## Risks
- **MuPDF may run JS** on open/render for some builds: covered by the JS test; stop if so.
- **`Document.bake`** may differ across PyMuPDF versions (pinned `PyMuPDF==2.2`): verify the
  call and its handling of `/Sig` and hidden widgets before relying on it.
- Appearance streams written by us can differ slightly from the author's (border style, font
  size rules, JS-formatted values appear raw); regenerated on undo too. Accepted, documented.
- Cyrillic in pdf.js/Okular depends on the embedded CID font and `/DA`; only the user's live
  check proves it. Text extraction cannot see widget text, so tests use rendering.
- A signed document saved after our rewrite always loses its signature; the warning is the
  only protection. Flatten removes it entirely.
- Accepted by the user (round 3): after deleting a page, a surviving annotation may still
  reference a deleted widget's appearance stream, which can stay in the saved file and hold
  field text (`core/forms_audit.py` collects widget and value references, not the appearance
  subtree). A later shared audit of removed widgets and their appearance subtrees (whiteout
  and page deletion) could close it.
- Thumbnails are not refreshed after a form edit until the next reload (cosmetic).
- Tab as a window shortcut can collide with Qt focus navigation: tests cover Tab with focus
  in the view and in an editor.
- Embedding a fresh DejaVu per save-and-edit adds ~100 KB after subsetting each time a
  Cyrillic edit follows a previous save; accepted.
- Performance: `fields()` is cached per page and invalidated on `apply`; forms with thousands
  of widgets should still open (read lazily per visible page, `ordered()` only on Tab).

## Ask first
New runtime dependency; changing the settings file format beyond the one new default field;
changing the public interface of `bake`, `save_pdf` or `OverlayModel` other than the keyword
and hooks above; running or evaluating any PDF JavaScript; editing or removing /Sig fields
outside "Save flattened copy"; stripping existing JS from files; changing CI.

## Steps
1. **Read side**: `forms_model`, `forms_read`, `forms` (read, order, XFA, permissions,
   `signed_count`, `check`, `clean_text`), `PdfDocument.forms`, `tests/form_factory.py`, read
   tests and the JS-on-open test. Gate green.
2. **Write side**: `forms_fonts`, `forms_appearance` (+layout), `forms_write`, `apply`,
   `forms_undo`, write/round-trip/Cyrillic/undo/NeedAppearances tests. Gate green.
3. **Save pipeline**: `forms_save` (prune, flatten), `bake(flatten=…)`, `SaveActions`
   (sig warning, flatten action), `default_save_name` suffix, strings used so far; prune,
   flatten, page-delete, whiteout/overlay-above, sig-unchanged tests. Gate green.
4. **UI**: `form_layer`, `form_editors`, `form_actions`, `Editing.finish_edits`, `PageView`
   hooks, `RenderQueue.invalidate`, setting `form_highlight`, notices, remaining strings;
   pytest-qt tests incl. rotated pages and page operations. Gate green.
5. **Sample + docs**: `examples/make_sample_form.py`, committed `examples/sample_form.pdf`
   and a test that it opens with the expected kinds; confirm the architecture row; write the
   live-check notes. Full suite and gate green.
