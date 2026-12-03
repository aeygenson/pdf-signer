# Tester notes, task-020 round 1

## Read
Design docs/design/task-020.md, developer notes, tests/test_pagetext.py, test_area*.py, test_text_select_ui.py. The three silenced checks are Qt overrides / positional signal; reasons are given on the lines.

## Ran
- Full suite offscreen on Linux: **1066 passed, 22 skipped** (includes my 13 new tests; skips are platform/CI-only).
- Focused feature tests: 57 passed.
- ruff check, ruff format, mypy on new test files: clean.

## Added (tests only)
- tests/test_pagetext_extra.py: a real page with >100k chars gives TOO_MUCH quickly (no text, no caret/word); underscore/digit/Cyrillic words; odd copy ranges (reversed, negative, huge) do not fail; empty page queries; whole-page and far-away whiteouts.
- tests/test_copy_extra_ui.py: reverse drags and drags past the text on rotation 0/180/270 copy exact text; selection dropped on opening another document; area drag right-to-left past the page edge is clamped (~417 px for 100 pt).

## Observations (not defects)
- A press on blank page space (not near any line) starts no selection. The design gives `caret_at` a tolerance for presses, so this is as designed.
- Area press outside any page is ignored, as designed.

## Not done
- Turned-around-condition (mutation) checks in a temp copy were skipped; existing tests assert exact text, sizes and pixels, so a flip would fail them visibly, but I did not run it.
- No CI, Windows or macOS runs, no live clipboard on a real desktop (offscreen only).
