PDF Signer, task 6 (small): add "Evernote (web)" to the Share menu (docs/design.md 3.9).

User decision (2026-11-28): web only. No Evernote desktop app exists on Linux and none is installed here; no email-to-Evernote, no Evernote API, no network access from the app.

Source of truth: docs/design.md 3.9; docs/design/task-005.md (the core/share interface - build on it, do not restructure); docs/python-guidelines.md (gate stays clean).

## What the user gets
- A new Share target "Evernote (web)" / "Evernote (веб)", next to "WhatsApp (web)", working exactly the same way: open https://www.evernote.com/client/web in the default browser (architect: confirm the current web-app URL; a fixed https URL, no user data in it), reveal the saved PDF in the file manager and put it on the clipboard as a file, show a translated hint "drag or paste the file into a note".
- Listed when xdg-open is available (same rule as WhatsApp web). Same save-first flow, identity check before dispatch, errors and logging as the other targets.

## Rules
- Reuse the WhatsApp-web step code; refactor it into one shared "web target" helper (URL + reveal + copy) instead of copying it. Behaviour of WhatsApp web must not change (its tests unchanged in meaning).
- Windows/macOS: note in the Windows/macOS paragraph of docs/design/task-005.md (now plan item 9) that there the real Evernote desktop app or the system share sheet is used, and the web target is not listed where the app is installed.
- Strings ru and en; files <= 300 lines; no new dependency.

## Acceptance
- Tests: the target is listed/not listed with/without xdg-open; exact argv (fixed URL, file path one element) with spaces/Cyrillic/quotes; clipboard and hint; WhatsApp web tests still pass; gate clean.
- User's live check: Share -> Evernote (web) opens Evernote in the browser, the file is selected in Dolphin and can be pasted or dropped into a note.
