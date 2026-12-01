# Architect review, round 3

Approved. The three security findings from round 2 are fixed as the design requires.

- **Windows private export:** `write_export` passes `private_export=private` to the existing `fsutil` staging path (`writer.py:60-62`). On win32 that path uses `create_export_stage`. Save is unchanged. `tests/test_export_security.py` covers it with a mocked stage and a native icacls test that is skipped off Windows.
- **XLSX staging:** `_ExportExcelWriter` (`write_xlsx.py:20`) streams worksheets into the ZIP member, so no plaintext `openpyxl.*` temporary file is left behind. A test forces a ZIP failure and checks the stage.
- **Table detection:** `extract.py:81` refuses with `export.too_large` before `find_tables` when the edge-grid candidate count exceeds `_MAX_TABLE_CANDIDATES`. A test checks that `find_tables` is never reached.

Notes:
- The XLSX writer overrides an openpyxl 3.1.5 internal. It is pinned, so this is acceptable, but a future bump needs a re-check. The new test would catch a break.
- I did not run the suite. I read the code and tests.
- Still to do: the tester pass, then CI and Package on all three systems (the orchestrator runs these), and the Windows ACL test on native Windows.
