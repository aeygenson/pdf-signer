# Task 002 security review, round 2

**Verdict `needs_human`.** The Whiteout save path can retain an unredacted embedded page preview. This is another instance of the retained-content disclosure.

## Finding and decision

- **High, `pdf_signer/core/bake.py:50`.** New in task 2. Consider an input PDF whose page has a `/Thumb` image showing the original page, including the area the user covers. The normal bake path applies page-content redaction and audits images used by the page. The separate `/Thumb` reference is outside that audit. The output prunes unreachable objects, and the page still references its original preview. The text audit does not inspect image pixels. A recipient could see covered content in that preview even when the saved page renders correctly. This finding is from code inspection. The raster fallback clears `Thumb` at `pdf_signer/core/whiteout.py:61`, but the preview alone does not trigger it.
- **Round 1, Security, `pdf_signer/core/bake.py:55` at that revision.** A shared bitmap kept covered pixels in a reachable image stream. The developer added verification of image streams identified through page rendering and resources.
- **Round 2, Security, `pdf_signer/core/bake.py:38` at that revision.** A shared Form XObject kept covered text in a reachable stream. The user approved removal across object types, a verified 200 dpi fallback, and preservation of genuinely visible repeats. The developer added the stream verifier and fallback. That fix handles the covered cases in the new suite, and the normal path still leaves the separate page preview outside its checks.
- **Decision requested.** Confirm whether to keep the removal guarantee and have the developer account for retained previews and other reachable content outside the page interpreter, or explicitly narrow the guarantee before sharing output. I recommend keeping it. Strip or rebuild affected embedded previews and verify the original preview data cannot survive in the final bytes. Add a regression that checks the saved preview as well as the rendered page.

## What I checked

- Compared Task 2 against pre-task commit `38f2145`. Reviewed the design and architecture, Task 2 risks, earlier findings and user decisions, and current code and regression tests.
- Traced CLI, file picker, recent files and drops into PDF parsing, and reviewed link activation, overlay and date inputs, password retry and cancel, and save paths and staging. Password entry is masked and no password persistence or logging path was found. Existing link scheme restrictions remain in place. Save As checks resolved paths and existing file aliases. Decrypted saves request private staging and final mode on POSIX.
- The dependency declarations and lockfiles have no task diff. The new skip in `tests/test_password_pdf.py:99` applies only to a POSIX permission-bit test on non-POSIX platforms. This run skipped zero tests. No analyzer suppression was found.

## Commands and results

- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q -p no:cacheprovider` → `107 passed in 7.85s`.
- Built from a temporary `git archive HEAD` checkout with the same Python and `setuptools.build_meta.build_wheel("dist")`. Verified the wheel ZIP contains DejaVuSans.ttf and DejaVu-LICENSE.txt. The script printed `Verified pdf_signer-0.1.0-py3-none-any.whl`.
- `git diff --check 38f2145 HEAD -- pdf_signer tests docs THIRD_PARTY.md` exited 0 with no output.

## Changes and open checks

- Wrote only the two harness inbox reports. No project files changed.
- The embedded-preview finding has no runtime reproduction in this review. The remaining live CV editing and saving checks were outside this offscreen run. The user's KDE/Wayland thumbnail approval is recorded in round 1.
- `pip-audit` was absent from PATH and from the project virtual environment, so a dependency vulnerability scan did not run.
