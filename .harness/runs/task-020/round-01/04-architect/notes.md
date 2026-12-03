# Architect review, task-020 round 1

**Verdict: approved.** The code matches docs/design/task-020.md.

Read: the design, `core/pagetext.py`, `ui/page_input.py`, the file line counts, the test list, and every noqa/type-ignore in `ui`.

- Interfaces match the design: `TextStatus`, `PageText`, `read_page_text`, and the limits `MAX_CHARS` and `MAX_LINES`. The router `page_input` follows the specified priority: area, overlay, forms, then text.
- Every file is at or under 300 lines. `main_window.py` is untouched at 300, and `page_view.py` is down to 275 after the zoom split.
- The "silenced check" flags are `noqa: N802` for Qt overrides in `selection_layer.py` and `page_view.py`, and `noqa: FBT001` for the Qt action signal in `tools.py`. These follow the existing project pattern, each with a reason. No weakened checks.
- The test files cover the design's acceptance list: text drag, double-click, rotation, whiteout, scan, link, form and overlay priority, the search-bar Ctrl+C, area dimensions, caps, failure, Esc, and the arming commit.
- Small difference: `page_text` was added to the core document, and the extra `_textpage` widget-appearance workaround goes beyond the design but does not change the interfaces.

Not run: I have no shell in this role, so I did not run the suite or the gate. The tester should run the full suite, ruff and mypy.
