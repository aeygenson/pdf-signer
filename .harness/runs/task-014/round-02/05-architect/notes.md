# Final review, task-014 round 2 (architect)

Verdict: approved, but the task needs your Mac live check, so it goes to you.

What I read: the bridge code (`macos_bridge.py`), `linux.py`, and the tester's and security's handoffs. I did not run anything in this step.

Findings from security that I accept as residual risks, not defects:
- **Slow `canPerformWithItems_`** (`macos_bridge.py:194-198`): a service that answers the preflight after the worker timeout can still receive the PDF after the app showed a failure. This needs a hung native service, and the user would only see a retry. I'm documenting it as a rare-race residual risk and not redesigning it.
- **Yahoo with no `xdg-open`** (`linux.py:33`, `linux.py:52-55`): Yahoo (web) is hidden when there is no launcher, like Evernote (web). It cannot work without a launcher, so this fits the design 3.9 rule that an item shows only when it works. The "always shown" in the task means "not conditioned on an account or app".

The same-title share choices now dispatch by an opaque per-discovery id (`uuid4`), so a stale menu choice never resolves to a newly discovered service. The two flaky tests, the CI LibreOffice fallback script, the PyObjC macOS-only pin and the strings in ru and en are all in place.

## What you should check on the Mac (around 2026-12-07)
Follow the steps in `docs/run-from-source.md`:
1. **Apple Mail:** compose with the PDF attached.
2. **Share sheet:** AirDrop, Messages, Telegram and WhatsApp if they are installed.
3. **Show in folder:** Finder reveals the file.
4. **Copy file:** paste it into Finder or a message and check that it is a real file.
5. **Yahoo Mail (web):** the browser opens, the file is on the clipboard and shown in its folder, and the hint appears.

GitHub's macOS runner already covers PyObjC import, the Finder reveal argv, the pasteboard file URL, the share-service list and the open Share menu screenshot.
