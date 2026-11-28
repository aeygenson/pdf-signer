# Tester, round 2 (after architect's wording check)
Ran: `QT_QPA_PLATFORM=offscreen /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q` -> 126 passed (124 existing + 2 new).
Added tests/test_whiteout_wording.py: Whiteout tooltip/status tip and the Save overwrite prompt carry the narrowed promise (text and images removed, traces may remain) in en and ru; other tools do not; no "completely/полностью" claim.
Mutation (temp copy): removing the description from confirm_overwrite makes the new test fail: both language cases failed, as expected.
The one skip (test_password_pdf.py:99) is a POSIX-mode-bits test guarded by os.name; legitimate.
Not run: live KDE/Wayland check (user), Windows/macOS.
