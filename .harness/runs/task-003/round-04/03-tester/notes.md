# Tester, round 4
Read: diff of tests/test_tester_private_group.py (grp/pwd imports now function-local; skipif posix retained).
Ran: QT_QPA_PLATFORM=offscreen /tmp/pdf-task003-heif/bin/python -m pytest -q -> 241 passed.
Not run: mutation checks (no code change this round, only a test import fix); Windows collection (no Windows env).
Open: nothing new. The skips noted by the harness are posix/heif-conditional, as judged in earlier rounds.
