# Task 001, round 4

**Verdict**: approved for the PDF-link correction.

## Read

- The approved design, task contract, architecture sections for coordinates and the viewer, the previous handoffs and the round 3 human notes.
- The document wrapper, page strip and page items, translation catalogs, installer and viewer tests.

## Changed

- `core/links.py` and `core/document.py` expose canonical page link hotspots. The viewer previously drew page images without loading annotations or handling link input. Named destinations use the page index resolved by PyMuPDF. Unsupported annotations omitted by PyMuPDF's link reader retain a hotspot for blocked-action feedback.
- `ui/page_links.py`, `ui/page_item.py`, `ui/page_view.py` and `ui/main_window.py` add lazy per-page hit testing, a pointing cursor and an escaped address tooltip, internal navigation and validated desktop handoff. Unsupported links and failed system handoffs use the status bar. Added English and Russian messages and documented the behavior in `docs/architecture.md`.
- `tests/test_links.py` exercises the actual Qt mouse path at a changed zoom on unrotated and rotated/cropped pages. The desktop call is intercepted to check the exact URLs without launching external applications. The test includes direct and named local destinations, file and JavaScript URIs, and Launch and JavaScript actions.

## Ran

- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q tests/test_links.py` failed on the baseline with `2 failed in 0.19s` at the cursor assertion. With the explicit JavaScript action regression added, it failed before the fallback with `2 failed in 0.21s` at the blocked-status assertion. After the fallback, it reported `2 passed in 0.22s`.
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` on the final changes reported `32 passed in 1.16s`. The 120-page viewer test opens a generated PDF, checks lazy rendering and drives Ctrl+F search through the UI, including a hit on a 90-degree page.
- `git diff --check`, `bash -n install.sh` and `bash -n uninstall.sh` exited 0. `.venv/bin/python -m pip check` reported `No broken requirements found.` with a warning that the user pip cache was unwritable.
- `./install.sh` with a temporary HOME, `PIP_NO_INDEX=1` and a local wheelhouse reported `Successfully built pdf-signer` and installed `pdf-signer-0.1.0`. `desktop-file-validate` exited 0. An earlier pass in this round also confirmed that a second install exited 0 and that the desktop entry contained `MimeType=application/pdf;`.
- Ran `timeout 2 "$HOME/.local/bin/pdf-signer" <generated PDF>` offscreen once for a generated 120-page PDF and once for a separate 90-degree single-page PDF. Both added the provided path to recent files and reached the deliberate timeout (exit 124).
- `./uninstall.sh </dev/null` exited 0. The temporary HOME contained only `.config/pdf-signer/settings.json`, `.local/share/pdf-signer/library.json` and `.local/share/pdf-signer/signatures/sample.png`. The seeded signature contents were preserved.

## Open checks

- Live browser and mail handler dispatch and KDE/Wayland hover behavior remain for the tester, including the two HTTPS links on page one of the user's CV. ShellCheck is unavailable in this environment. The project specifies no formatter or Python linter command.

## Noticed, not touched

- The longer round 3 human notes also list thumbnail-specific shortcuts and persistence. Those are absent from the round 4 handoff's link-only issue and remain outstanding. The dock-divider resizing in `pdf_signer/ui/main_window.py:47` was preserved.
