# task-013 final review (architect)

Read: docs/design/task-013.md, windows_mail.py, windows_mapi.py. I did not run the tests or the gate in this step; I rely on the earlier steps' logs.

Verdict: approved, sent to you (human) for the deferred Windows live check.

Security's two findings, both non-blocking, kept as residual risks:
- DLLPathEx before DLLPath is what the approved design says (Tests item 2). Windows check, windows_mail.py:23. If the live check shows Mail appearing without a working Simple MAPI client, switch to DLLPath only (small follow-up).
- The ANSI fallback concern at windows_mapi.py:87: the helper uses `MAPISendMailW` with Unicode structs, and the design accepts "the MAPI client copies the attachment". Not reproduced on a native client, so check it in the live check with a Cyrillic path.

The "check silenced" and "test skipped" flags (windows_mapi.py, host_env.py) are one `except` comment and one platform guard. Both have reasons in the code.

You should check, on Windows, the steps in docs/run-from-source.md:
1. Mail with classic Outlook or Thunderbird: a compose window opens with the PDF attached, using a path with spaces and Cyrillic.
2. No MAPI client (new Outlook only): no Mail item, a web-mail hint, and Show in folder and Copy file work.
3. Telegram: appears when installed and sends the file.
4. Show in folder selects the right file.
5. Copy file: Ctrl+V pastes the file into Explorer and a chat app.
6. If the CI screenshots show the open Share menu, check that too.
