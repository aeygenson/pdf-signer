# Architect review, task-003 round 2 (HEIC/HEIF/AVIF import)

## Read
`pdf_signer/library/scan_source.py`, `pyproject.toml`, `THIRD_PARTY.md`, `tests/test_scan_heif.py`, the user's decision (round-02/04-human) and the developer's notes.

## Result: approved
- Pins match the user's decision: `Pillow==13.0.0`, `pillow-heif==1.9.0`. This is a new dependency, and the user approved it explicitly.
- The import is optional and read-only. Without `pillow_heif` the picker does not offer HEIC/HEIF and PNG still loads, and the tests cover that case. AVIF is offered only when Pillow's own codec is present, so it costs no extra dependency.
- Orientation, the 80 MP pixel limit and error mapping to `ScanError` match the existing loaders. The sheet is converted to an opaque in-memory QImage, and the existing ink extraction is unchanged.
- `THIRD_PARTY.md` lists the exact versions and licences. It records the x265 GPL-2.0-or-later source header against the wheel's "GPLv2" notice, so the AGPL compatibility check the user asked for was done.
- The test skips in `tests/test_scan_heif.py` are conditional on a missing encoder, and each states its reason. The developer reports none triggered.

## Not run
I have no shell in this role, so I did not re-run the tests. I rely on the developer's reported 204 passes. The tester should re-run the full suite.

## Still open
The user's live check (typed and scanned signatures, sign the CV and a form, open in Okular/Firefox) has not happened yet. It belongs to the final review.
