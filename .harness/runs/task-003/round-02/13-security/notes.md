# Task 003 security review, round 2

**Approved.** The prior high-severity storage finding is closed. The configured path is checked before resolving any links, including when locating the settings directory. POSIX checks reject foreign-owned or writable ancestors, with an exception for system-owned sticky directories where other users cannot replace trusted children. Library entries are checked for type and ownership, and unsafe paths fail closed. Scan imports check regular-file type and a 64 MiB limit before opening the decoder. AVIF also uses a capped read, and HEIF passes a filename for lazy reading.

## Remaining finding

- **Medium** at `pdf_signer/settings.py:57`. The touched settings loader still uses the pre-existing unbounded `Path.read_text()` on the settings leaf. A malformed local restore containing a FIFO at `settings.json` in an otherwise trusted configuration directory can block startup waiting for a writer. The same call follows a symlink at the leaf. A normal local account outside the private directory cannot plant those entries after the parent checks. Apply the regular-file and nonblocking open checks already available for library entries, with a bounded settings read that falls back to defaults on unsafe input.

## Review

- Compared the task change against `2ab9009` and reviewed the design and architecture, their risks, the previous security handoffs, and the user's follow-up decisions. Checked path derivation, index and PNG validation, permissions and atomic staging, corrupt-index handling, scan decoding and UI errors, packaged fonts, signature overlays, and PDF baking and saving. The approved design explicitly treats an empty index as defaults without writing. The prior concern about orphaned PNGs after an empty index is therefore recorded as specified behavior.
- No hardcoded credentials, new application command execution, or application logs containing signature image contents or full library paths found. The PDF passwords found in tests are synthetic. The acceptance coverage for placement, rotation, image sharpness and transparency passed. Real-scan quality and Okular/Firefox interoperability remain part of the user's live check.
- The user authorized the two pinned codec dependencies. No lockfile changed. Reviewed [Pillow 13.0.0](https://pillow.readthedocs.io/en/stable/releasenotes/13.0.0.html), [pillow-heif 1.9.0](https://github.com/bigcat88/pillow_heif/releases/tag/v1.9.0), and [libheif release notes](https://github.com/strukturag/libheif/releases). The POSIX skips guard platform-specific semantics and the phone-format skips require encoder support to create fixtures. None triggered in this run.

## Verification

- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 /home/alex/code/pdf-signer/.venv/bin/python -m pytest -p no:cacheprovider -q -rs` passed with **227 tests**, zero failures and zero skips in 22.59 seconds.
- `/home/alex/code/pdf-signer/.venv/bin/python -m pip wheel --no-deps --no-build-isolation -w <temp>/wheels .` succeeded from a Git archive of HEAD under `/tmp`. The wheel contains eight handwriting fonts and eight OFL texts.
- `pip check` reported no broken requirements. The `pip-audit` executable and module were unavailable, so the automated dependency audit did not run.
- `git diff --check 2ab9009 -- '*.py' '*.toml' docs THIRD_PARTY.md` passed. Including bundled OFL texts reports upstream whitespace and CRLF line endings.
- Linux was verified. Windows, macOS and the user's live check were not run. The settings finding is based on source inspection. Only the two harness inbox artifacts were written.
