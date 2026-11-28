# Task 003 security review, round 3

**Approved for the architect handoff.** No high or critical security findings remain in the reviewed change.

## Review

- Reviewed the task diff against `2ab9009`, the design and its risks, the architecture, earlier security findings, and the user's round 2 and 3 decisions. Traced private storage, permissions, atomic staging, corrupt-index recovery, scan decoding, typed rendering, overlay placement and PDF baking. The changed code contains no hardcoded credentials, user-controlled command execution, or application logging of signature images or full library paths. Encrypted-PDF test passwords are synthetic.
- The private-group exception checks the current user's primary GID, the matching user and group names, listed group members and enumerated primary accounts. The Linux tests cover trusted 775 ancestors, shared groups, extra members and accounts, foreign owners, symlinks and writable ancestors. They check that rejected access leaves library contents and modes intact and shows the translated error in the status bar, Signature menu and Manage dialog. Private-group validation relies on the system account database's reported membership.
- The open-document cutout uses the authenticated document already in memory. The selection renders at 300 DPI under a pixel cap. Tests exercise an encrypted input, rotated pages, a vector signature and an image signature while forbidding PDF reopen and export calls. Only the selected PNG goes through the library's private storage path.
- The pinned Pillow and pillow-heif dependencies were authorized by the user. This round changes neither dependency pins nor lockfiles. The previous security review records the upstream release-note and bundled-codec checks. The POSIX skips apply to platform-specific filesystem semantics. The HEIF and AVIF skips apply when fixture encoders are unavailable. None triggered on Linux. The new POSIX test has a Windows collection defect described below.

## Open findings

- **Medium, `pdf_signer/settings.py:57`.** The settings leaf still uses the pre-existing `Path.read_text()` after the new ancestor checks. A malformed local restore with a FIFO at `settings.json` can block startup. A symlink at that leaf is followed. Use the existing private-file reader with a size bound and fall back to defaults on unsafe input. This is the same follow-up recorded in round 2.
- **Medium, `tests/test_tester_private_group.py:2`.** The new test imports POSIX-only `grp` and `pwd` during collection, before pytest can apply the platform skip. Windows collection fails with an import error. Move the imports inside the POSIX-only test helper or use pytest's conditional import mechanism. This finding is from source inspection.

## Verification

- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 /home/alex/code/pdf-signer/.venv/bin/python -m pytest -p no:cacheprovider -q -rs` passed **241 tests** in 23.53 seconds with zero skips or failures.
- `/home/alex/code/pdf-signer/.venv/bin/python -m pip wheel --no-deps --no-build-isolation` built the wheel from a Git archive under `/tmp`. The wheel contains all eight handwriting fonts and their eight OFL files.
- `pip check` found no broken requirements. The `pip-audit` command and module were unavailable, so an automated dependency vulnerability audit did not run. The scoped source and documentation diff passed `git diff --check`. Changed Python files are within 300 lines.
- Windows and macOS execution and the user's live check with a real scan and external PDF viewers remain unverified in this round. Only the two harness inbox artifacts were written.
