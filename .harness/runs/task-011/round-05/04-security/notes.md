# Task 11, round 5 security review

**Approved for security review.** No high or critical findings remain. The two medium findings from round 4 remain open.

## Read and checked

- Reviewed the project diff from `cba8d69`, the approved design and risks, the round-five test change, and the earlier security handoffs. The Linux backend tests still exercise their original cases on Linux. The clipboard tests compare decoded local paths and still require the expected file.
- Traced file-open paths through suffix checks, PDF validation or conversion, and save and close transactions. The save confirmation regression exercises deferred file-open delivery and checks the saved original. Checked source replacement and protection of private storage against symlink and junction ancestors.
- Checked ZIP file size, central-directory size and entry count before ZIP parsing. The preflight rejects encrypted entries, unsupported compression and XML DTDs. LibreOffice uses a private copy, a fresh macro-disabled profile, absolute document arguments and a bounded runner. The Windows runner starts suspended and joins the job before resuming. The design records the accepted network exposure where isolation is unavailable.
- Checked CI triggers, read-only contents permission, credential persistence disabled, pinned first-party actions, no secret references or publishing, named failure steps and required screenshot validation. Screenshot capture uses a generated PDF and isolated profile. Native full-desktop captures are intentional on hosted runners. Reviewed application logging and the changed files for credentials, full paths, document text, shell interpolation and new macro or JS execution paths. The dependency declarations and lockfiles have no diff.
- Reviewed every added suppression under PY-TOOL-2. The Qt override uses N802 (PY-NAME-6). The two local screenshot imports use PLC0415 (PY-IMP-5) to isolate the profile first. The four S603 suppressions use fixed capture tools, a fixed Python entry point, fixed OS process queries with integer PIDs, or fixed mklink arguments in a test directory (PY-SEC-2). The offscreen screenshot test is Linux-only and native capture is a separate required CI step. Platform and desktop marks select the relevant environments.

## Changed

Only the two harness inbox reports. Project source, tests and workflow are unchanged by this review.

## Ran on Linux

- With Python 3.14.4, `QT_QPA_PLATFORM=offscreen PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra -p no:cacheprovider -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true` passed with **531 passed, 10 skipped** in 132.94 seconds. Eight skips require native Windows/macOS or the native desktop step. Two skipped Linux network-isolation checks reported an unavailable native namespace probe.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, and `mypy pdf_signer tests` passed. The suite also ran the Linux, Windows and macOS mypy views.
- `python -m pip wheel --no-deps --no-build-isolation --wheel-dir <temporary directory> .` built the wheel. `git diff --check cba8d69` passed.

## Still open

- Windows save can commit output above the 128 MiB reopen limit and then report reload failure (`pdf_signer/ui/save_actions.py:149`, PY-ERR-6 and PY-ERR-7).
- Oversized ZIP-based Office input is copied before archive validation, leaving temporary-storage and I/O consumption unbounded during that copy (`pdf_signer/core/convert.py:108`, PY-ERR-4).
- Native Windows/macOS and screenshot artifacts require orchestrator verification. The last recorded CI result predates the round-five fixes and reports Windows failures and Intel macOS dependency/install blockers. The user reserved the Intel runner decision. The Linux live check is still with the user. No dependency audit ran because pip-audit was unavailable.
