User live check, second item: links in the PDF are not clickable. Add clickable links in this task (keep the thumbnail work from this round).
- Web links (PDF link annotations with a URI): the mouse cursor becomes a pointing hand over the link area and a tooltip shows the full address; a left click opens it in the system default browser through QDesktopServices.openUrl. The app itself makes no network request.
- Only http, https and mailto addresses open. Any other scheme (file:, javascript:, smb:, launch actions, and so on) is not opened; the status bar shows a translated message instead.
- Internal links (go to a page or a named destination in the same document) scroll the strip to that page.
- Link areas use the same canonical -> display mapping (core/geometry) as search highlights, so they are correct on rotated pages and at every zoom.
- Read links in core (no widgets), for example core/links.py returning (page, canonical rect, kind, target); the UI part in a small separate ui module. All new strings in ru and en. No file over 300 lines.
- Tests: a generated PDF with a URI link, a page link and a file: link; the hit test finds the right link at a point on an unrotated and a 90-degree page; http/https/mailto are allowed and file:/javascript: are refused (patch openUrl in the test, never open a real browser).
The user's CV (~/Downloads/Alex Eygenson CV/Alex Eygenson CURRICULUM VITAE_27_11_26.pdf) has two https links on page 1; the user will check them live.

Thumbnails, round-3 work is incomplete against the user's request (round-02/11-human): keep the divider resizing, and ALSO add
- Ctrl+mouse wheel over the thumbnails panel and View menu items "Larger thumbnails" / "Smaller thumbnails" (tr keys ru/en) to change the size, range 100-400 px;
- the chosen size persists in settings.json as a new field with a default (architecture section 5); invalid -> default, out of range -> clamped; tests for this;
- page number under each thumbnail, current page highlighted.

Docs changed by the user's decisions since your last step (read them): docs/design.md 3.1 (links), 8a (cross-platform rule), 10 (task order: signatures are task 3, forms task 4, Windows/macOS task 6); docs/architecture.md section 2 table and section 11 (cross-platform rule). Make sure the task-1 code follows section 11: no Linux-only assumptions outside paths.py and packaging/.