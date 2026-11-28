# Security review, round 2

Verdict **needs_human**. I recommend fixing the library path validation before release.

## Findings

- **High — library path redirection.** In round 1, Security rejected the library for trusting attacker-controlled filesystem entries and following links during permission repair. The round 2 fix checks ownership and modes, rejects links at the library and file entries, and tests a writable plain parent. However, `pdf_signer/library/store.py:58` resolves the configured parent before `ensure_safe_parent` checks it at line 61. When the configured XDG base includes a component controlled by another local account, that account can redirect the application to another user-owned `pdf-signer` directory under a trusted parent. The checks then see only the destination. The app can read the wrong signature library, repair permissions on the unintended directory, or modify its index. The ownership check still blocks an attacker-owned destination. This is a new variant of the round 1 filesystem trust issue. Decide whether to require trusted ancestor resolution or accept redirection from a shared XDG base as a limitation. I recommend requiring trust checks on the configured path before following links, allowing only deliberately supported aliases whose origin and destination are trusted.
- **Medium — unbounded compressed scan input.** At `pdf_signer/library/scan_source.py:96`, both phone codecs read the whole compressed stream before the application's pixel check at line 97. The installed pillow-heif plugin takes the eager path when passed a stream without a filename, and the installed Pillow AVIF plugin calls `self.fp.read()` during open. A large file opened by the user can exhaust memory or stall the UI even if the image dimensions fit the limit, risking unsaved work. Bound compressed input before invoking either decoder and return the localized size error.

## Reviewed

- Reviewed the task diff from `2ab9009`, the design and architecture contracts, the earlier Security rejection, the storage fix and its tests, and the user-approved codec change. Traced metadata and PNG validation, path and permission checks, atomic writes and corrupt-index recovery, scan import and decoder errors, packaged fonts, signature overlays, and PDF baking and saving. Checked the changed source for command execution, credential literals, and logging of library paths and image content. The password literals found were synthetic encrypted-PDF test fixtures.
- The prior leaf-entry cases have coverage for symlinks, hard links, foreign ownership, permission-repair failure, and FIFOs. The POSIX permission skip is platform-specific. The HEIF/AVIF skips are conditional on codec support needed to generate fixtures. None triggered here.
- The approved direct codec dependencies are pinned. The diff contains no dependency lockfile change. Reviewed installed package metadata, bundled codec versions documented in THIRD_PARTY.md, the upstream release notes, and the installed decoder entry points. [Pillow 13.0.0](https://pillow.readthedocs.io/en/stable/releasenotes/13.0.0.html) · [pillow-heif 1.9.0](https://github.com/bigcat88/pillow_heif/releases/tag/v1.9.0) · [libheif 1.23.7](https://github.com/strukturag/libheif/releases/tag/v1.23.7) · [libavif 1.4.2](https://github.com/AOMediaCodec/libavif/releases/tag/v1.4.2)

## Verification and changes

- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 /home/alex/code/pdf-signer/.venv/bin/python -m pytest -p no:cacheprovider -q -rs` — 209 passed in 22.76 seconds, zero skipped.
- `python -m pip wheel --no-deps --no-build-isolation` using the project venv and a temporary archive of HEAD — built `pdf_signer-0.1.0-py3-none-any.whl`.
- `python -m pip check` in the project venv — no broken requirements. The `pip-audit` executable and module were absent, so an automated vulnerability audit did not run.
- `git diff --check 2ab9009 -- '*.py' '*.toml' '*.md'` reported a blank line at EOF in `tests/scan_factory.py` and trailing whitespace in `tests/test_tester_adversarial.py`. All changed Python files are within 300 lines.
- The two findings are from source inspection. Windows, macOS, and the user's live check with a real scan, CV, PDF form, Okular and Firefox were outside this run. Only these two handoff files were created.
