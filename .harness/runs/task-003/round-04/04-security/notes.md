# Task 003 security review, round 4

**Approved.** No high or critical security findings remain. The round-four test module loads with both POSIX-only imports blocked.

## Reviewed

- Compared the task diff against `2ab9009` and the round-four diff against `2ec18e0`. Read the design risks, architecture, earlier security findings and user decisions. Checked path derivation, ancestor trust and private-group membership, library permissions and file types, atomic writes, corrupt-index recovery, scan decoders and input limits, typed rendering, overlay image handling and PDF saving. The open-document cutout renders from the authenticated document and stores only the selected PNG.
- The signature code contains no hardcoded credentials, new subprocess execution or application logging of signature images or full library paths. Test PDF credentials are synthetic. Pillow and pillow-heif retain the user-authorized pins whose release notes and bundled codecs were reviewed in round two. No lockfile changed.
- Reviewed the skips flagged by the harness. The library and adversarial storage tests gate POSIX modes or FIFOs. The phone-format tests require encoders to generate fixtures. The round-four change preserves all assertions and skip conditions. Zero skips applied on Linux.

## Open finding

- **Medium, `pdf_signer/settings.py:57`.** The settings loader still uses the pre-existing unbounded `Path.read_text()` after the ancestor checks. A malformed restore into a trusted config directory can leave a FIFO at the settings filename and stall startup. A symlink at that leaf is followed. Read through the bounded private-file helper and fall back to defaults for unsafe input. The same finding was recorded in rounds two and three.

## Verification

- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 /home/alex/code/pdf-signer/.venv/bin/python -m pytest -p no:cacheprovider -q -rs` passed all **241 tests** in 23.75 seconds with zero skips.
- A Python `runpy.run_path` check blocked imports of `grp` and `pwd` and loaded all six test functions in the changed module.
- `python -m pip wheel --no-deps --no-build-isolation` built the wheel from a Git archive under `/tmp`. Archive inspection found eight handwriting fonts and eight OFL files.
- `python -m pip check` found no broken requirements. The `pip-audit` executable and module were unavailable, so no automated dependency vulnerability audit ran.
- `git diff --check 2ab9009 HEAD -- '*.py' '*.toml' docs THIRD_PARTY.md` passed. The check including bundled OFL texts reports CRLF and trailing whitespace in those texts.
- Native Windows and macOS runs and the user's real-scan check in Okular and Firefox were outside this verification. Only the two inbox artifacts were written in the workspace.
