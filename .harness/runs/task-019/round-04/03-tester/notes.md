# Tester, task-019 round 4

Ran (temp venv, `pip install -e .[dev]`): round3/security/extract/writers/tester-probe/whiteout/preflight tests: 55 passed, 1 skipped. Round 3 cases (rect 5x4..20x6, lines 25x6) now pass.

New probes in tests/test_export_round4_probes.py (3 FAIL, 1 pass):
- Two rect-per-cell tables of 15x5 on one page (150 rects): `export.too_large` for XLSX. Cause: drawing_budget.py counts 8 edges per rectangle (4 envelope + 4 item), so pairs = 360,000 > 250,000 at about 125 rects. A single 30x8 table (240 rects) is refused too.
- A page with 300 plain vertical lines plus text: DOCX and ODT export refused with `export.too_large` (pairs ~562k). Design line 142 says a page with many drawings only loses table detection; text should still export. Here the whole export fails, even for formats that need no tables.
- 1500 hostile distinct lines: bounded and clean (passes).

Pattern: round 3 rejected the table-edge budget for refusing ordinary tables; round 4 fixed the tested sizes, but the same budget still refuses slightly larger ordinary tables/ruled pages. Another case-by-case fix would be a third variant of the same problem, so I stop here per the repeated-problem rule.

Decision for the user: change the rule, not the numbers. Recommended: when the drawing budget is exceeded, skip table detection for that page (keep the text, count it as skipped, as for >20,000 drawings) instead of raising export.too_large; keep the pair ceiling only as that skip trigger, and do not double count the rectangle envelope. Optionally measure time to raise the ceiling.

Not run: full suite, mutation checks (not needed; failures found). tests/test_export_round4_probes.py fails until the rule is changed.
