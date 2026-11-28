# Task 002 security review, round 2

**Verdict: needs_human.** Whiteout can still export covered text in a retained PDF object. This is a second instance of the retained-content disclosure raised in round 1.

## Finding

- **High — `pdf_signer/core/bake.py:38`.** A two-page synthetic PDF reused a Form XObject containing “Sample word”. Only the first page showed the text. After applying Whiteout there and reopening the baked PDF, ordinary page extraction returned two empty strings, but a decoded Form XObject stream still held the original text. A recipient of the saved PDF can recover information the sender expected Whiteout to remove. This is new in task 2. The round 2 check at lines 40–48 tracks affected image streams. Shared form streams can survive the final garbage collection through a reference from another page.

## Decision requested

- **Round 1 Security, `pdf_signer/core/bake.py:55` at that revision.** A clipped, shared bitmap retained the covered pixels. The rejection asked for removal from retained objects or refusal when safe removal could not be verified.
- **Round 2 Developer, Architect and Tester, `pdf_signer/core/bake.py:38–48`.** The image check now refuses to save when an affected original image survives. The shared bitmap regression passes. The retained Form XObject is a separate PDF object type with the same disclosure mechanism.
- **Recommendation.** Keep the approved removal guarantee. Have the developer address retained content across object types and refuse to save when removal cannot be verified. The alternative requires an explicit change to what Whiteout promises before a user shares the result.

## Checked

- Compared the task against `29847e8` and read the source, tests, design and architecture sections, plus the round 1 human decisions and Security rejection and the round 2 handoffs. Reviewed the CLI, picker, recent-file and drop inputs, PDF parsing and link activation, password retry and cancel, date and overlay inputs, and save path and staging boundaries. Passwords go through a masked dialog and authentication, with no application persistence or logging path found.
- The round 2 tests exercise private POSIX staging during a simulated verification failure and a private final plaintext destination. The destination remains unchanged on failure. The new skip at `tests/test_password_pdf.py:99` guards a new POSIX mode-bit test on platforms where those mode bits are unavailable. All cases ran in this review. Other password and atomic-save coverage remains active.
- No dependency declaration or lockfile changed. No analyzer suppression found in the reviewed project diff. The existing link scheme checks remain in place. The design records the vector line art preservation choice, rotated and cropped page coverage, font subsetting and in-memory PDF copies.

## Commands and results

- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q -p no:cacheprovider` → `91 passed in 7.89s`.
- Built from a temporary `git archive HEAD` source copy using `/home/alex/code/pdf-signer/.venv/bin/python` and `setuptools.build_meta.build_wheel("dist")`. The ZIP inspection located both font files and printed `Verified pdf_signer-0.1.0-py3-none-any.whl`.
- Used `PYTHONDONTWRITEBYTECODE=1 /home/alex/code/pdf-signer/.venv/bin/python -` for an in-memory PyMuPDF Whiteout check with synthetic content. It printed `Extracted page text: ['', '']` and `Original text in decoded form stream: True`.
- `git diff --check 29847e8 -- pdf_signer tests docs THIRD_PARTY.md` reported two trailing spaces in the bundled licence.

## Changes and pending checks

- Created only the two harness inbox reports. No project source or test files changed.
- `pip-audit` was absent from PATH and the project virtual environment, so no dependency vulnerability audit ran.
- This review used Qt offscreen. The round 1 KDE/Wayland thumbnail approval is recorded. Live editing and saving with the user's CV were outside this review.
