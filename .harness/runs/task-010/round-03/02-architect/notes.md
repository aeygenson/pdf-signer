Review round 3 (architect). I read word_guard.py and the tester's altChunk test; I did not run the tests.

- word_guard.py:39-45 rejects the `altChunk` element and any relationship whose Type ends in `aFChunk` (case-insensitive). That covers all three tester cases: embedded docx, html chunk and the bare element.
- The change stays inside the approved Word guard design. The fail-closed behaviour is unchanged, so Word is skipped and the next converter is tried.
- Not run: the test suite, and nothing was checked on CI.
