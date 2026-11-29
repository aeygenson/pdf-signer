# Task 007 developer, round 1

## Read

Reviewed the approved task design, the referenced source design, architecture and Python guidelines, and the human decision requiring thumbnail refresh. Inspected the document, geometry, links, fonts, bake, and whiteout raster code against the pinned PyMuPDF 2.2 environment.

## Changed

- Added Qt-free AcroForm metadata, page-relative geometry, field type and option reading, tab traversal, permission and XFA detection, text validation, and signed-field counting. Bound the reader to the live document.
- Added generated form tests and a two-page sample with a rotated page. The tests cover field kinds, crop and rotation geometry, tab order, hidden fields, permissions, XFA and the open/render JavaScript probe. The fixture contains synthetic labels only.

## Decisions needed

1. **Ordinary Save when whiteout requires rasterizing a page with widgets.** The approved save hook runs before whiteout (docs/design/task-007.md:70–72). The current fallback strips the page's annotation references (pdf_signer/core/bake.py:120 and pdf_signer/core/whiteout_raster.py:18–30). A generated page with a text field and a separate /Sig widget reproduced the issue. Applying whiteout over the text field raised WhiteoutFallback, and the retry produced zero widgets, removing the unrelated signature field too. Recommend failing ordinary Save atomically when the fallback would remove widgets, with a translated error and the explicit flattened-copy route. This needs a product decision because it changes when ordinary Save succeeds. Retaining covered widget dictionaries would leave their underlying values recoverable and undermine whiteout.
2. **Radio kids sharing the same on-state name.** The approved change record holds the shared field xref and old/new state names (docs/design/task-007.md:136). The appearance rule selects every kid with a matching state name (line 182), while acceptance requires exactly one /AS selected (line 266). Two PyMuPDF radio widgets in one group, each with on-state Yes, produced one shared field owner and two matches to the specified writer rule. Recommend recording old and new selected widget xrefs for radio edits and keeping the PDF /V as its existing name. This would let undo distinguish two choices with the same name.
3. **Flattening /NoView widgets.** The visible-field rule excludes /NoView (docs/design/task-007.md:158–159), but the approved flatten call (line 194) on a generated /NoView text widget changed an all-white rendering to one with visible black pixels. A Hidden widget stayed invisible. Recommend suppressing /NoView widgets on the output copy before calling bake, and requiring a pixel regression test before integration.

## Design conflicts settled

- The canonical rectangle rule at docs/design/task-007.md:162–165 and its fixture instruction at line 256 compare a rotated display rect to the raw PyMuPDF widget rect. PyMuPDF 2.2 returns an unrotated widget rect at all four rotations. The test rotates the library rect with the page rotation matrix before comparison. This checks the actual display coordinates without changing user-visible behavior.

## Verification

- Pinned dev environment, baseline pytest before changes — 285 passed.
- `ruff check pdf_signer tests` — passed.
- `ruff format --check pdf_signer tests` — 136 files already formatted.
- `mypy pdf_signer tests` — no issues in 136 source files.
- `python -m pytest -q` — 295 passed.
- `python -m pip wheel --no-build-isolation --no-deps --wheel-dir "$build_dir" .` — built pdf_signer-0.1.0-py3-none-any.whl.
- `git diff --check` — passed.

## Open

The edit writer and appearance generation, save and flatten integration, on-page UI, signature prompt, undo/redo and thumbnail refresh are still pending. The KDE/Wayland, Firefox and Okular live checks were not run because those features are pending. The open/render JS test ran. The design's edit and save JavaScript preservation test still depends on the write path.

## Noticed, not touched

No unrelated changes.
