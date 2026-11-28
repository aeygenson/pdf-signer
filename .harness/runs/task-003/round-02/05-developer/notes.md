# Task 003 round 2 developer finish

## Read

Reviewed the human codec decision and earlier handoffs, the signature task design and architecture, the scan loader and dialog, and the font, scan, library and PDF tests. Checked the installed wheel's `LICENSES_bundled.txt` against x265 4.3's `COPYING` and upstream `source/x265.h` lines 7–10. The header grants GPL-2.0-or-later.

## Changed

- `pyproject.toml` pins Pillow 13.0.0 and pillow-heif 1.9.0 for the standard install. `scan_source.py` offers HEIC and HEIF when the optional import succeeds and AVIF when the approved Pillow wheel provides that codec. The picker uses its existing translated format placeholders. Phone photos open read-only and become opaque sheet images in memory for the existing ink extraction. Libheif applies HEIF container rotation and mirroring. Pillow applies AVIF orientation through EXIF transpose.
- `THIRD_PARTY.md` records the exact codec versions and their licences, including the distinction between the x265 source grant and the wheel notice.
- `tests/test_scan_heif.py` generates images with the approved codecs and checks orientation, ink colour, malformed and missing inputs, rejection at the pixel limit, and PNG loading with pillow-heif unavailable. The Linux wheel provided both encoders, so no skips were triggered. The existing POSIX mode test also ran.

## Ran

- Before implementation, `QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_scan_heif.py` reproduced four failures with two passes. After implementation, the new tests and `tests/test_scan_source.py` gave 14 passes.
- `QT_QPA_PLATFORM=offscreen python -m pytest -q` gave 204 passes in 22.90 seconds, including line count and translation checks. Python 3.14 and pytest 9.0.2 were used.
- `PIP_NO_INDEX=1 python -m pip wheel . --no-deps --no-build-isolation` built the wheel. Installed it into a temporary directory and verified the codec pins, scanner filter and all eight font and OFL pairs from outside the checkout.
- `git diff --check` and `python -m compileall -q pdf_signer tests` passed. The project specifies no formatter or linter command.
- Eight synthetic cutouts retained 99.33–100% of core ink samples at alpha 128 or higher and left 100% of sampled pixels beyond three pixels from the truth mask transparent. A 900 × 400 preview built in 14.11 ms and cached slider updates averaged 3.27 ms. At 4× zoom the baked PDF's mean absolute RGB difference from the reference was 0.662–1.634 on a 0–255 scale. Reopened images retained their stored dimensions and soft masks. Corner probes verify `rotate=item.turn` for 0°, 90°, 180° and 270°.

| Font | Russian Cyrillic glyphs verified from file |
| --- | ---: |
| Marck Script | 66/66 |
| Bad Script | 66/66 |
| Caveat | 66/66 |
| Great Vibes | 66/66 |
| Dancing Script | 0/66 |
| Allura | 0/66 |
| Alex Brush | 0/66 |
| Sacramento | 0/66 |

## Pending live check

- Create typed signatures and initials for both people using Latin and Cyrillic. Import a real scan or phone HEIC, cut four items from the same sheet, adjust straightening and sensitivity, and check both previews. Restart to confirm the library and reassigned hotkeys persist.
- Sign the CV and PDF form, including a 90° page. Move, resize and undo before saving. Reopen in Okular and Firefox and check placement, transparent edges and print sharpness. This round used Linux offscreen tests. Real documents, desktop rendering and other platforms remain unverified.

## Noticed, not touched

No unrelated issues surfaced in this round.
