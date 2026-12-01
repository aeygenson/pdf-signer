# task-019 round 2, architect

Design updated: `docs/design/task-019.md` (250 lines, was 301).

Main decisions after your answers:
1. Export works from the same baked snapshot Save would write (`bake(document, items, images=...)` on the GUI thread, no saving or reloading). Typed text and dates are text in the export, and signatures and initials are images. Whiteout removal comes from `bake`, so the 50% rule and `cover.py` are gone, and partly covered words are removed too. Marks (check/cross) are vector paths, so they are rendered as small PNGs at their position (`MarkSpec`, `marks.py`).
2. The dialog line saying added items are not exported is removed. The whiteout warning line stays. All xlsx/ods cells stay text.
3. A test-only hook for one export in the frozen app is allowed (test 10), with no user-visible option. The developer stops with `needs_human` if it needs more than a few lines. Workflow changes stay with the orchestrator.

New small points to know:
- If `bake` needs to turn pages into images for whiteout (`WhiteoutFallback`), export refuses with `export.whiteout_fallback` and writes nothing. It never rasterises.
- If all text was covered by whiteout, the message is `export.empty` instead of "no text layer".
- `bake` runs on the GUI thread, as Save does, and can briefly freeze the window on huge files (listed under Risks).

Nothing was run; this was a design edit only. I read `core/bake.py`, `core/save.py` and `ui/save_actions.py`. I did not check that `item.frame(geometry).rect_to_display` matches the rotated page space; the design requires a rotated-page test for that.
