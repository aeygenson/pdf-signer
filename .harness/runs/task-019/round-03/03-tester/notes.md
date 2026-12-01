# Tester, round 3: rejected

## Ran
- Temp venv with `pip install -e ".[dev]"` (the shared venv lacks openpyxl).
- `pytest -k export`: 71 passed, 4 skipped. `tests/test_code_quality.py`: 6 passed. The full suite was not rerun; I relied on the developer's log of 1000 passed.

## Defect (new in round 3)
`extract.py:_within_drawing_budget` now raises `export.too_large` when the estimated edge pairs exceed 4,096. The estimate counts 4 enclosing edges per path plus 4 per rectangle. So ordinary tables are refused, and design 3.10 ("tables found in the PDF go into cells") breaks:
- Table drawn as one rectangle per cell: 5x4, 10x5 and 20x6 all fail.
- Table drawn with ruling lines: 10x5 passes, 25x6 fails.
Reproduction: `python -m pytest tests/test_export_round3_probes.py` (added; 4 fail, 1 passes). Each failure is `ExportError: export.too_large` at extract.py:82.
The page-wide guard is meant to bound the detector's time and memory. It also needs to let normal tables through. The bound is too conservative and the page is refused entirely. Better options: count real edges without the 4-per-path overhead, raise the limit with a measured time and memory check on a hostile page, or skip table detection for that page (text still exported) instead of failing the export.
Keep the hostile-page regression in test_export_security.py passing.

## Not tested
Native Windows ACL test (Linux only). The mutation check was not done because the defect already fails.
