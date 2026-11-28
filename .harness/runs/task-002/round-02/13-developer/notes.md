# Task 002, round 2, developer

## Read

- Reviewed the task design, product design and architecture sections, the prior handoffs, and the user decisions in round 2 steps 05, 07, and 12. Read the existing bake, save, whiteout and password regression code.
- The prior thumbnail probe found IconMode cached the 20 × 17 logical-pixel label rectangle after the image arrived. Changing the grid and pixmap DPR did not correct it. The ListMode delegate reserves the full image cell before rendering. Round 1 records the pixel bisect and the user's KDE/Wayland approval.

## Changes and cause

- `bake.py` preserved the page's direct `/Thumb` reference. Garbage collection retained the preview, while the former image audit located originals through rendered page resources. The new regressions reproduced this, along with an unprompted save of a whiteout over a disabled layer and missed side-channel text.
- `bake.py`, `whiteout.py`, and `whiteout_payloads.py` strip preview data, audit serialized objects and their page ownership, and use the existing consent flow for an unverified page. Fallback replaces the page rendering at 200 dpi and detaches its source payloads. It then bakes the overlay items and audits the result again.
- `tests/test_whiteout_side_channels.py` exercises saves with and without whiteout, an independent preview copy outside page resources, private decoded and opaque streams, page metadata, outline and Info strings, and disabled-layer content. No existing checks were weakened. The inherited POSIX mode-bit test only skips on platforms where that assertion does not apply.

## PDF retention inventory

- Strip on all saves — page `/Thumb`, `/PieceInfo` on pages and other objects, and image `/Alternates`.
- Strip on whiteout pages — page `/Metadata`. Overlapping annotation or widget, its appearance states, and popup use the page-image fallback. Whiteout pages using optional content use fallback so their hidden layers are detached too.
- Verify — page operators, nested and shared Forms, inline and resource images and masks, every image xref, outline titles, document Info and XMP, retained page XMP, form and annotation strings, accessibility strings, and extension dictionaries. Garbage collection prunes unreachable objects in the non-incremental output.
- Treat attachments, file specifications with embedded data, and unclassified streams as opaque. Page ownership allows the approved fallback. A document-level object that survives blocks the save and leaves edits intact. The inventory is also in `docs/design/task-002.md`.

## Commands and results

- Initial `QT_QPA_PLATFORM=offscreen /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q tests/test_whiteout_side_channels.py` returned **5 failed in 0.08s** on the five original cases.
- Focused `QT_QPA_PLATFORM=offscreen /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q tests/test_whiteout_side_channels.py tests/test_whiteout_verification.py tests/test_adversarial_bake.py tests/test_bake_save.py tests/test_whiteout_adversarial2.py` returned **40 passed in 1.64s** after the fixes.
- Full `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 timeout 35s /home/alex/code/pdf-signer/.venv/bin/python -m pytest -xv -p no:cacheprovider` returned **116 passed in 8.62s**, including the pixel tests and password tests.
- Built with `setuptools.build_meta.build_wheel("dist")` in a temporary copy and checked the wheel ZIP. The build printed `Verified pdf_signer-0.1.0-py3-none-any.whl` and included the payload audit module, bundled font, and licence.
- `git diff --check` passed. The project specifies no mandatory formatter or linter command. Ruff and Black were absent from PATH. No live KDE/Wayland CV run was made in this step.

## Design conflicts settled

- Round 2 step 12 explicitly requested documenting the approved inventory in the task design. The design addition records that decision.
- A detected opaque or retained document-level payload can survive every page replacement. Saving in that case fails before writing a target, preserving the edits and document-level data.

## Review focus

- Review every inventory row together. Verify page ownership through non-rendered references and second-pass behavior with shared images, annotation appearances, and optional content. Verify the ordinary CV-like save preserves original searchable text outside covered regions.
- The audit checks PDF objects, supported text encodings and known image samples. Semantic equivalence for arbitrary transformed copies inside otherwise recognized resources is outside what these checks establish.

## Noticed, not touched

None.
