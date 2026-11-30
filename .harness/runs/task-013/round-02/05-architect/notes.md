# Final review, task-013 round 2 (architect)

Approved against docs/design/task-013.md. The design's files, the live-check steps and the Share menu screenshot are all present. Nothing was done that the design lists as out of scope.
I did not re-run the suite. I relied on the tester's and security's results. CI is checked by the orchestrator.

Security's open finding (medium, non-blocking): `mapi_client` checks only DLLPath/DLLPathEx. A provider registered through Windows Installer (MSIComponentID, no DLLPath) would hide Mail. This matches the design's detection rule, and it gives an attacker nothing. It is a compatibility risk for the live check.

## For you (human): Windows live check, docs/run-from-source.md steps 6-8
1. Classic Outlook or Thunderbird as the default mail program: Share → Mail opens a message with the PDF attached and the file name as subject.
2. A machine with no MAPI client: no Mail item, the web-mail hint is shown, Show in folder and Copy file work.
3. Show in folder with spaces and Cyrillic in the name: Explorer opens with the file selected.
4. Copy file, then paste into Explorer and a chat app: a real file arrives.
5. Telegram installed: the chat picker shows the file. Not installed: no item.
6. WhatsApp desktop and the web targets (WhatsApp, Evernote) open as described in the steps.
7. If Mail is missing on a machine that has a mail client, note which client it is. It may be the Installer-registered MAPI case above.
