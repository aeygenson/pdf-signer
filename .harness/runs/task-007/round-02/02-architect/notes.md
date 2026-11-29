# Architect review, task-007 round 2

Verdict: approved.

## Read
- Round 2 developer notes and handoff.
- `pdf_signer/core/forms_audit.py` (new, 64 lines).
- The `pdf_signer/core/bake.py` changes (297 lines) and the `pdf_signer/core/forms_read.py` size (237 lines).
- Round 1 security notes, to see which rejection this round answers.

## Findings
- The round 1 security rejection was about field payloads surviving in flattened whiteouts. Round 2 fixes it by collecting the covered widget, parent and indirect V/DV/RV object IDs before flatten (`bake.py:63`). It then checks the serialized candidate and raises the existing `save.retained_content` error before any file replacement (`bake.py:152`). This matches the design's behaviour-on-failure rules.
- Reading widgets one by one means a malformed widget no longer breaks the other fields or the tab order. The logs carry counts only.
- All files are within 300 lines. Nothing from Out of scope or Ask first was done. No new dependency.

## Not run
I did not run the tests. The developer reports 325 passed, plus clean ruff and mypy. The tester should re-run them.

## Left for the user
The live check on KDE/Wayland is still open: fill the sample form, Tab through the fields, save, open the file in Firefox and Okular, then Make flat.
