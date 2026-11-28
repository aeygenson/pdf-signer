# Task 005, round 2 developer

**Verdict: needs_human.** Mail routing is fixed. The file identity checks catch replacement before dispatch. A delayed consumer can still reopen the pathname and read a replacement.

## Read

Reviewed Share design §3.9, architecture §11, the task design, Python guidelines, round 1 handoffs and the human's KDE Mail decision. Traced the document open and save reload paths, the Share service, worker and UI, and the installed xdg-email routing code.

## Changed

- `core/document.py` and `core/share/saved_file.py` capture a regular file's resolved path and filesystem identity around PDF open, including the reopen after save. `service.py`, `share_actions.py` and `share_worker.py` carry that version through discovery and recheck it before dispatch and clipboard publication. A mismatch produces the existing translated file error. The previous service followed the pathname and accepted a different regular file (PY-SEC-2).
- `core/share/linux_mail.py`, `linux.py`, `linux_env.py` and `runner.py` pin the existing xdg-email command to the resolved native KMail or Evolution executable in the child environment. xdg-email otherwise gives inherited MAILER priority and can read an unrelated KDE profile. The pin accepts only a simple native URI handler and a literal absolute executable value because xdg-email interprets MAILER. Other unverified routes use the webmail hint and file actions. The user's approved default Thunderbird-family compose path still applies.
- Added regression coverage in `tests/test_share_ui.py`, `test_share_service.py`, `test_share_linux.py` and `test_share_e2e.py`. Existing Windows-only process-probe skips and the documented runner/worker suppressions were retained. Both runner probes ran on Linux. The current UI tests have no skip.

## Ran

- Before the fixes, offscreen `pytest -q tests/test_share_ui.py -k replaced_saved_path` reproduced two failures. The launcher received the replaced path in both cases. `pytest -q tests/test_share_e2e.py -k conflicting_environment` reproduced one failure because the helper inherited the conflicting MAILER.
- After the fixes, offscreen `pytest -q tests/test_share*.py` passed 36 tests. Offscreen `python -m pytest -q -p no:cacheprovider tests` passed all 280 tests in 29.39 s.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, and `mypy pdf_signer tests` passed across 130 Python files. `git diff --check` passed.
- `python -m pip --disable-pip-version-check wheel --no-index --no-deps --no-build-isolation <temporary source copy> -w <temporary build directory>` built the wheel.
- The installed `/usr/bin/xdg-email`, under emulated KDE 6 with a conflicting MAILER and a profile lookup recorder, passed an attachment URI to the pinned fake KMail client. Neither the competing client nor the profile lookup ran. A separate fake backend opened the pathname after the final validation and read replacement bytes, confirming the remaining issue.

## Design conflicts settled

- Attachment handling for a native application without a verified route is underspecified in `docs/design/task-005.md:137` (Mail steps 1–5). Use the existing Show/Copy and webmail hint instead of passing the attachment to a route that can select another program. This follows the default-mail requirement in design §3.9 and is tested.

## Decision needed

1. May Share give delayed attachment and clipboard consumers a private, byte-verified snapshot? `docs/design/task-005.md:137` specifies the resolved original pathname for launch commands, lines 223–229 specify the clipboard URL handoff, and lines 332–339 say Share does not read PDF contents and reserve command changes for approval. A pathname check cannot bind the later open. Recommend approving private snapshots for consumers that read bytes, while retaining the original location for Show in folder. The architect should specify how snapshots are created from the verified source, how long they remain available, cleanup, and how confined Snap/Flatpak apps can read them. If the original path must be retained, the architect should specify when Share must refuse it.

## Still to verify

The live KDE/Wayland checks remain open. No real mail draft, Telegram chat, browser paste, file manager selection or phone transfer was attempted. Recheck attachment delivery with the actual clients and test a consumer that deliberately delays its file read once the required handoff is approved.
