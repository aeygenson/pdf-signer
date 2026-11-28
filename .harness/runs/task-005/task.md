PDF Signer, task 5: "Share" - send the signed PDF by mail, Telegram, WhatsApp, to the phone, or show/copy the file (docs/design.md section 3.9 and section 10 item 5).

Why: the user signs a finished document and then sends it on. This must be one or two clicks after saving.

Source of truth: docs/design.md 3.9 (Russian; updated 2026-11-28 with the cross-platform rules), 5, 8a; docs/architecture.md 11 (cross-platform rule); docs/python-guidelines.md (all rules; the ruff/mypy gate must stay clean). Tasks 1-4 are done and merged; build on them, do not restructure.

## What the user gets
1. A "Share" toolbar menu (and File menu entry). If the document has unsaved changes or no path, first offer Save / Save as; share the saved file only.
2. Items, each shown only if available at the moment the menu opens:
   - Mail: the system's DEFAULT mail program with the PDF attached, subject = file name. Linux: read the default x-scheme-handler/mailto; use xdg-email --attach. If there is no default handler, or it is a browser/webmail (cannot take attachments), do not offer "Mail" as attach; offer "Show in folder" + "Copy file" with the hint "attach it in your web mail" instead.
   - Telegram: Telegram Desktop opens with the chat chooser and the file attached (telegram-desktop -sendpath; also the snap and flatpak forms - detect, do not guess).
   - WhatsApp: no Linux app. Item "WhatsApp (web)": opens web.whatsapp.com in the default browser and at the same time reveals the file in the file manager and copies it to the clipboard (file URI list) so it can be dropped or pasted; a short translated hint says so.
   - Send to phone (KDE Connect): only when a paired, reachable device exists (kdeconnect-cli); if several, choose one.
   - Show in folder (file selected in the file manager where supported), Copy file (to clipboard as a file).
3. A failed launch shows a translated message; the app never hangs (timeouts, no waiting on child processes in the UI thread).

## Design rules (user, important)
- OS-NEUTRAL INTERFACE NOW: core/platform.py (or a small core/share/ package) exposes a list of share targets (id, label key, available now?) and share(target, path). The menu is built from that list, never from hard-coded Linux programs. Only the Linux backends are built in this task; Windows and macOS backends (default mail app - Apple Mail on macOS, Simple MAPI / Windows Share sheet on Windows, the system share sheet, WhatsApp/Telegram desktop apps) are added in task 8 behind the same interface with no UI change. Write the interface so that is obviously possible (the architect describes in one paragraph how the Windows and macOS backends will plug in).
- Mail is never "Thunderbird": always the default mail program of the system.
- Availability is checked when the menu opens (the user may install or remove programs while the app runs); checks are fast (no network), cached for a few seconds at most.
- Subprocesses: argument lists, never a shell; the file path passed as an argument; timeouts; detached launch for GUI programs. No secrets or document contents in logs; log the target id, not the full path (PY-LOG-3).
- No new runtime dependency without asking.
- Files <= 300 lines, all strings ru and en, ruff/mypy gate clean.

## Acceptance (tests plus the user's live check)
- Target discovery with mocked environments: no mail handler, browser as mail handler, Thunderbird, KMail/Evolution; Telegram absent / deb / snap / flatpak; KDE Connect absent / no paired device / one / two devices.
- The exact command lines built for each target (list args, file path last/where required), with paths containing spaces, Cyrillic and quotes.
- Unsaved document -> Save as is offered first; cancel -> nothing is sent.
- Failure of a launcher -> message, no hang (test with a fake program that exits non-zero and one that never exits).
- The user's live check on KDE/Wayland: sign the CV, save, Share -> Mail opens Thunderbird with the attachment; Share -> Telegram opens the chat chooser with the file; WhatsApp (web) opens the site and the file is in the clipboard/folder; Show in folder and Copy file work; Send to phone if the phone is paired.
