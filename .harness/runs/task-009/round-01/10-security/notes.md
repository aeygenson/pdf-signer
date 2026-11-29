# Security review for task-009, round 1

**Approved.** No high or critical security findings. One low-severity menu contrast defect goes to the architect.

## What I read and checked

- Compared the task's project diff with `d556d33` and read the design, hover addendum, changed code and tests, and the existing action registration, signature previews, theme and private settings storage paths.
- Traced settings JSON to the three-value validation and Qt enum lookup. Settings saves still use the existing atomic write with mode `0600`. SVG filenames come from the fixed action map and palette values become hex colours. Document, command-line, recent-file, and signature-library data do not feed icon paths or SVG markup. The change adds no production subprocesses, network calls, or secret-bearing logs.
- Compared all 33 SVGs and the licence byte for byte with Lucide 1.84.0. All matched. The checked-in SVGs contain no external references or active content. No dependency, lockfile, build metadata, or installer change. [Lucide 1.84.0](https://github.com/lucide-icons/lucide/releases/tag/1.84.0)
- Reviewed PY-TOOL-2 suppressions individually. `ui/icons.py:128` and `ui/toolbar_style.py:96` suppress N802 for required Qt override names (PY-NAME-6). `tests/test_icons.py:245` suppresses S603 for a fixed argument list using the current interpreter, an isolated build directory, a timeout, and no shell (PY-SEC-2). Existing settings suppressions and gate configuration are unchanged.

## What I changed

Wrote this note and the handoff. Build products, test caches, and smoke-test settings stayed in temporary directories.

## What I ran

- `python -m pytest -q -rs -p no:cacheprovider --basetemp <temp>/full` with offscreen Qt and the project virtual environment. Final run had 424 passed and 2 skipped. Both skips involved the native network namespace probe. The first run had two Ruff gate failures from my invalid `RUFF_NO_CACHE=1` setting, which I corrected by using a temporary cache directory. The next run hit a transient `ProcessLookupError` in the unchanged converter test's `/proc` probe. That case passed in isolation and in the final full run.
- The targeted icon, settings, and i18n suite had 21 passed. Ruff lint and format and mypy passed independently across 168 files and in the final suite. `git diff --check` passed for the project diff.
- `python -m pip wheel . --no-deps --no-build-isolation` and `pip install --no-deps --target <temp>/installed` succeeded from a temporary source copy. The installed package rendered all 33 icons with QtSvg from PySide6-Essentials 6.12.0 and contained both attribution files.
- Opened the File menu in offscreen Fusion and selected Open via the keyboard. Switching from dark to light without closing the menu kept the row selected but changed the icon from white to dark on the blue highlight. The still-selected action should use the new palette's highlighted foreground. See `pdf_signer/ui/toolbar_style.py:76`.

## Still open

KDE/Wayland HiDPI live acceptance and native Windows/macOS behavior were outside the offscreen run. `pip-audit` was unavailable on PATH and in the project virtual environment. The review found no dependency change.
