Round 4 architect review.
Read: drawing_budget.py, its use in extract.py:150, design section on drawings guard.
The new budget streams drawings (cap 20,000), bounds edge pairs and distinct-axis grid points, and raises export.too_large for dense grids. Ordinary ruled tables pass. It matches the design (drawings guard, bounded work, clear error).
Not run: tests, ruff, mypy (no shell in this step). Relying on the developer's report; the tester should run the full suite.
