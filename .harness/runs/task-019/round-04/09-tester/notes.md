# Tester round 4 (re-check)
Env: temp venv, pip install -e .[dev].
Ran: round4/round3 probes, security, extract, writers: 38 passed, 1 skipped (Windows-only). Gate (test_code_quality), preflight, whiteout, images, tester probes: 29 passed.
Round 4 probes now pass (two 15x5 rect tables, 30x8 table, 300 vertical lines to DOCX/ODT with tables skipped, 1500 hostile lines bounded). Rule changed to page-local skip as decided; drawing_budget.py counts a standalone rect once. Code read: no export.too_large from the budget.
Not run: full suite (developer reports 1005 passed earlier; remaining failures were the probe fixtures, since fixed), mutation checks, CI.
