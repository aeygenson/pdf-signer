# Security review, task 002 round 2

**Approved.** No high or critical findings remain within the user-approved scope.

## Reviewed

- Compared the task against pre-task commit `29847e8`. Checked the design and risk list, earlier security handoffs, and the latest user decision in round 2, step 17. The English and Russian tooltip, status tip and overwrite confirmation use the narrowed Whiteout wording. The design records the accepted residual cases for vector outlines, metadata and accessibility text. The retained-content verifier and fallback remain in the save path.
- Traced PDF inputs from the file picker, CLI, recent files and drops through parsing and password retry. The password entry is masked, stays local to authentication, and is absent from the recent-file and settings writes. The test passwords belong to generated fixtures. Page links still pass through the existing URL restrictions.
- Checked the Save As source-path and file-alias checks, overwrite confirmation, temporary-file permissions, verification before replacement and failure cleanup. Decrypted output and its staging file use mode `0600` on POSIX. The test skip at `tests/test_password_pdf.py:99` gates POSIX mode-bit assertions on non-POSIX platforms. All four parameter combinations ran here.
- Checked the dependency and lockfile diff and searched new Python lines for check suppressions and process execution. No dependency pins or lockfiles changed. The new subprocess call is in the thumbnail test and uses an argument list without a shell.

## Changed

- Wrote the two harness inbox files only. The build ran from a temporary source copy.

## Commands and results

- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q -p no:cacheprovider` → **126 passed in 8.75s**. This includes thumbnail pixel checks at DPR 1, 1.5 and 2, both Whiteout wording cases, generated encrypted PDFs and save-failure checks.
- In a temporary copy made with `git archive HEAD`, `/home/alex/code/pdf-signer/.venv/bin/python -m pip wheel --no-deps --no-build-isolation --wheel-dir "$build_dir/wheels" .` → successfully built `pdf_signer-0.1.0-py3-none-any.whl`. A ZIP integrity and byte comparison check verified the bundled font and licence.
- `/home/alex/code/pdf-signer/.venv/bin/python -m pip check` → `No broken requirements found.`
- `git diff --check 29847e8 HEAD -- . ':!.harness'` → no output, exit 0.

## Checks outside this run

- No dependency vulnerability scan ran. `pip-audit` was unavailable on PATH and in the project environment.
- The earlier KDE/Wayland thumbnail check was approved by the user in round 1. Live CV editing and saving, and Windows/macOS checks, were outside this offscreen review.
