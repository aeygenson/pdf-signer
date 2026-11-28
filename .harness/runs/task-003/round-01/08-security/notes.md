# Task 003 security review

**Rejected.** The signature library follows filesystem links and treats a failed permission change as nonfatal. The developer should enforce the private library boundary before using the index or images. This is the first security review of task 003.

## Findings

- **High** at `pdf_signer/library/store.py:61` and `pdf_signer/core/fsutil.py:11`. The library follows links during permission repair, reads and writes. An account that can pre-create or replace entries under a shared or misconfigured XDG data base can supply a library directory it controls. A failed `chmod` leaves that directory in use. Even with 0600 image files, the directory owner can replace the index or image entries and cause the victim to place a substituted signature. File symlinks also let the startup permission pass change modes outside the library. This is new in task 003. Validate the storage directories and file objects without following untrusted links, verify POSIX ownership and permissions before use, and report the localized storage error if privacy cannot be enforced. Preserve valid PNGs on failed validation.
- **Medium** at `pdf_signer/library/store.py:37`. The bounded reader opens paths before establishing that they are regular files. Startup's `is_file()` only controls permission repair, and its PNG existence check accepts nonregular entries. A FIFO left in a restored library or planted by a writer with access to the library can block startup, recovery or thumbnail loading on the GUI thread. This is new in task 003. Apply the regular-file check to the actual opened object and ensure opening special files cannot block.

## Read and checked

- Reviewed the project change against `2ab9009`, the relevant design and architecture sections, the task's Risks, the prior handoffs, and the existing settings and PDF save boundaries. Traced configured paths, index parsing, PNG validation, permission repair, atomic staging, recovery and deletion, scan decoding, typed rendering, thumbnails and PDF embedding. Reviewed the documented last-writer-wins decision for two instances.
- JSON IDs are constrained before path construction. The explicit application logs in the new paths use fixed text, counts or exception types. Found no hardcoded credentials or new command execution in the task diff. The requirements and build configuration are unchanged and there is no lockfile change. The POSIX-only `skipif` in `tests/test_library_store.py:88` is appropriate for checking mode bits and did not skip on this run.

## Ran

- `QT_QPA_PLATFORM=offscreen QT_SCALE_FACTOR=1 PYTHONDONTWRITEBYTECODE=1 /tmp/claude-1000/v/bin/python -m pytest -q -p no:cacheprovider` — **181 passed**, zero skipped, 22.21 s.
- Wheel build from a Git archive in `/tmp` with `PIP_NO_INDEX=1 PIP_FIND_LINKS=/tmp/pdf-signer-round2.eaaluG/wheelhouse /tmp/claude-1000/v/bin/python -m pip wheel --no-deps --wheel-dir <temp>/wheels .` — succeeded. Archive inspection found all eight handwriting font files and their eight OFL texts. The initial `--no-build-isolation` attempt failed because the test environment did not contain setuptools. The successful isolated build used the pinned backend from the local wheelhouse.

## Changed and outstanding

- Wrote only the two requested harness inbox files. The findings above are from source inspection. Existing tests exercise ordinary POSIX files and malformed JSON but do not cover these filesystem cases.
- `pip-audit` was unavailable on PATH and in the test environment. The final real-scan, CV and form check in Okular or Firefox belongs to the user. The earlier live check covered the intermediate typed-signature feature.
