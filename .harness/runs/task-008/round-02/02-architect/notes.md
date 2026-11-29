# Architect review, task-008 round 2

Read: pdf_signer/core/convert.py and the test names in tests/test_convert_libreoffice.py.

- The format gate (`_has_office_format`) now checks the file's content (OLE, WordPerfect-style prefixes, RTF, zip) instead of the extension. A valid RTF or Office file under another supported extension is therefore accepted, which was the round 1 tester's complaint. LibreOffice detects the real format itself.
- Plain text saved under an office extension is still refused with `convert.failed`. Tests cover both cases (RTF under another extension, mislabeled plain text).
- The earlier design points are unchanged: temp copy of the source, temp profile, macro security level 3, `run_tree` with timeout and cancel, output validated with PyMuPDF, and a log line with extension and outcome only.

Not run: I have no shell in this role, so I did not run the test suite. The developer reports 391 passing; the tester should confirm.

Still for the user after the tester: the live check on KDE/Wayland (open and drag-and-drop a Cyrillic .docx, sign, save as `_signed.pdf`, view in Okular, open while LibreOffice is running, cancel a conversion).
