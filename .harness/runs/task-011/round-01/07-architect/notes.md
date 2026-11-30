# Architect final review, task-011 round 1

Read: security's handoff, `pdf_signer/core/convert_archive.py`, `word_guard.py`, and grep of `docs/design.md`. I ran no tests.

Verdict: rejected. The work matches the design in outline, but security's medium finding is still open. Only the developer can fix it, because it needs a code change.

- Medium, `pdf_signer/core/convert_archive.py`: the ZIP preflight accepts any compression method. `word_guard.py:106` already allows only STORED and DEFLATED. Apply the same rule in convert_archive. Reject other methods and encrypted entries through the normal `convert.failed` path, and add a regression test with an LZMA member.
- Low, `docs/design.md` 3.8: my grep for "offline" and "network" found no match in that file, so I did not confirm the wording security describes. The developer should re-check the section and state when network isolation applies. On Windows and macOS only links-disabled LibreOffice profile settings are used, and task-010 Q2 records that residual risk.

After these fixes the work can return for a final review. Then it goes to the human for the Linux live check: open a PDF and a .docx, and try the shortcuts.
