# Task 020, round 2: architect review

Verdict: approved, next tester.

Read: design lines 169-174, text_selection.py (clear/forget/invalidate), editing.py (clear, sync_selection), page_item.py hover, the new test.

- A press now only clears the selection. `clear()` no longer touches the cache (text_selection.py:268-276).
- The cache is still dropped in `forget()` (new layout or document), in `invalidate()` (form changes, `sync_selection`) and in `Editing.clear()` on close.
- Hover skips extraction over overlays and corner handles, and while the area tool is armed. Armed tools already bypassed it.
- Test `test_two_presses_reuse_page_text` counts `read_page_text` calls and expects exactly one across two presses.
- Design line 173-174 matches the code.

Not run by me (architect role has no shell). I rely on the developer's reported log: full suite 1067 passed, gate green. CI on linux, windows and macos-arm is still pending, and the human acceptance after it.

Earlier flagged `noqa` lines in page_view, selection_layer and tools were checked by the developer (Qt override names, Qt signal argument); they have reasons.
