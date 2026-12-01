# Architect notes, task-018 design (round 1)

Design: `docs/design/task-018.md`

Main decisions:
- Reuse existing tests per criterion; add `tests/test_acceptance_*.py` only for gaps (table in design B), all on the existing CI and Package steps, no workflow change. Linux `install.sh` test runs in the normal suite.
- `docs/acceptance.md` maps criteria 1-11 and ends with the per-system live checklist; a doc test fails on stale test references.
- Leftovers (private_group skip, read-only `_CHECKS`, `bake` ~40 lines with revert if unsafe, task-017.md trim, page_links docstrings, xdg-email test only if missing) are listed with file:line.

Things you may want to decide:
1. The `install.sh` test runs a real `pip install` (network, minutes) inside the full suite. Recommended: accept; developer measures, and stops with `needs_human` if it exceeds 300 s.
2. `page_links.py` docstring fix is a code file; the developer does it (I may only edit docs).

I read the design.md section 9/10, both workflows, `tests/ci_installed.py`, `install.sh`, `settings.py`, `bake.py`, `page_links.py`, and the test list. I did not run anything (no shell). Whether each "expected gap" is real is for the developer to confirm by grep.

Design is ready for orchestrator approval. Final acceptance is by the user after CI and Package are green.
