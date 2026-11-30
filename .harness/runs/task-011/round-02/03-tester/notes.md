# Tester, round 2
Read: the round 2 diff of convert_archive.py (ZIP method and encryption-bit check) and tests/test_convert_archive.py (new LZMA and encrypted-entry tests, STORED/DEFLATED parametrization).
Ran: full suite with the shared venv at /home/alex/code/pdf-signer/.venv, QT offscreen: 527 passed, 10 skipped, 1 failed.
The failure is tests/test_ci_screenshots.py::test_offscreen_captures_all_eight_images. It is environmental: the subprocess cannot import pdf_signer because the shared venv does not have this worktree installed. With PYTHONPATH=. that file gives 3 passed. CI installs the package, so I do not count it as a defect.
Not run: mutation check on the new condition (round 2 change is small, and the LZMA and encrypted tests each hit one branch); ruff/mypy are run inside the suite (test_code_quality) and passed.
Not testable here: Windows/macOS CI.
