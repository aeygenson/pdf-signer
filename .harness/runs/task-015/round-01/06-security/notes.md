# Task 015 security review

Round 1 verdict is **rejected**, with the architect next. The blocking issue comes from the approved design. It gives future signing credentials to the whole packaging job, which runs checked-out code and native artifacts on same-repository PRs and harness branches. Any such code can read the credentials before the guarded signing step. Normal fork PRs do not receive repository secrets. I found no key or password values in the project changes. This is a conditional exposure, with no credentials configured for this task. The unsigned workflow can retain a clearly marked signing hook with no secret binding. When signing is implemented, use a protected environment restricted to reviewed refs and scope the credentials to the signing operation. [GitHub environment protections](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)

## Read and checked

- Compared the project changes with the pre-task snapshot, including the installer scripts, metadata and tests, artifact workflow and docs. Read the design, Python rules, human tool approval, and prior round-1 handoffs. No earlier security rejection exists for this task.
- Traced Explorer arguments and Finder events into document opening, and checked the existing profile paths, converter input staging and subprocess boundaries. The installer uses HKCU Open With registrations and removes its named values. macOS uses Alternate rank and verifies the ad-hoc signature. Settings paths resolve independently of installation paths. The uninstall tests check data preservation and unchanged extension defaults. Native behavior remains open.
- The install guide should identify reviewed main-branch artifacts before directing users through SmartScreen and Gatekeeper. PR jobs deliberately expose artifacts for review. Success on a PR run does not make its unsigned installer suitable for end users. [GitHub artifact download permissions](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts)
- The frozen Windows launcher breaks the separate-process MAPI entry point. Source mode invokes a Python interpreter with `-I -m`, while the frozen executable starts the viewer again. The native smoke test exercises PDF opening only. [PyInstaller runtime behavior](https://pyinstaller.org/en/v6.22.3/common-issues-and-pitfalls.html)
- Reviewed every flagged suppression and the related gate change. The S603 suppressions use argument lists with bounded execution or bounded waits and cleanup, and the N802 suppressions preserve AppKit selectors. Each suppression supplies a rule ID and reason. The five-line launcher has no disabled check. The signing stub intentionally fails closed, and the associated test verifies that behavior. The gate adds packaging sources while retaining both existing trees.
- Checked the approved PyInstaller, hooks and Inno Setup pins, installed metadata, build-only placement, notices, and upstream PyInstaller and Inno revision history. PyInstaller 6.22.3 declares Python 3.14 support. The PyInstaller one-file bootloader changes and the Inno 6.7.3 example-script correction do not apply to this onedir build and declarative installer. There is no project lockfile. Several new transitive build dependencies float, and the notices omit the Windows pywin32-ctypes dependency. [PyInstaller changelog](https://pyinstaller.org/en/latest/CHANGES.html) [Inno Setup revision history](https://jrsoftware.org/files/is6-whatsnew.htm)
- Checked the remaining design risks against the implementation. Explicit resource collection and a size check cover bundle omissions and growth, and the workflow exercises the native PDF path when run. The guide records unsigned first-launch steps, renewed macOS Automation permission, visual-cover-only whiteout, and the documented update and duplicate-open races. The Automation prompt string is English as recorded in the design. The macOS staging symlink points to Applications, and the CI cleanup retries a failed detach.

## Changed

Wrote only the two requested harness reports. No project source, tests, workflow, or docs were edited.

## Ran on Linux

- In a temporary checkout with Python 3.14 and the pinned environment, `QT_QPA_PLATFORM=offscreen PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra` gave **695 passed, 17 skipped**. Skips were native or desktop checks and two existing network namespace checks.
- `QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_code_quality.py tests/test_packaging_bundle.py tests/test_packaging_metadata.py tests/test_ci_screenshots.py` gave **25 passed**, including Ruff lint and format and all three mypy platform configurations.
- `python -m pip wheel --no-deps --no-build-isolation` built the project wheel. `python -m pip check` found no broken requirements. `git diff --check b4d6a1e HEAD` passed.
- A Linux PyInstaller onedir probe used the shared freezer arguments with the native icon argument omitted. Resource verification passed, the bundle measured **266,713,829 bytes**, and the executable opened the sample PDF offscreen. The Windows-style MAPI argument form stayed running without opening the sample and timed out after ten seconds. A direct assertion confirmed that the launcher parses the MAPI module name as the document path. Both probe processes were terminated after observation.

## Still open

- `pip-audit` was unavailable, so there is no ecosystem vulnerability scan result.
- Windows and macOS native build, installed-app smoke, artifact sizes and screenshots need real GitHub Actions runs. Finder and Explorer association UI, Gatekeeper, SmartScreen and interactive uninstall still need the documented live checks.
