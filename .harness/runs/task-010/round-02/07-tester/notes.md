# Tester, round 2 (Word guard + Windows runner)

Ran: full suite (offscreen, local venv): 471 passed, 2 skipped (network-namespace probe, same as developer). Ruff clean on my new file.
Read: word_guard.py, test_word_guard.py, design sections on the guard.
Skips/silences flagged by the harness: reasons are in the developer notes (Windows/POSIX semantics, lazy winreg, expat positional flag); acceptable.

Defect found (reproduced): the guard does not look at content Word merges into the document:
- `aFChunk` relationship to an embedded `.docx` (with `fldSimple`/fields inside) -> risk False
- `aFChunk` to `.htm` with a remote `<img src=http://...>` -> risk False
- `<w:altChunk/>` element in document.xml -> risk False
Design says unknown means risk and fields must go to fallback; an embedded package is never scanned.
New test: tests/test_tester_word_guard_altchunk.py (3 cases, fail now).

Minor, not filed: lowercase `TargetMode="external"` and a URL Target with no TargetMode on a non-hyperlink relationship pass (OPC is case-sensitive, so probably fine).

Not run: mutation checks (guard is small; the new failing tests already show the gap), Windows/macOS real APIs, CI.
