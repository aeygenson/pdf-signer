# Architect, task-001 round 1

Files: `docs/architecture.md` (contract for all 5 tasks), `docs/design/task-001.md` (this task).

Main decisions:
1. Overlay geometry is stored in "canonical" (unrotated, top-left, points) page space and mapped to the screen by `PageGeometry`; so rotation, search rects and baking share one mapping.
2. `core/` has no widgets; later tasks only add files (overlay/bake/save, forms, library) into fixed hooks (scene z-layers, toolbar slot, `atomic_write_bytes`, `tr` keys, `Settings` defaults).
3. Translations are plain ru/en dicts + `tr()` (no Linguist build step); themes are Fusion + explicit palettes; all MuPDF calls on the GUI thread, lazy one-page-per-tick rendering.

Open point: I had no shell and could not read installed versions, so exact pins (`PySide6 6.12.x`, PyMuPDF) are NOT written; the developer takes them from `.venv` (`pip freeze`). Please approve that, or give versions.
Nothing was run or tested in this step.
