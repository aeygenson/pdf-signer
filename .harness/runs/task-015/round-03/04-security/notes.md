# Security review, task-015 round 3

**Approved.** The current unsigned workflows have no signing credential bindings. The remaining finding is a medium-severity regression-test gap.

## Reviewed

- Compared `b9e22d1` (before task 015) with `c4bf9c8` and read the task design, operating-system launch paths, packaging code, tests, and prior security handoffs and user decision. Round 1 exposed future credentials at job scope. Round 2 narrowed bindings to the signing step but shared its runner with build code. Round 3 removed the bindings altogether. The no-credentials CLI exits successfully, and a fully populated local environment reaches a fail-closed placeholder. Future signing is documented as a separate, protected job on reviewed main. The design is 299 lines.
- Confirmed read-only workflow permissions, disabled checkout credential persistence, fixed matrix inputs, first-party SHA pins, and CI-only uploads. The installation guide directs users to a reviewed main commit in the canonical repository before describing unsigned launch prompts.
- Traced document input through the quoted Windows association and through the macOS Qt file-open path. Windows writes per-user Open With entries and removes its own registrations. macOS uses Alternate rank. Settings and signature paths are unchanged. The launcher forwards only the fixed MAPI module and the helper validates its input. Build output uses a fixed repository-relative location, subprocess arguments stay separate, and the smoke test uses temporary profiles and generated samples.
- Compared both constraint files and the build extra with the prior dependency configuration. The old project pins are unchanged, and the task adds platform-specific version constraints with a runtime check against pip freeze. No lockfile changed. The design accepts version pins without hashes. Reviewed the [PyInstaller changelog](https://pyinstaller.org/en/v6.22.3/CHANGES.html), its [bootloader advisory](https://github.com/pyinstaller/pyinstaller/security/advisories/GHSA-9fxf-4qw3-ghmr), and the [Inno Setup revision history](https://jrsoftware.org/files/is6-whatsnew.htm). The selected PyInstaller pin is above the patched version in the advisory and uses onedir.
- Checked the harness flags. The launcher and pin checker use normal executable entry guards and the launcher subprocess test is active. The existing missing-tool skip remains, and the gate now also covers packaging. The same-line S603 suppressions cite PY-SEC-2 for separate argv with timeouts. The N802 suppressions cite PY-NAME-2 for AppKit selectors. The signing stub deliberately raises when reached. The fake-credential test exercises that failure. Round 3 replaced assertions requiring credential environment variables with a workflow-wide prohibition and an inert-step test.

## Finding

- **Medium** at `tests/test_packaging_metadata.py:165`. In a temporary workflow copy, a workflow-level env entry using a dummy index-form secret reference passed both round-3 regression checks. The dot form failed the workflow-wide check. A maintainer could accidentally add a binding in a supported expression syntax and pass the gate. If a credential were later configured, earlier build steps could inherit it. Current workflows contain no such reference. Cover both forms across workflow scope. PY-SEC-4. [GitHub Actions context syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)

## Ran

- `git diff b9e22d1 HEAD --check -- . ':!.harness'` passed.
- `PYTHONPATH="$PWD" QT_QPA_PLATFORM=offscreen RUFF_NO_CACHE=true python -m pytest -q -ra -p no:cacheprovider -o faulthandler_timeout=90` from an archived checkout passed with **707 passed, 17 skipped**. The skips were native-platform, real-desktop, or Linux network-namespace checks. An initial invocation with `RUFF_NO_CACHE=1` yielded 705 passed, 17 skipped and two Ruff invocation failures. The rerun used Ruff's accepted `true` value.
- `PYTHONPATH="$PWD" QT_QPA_PLATFORM=offscreen RUFF_NO_CACHE=true python -m pytest -q -ra -p no:cacheprovider tests/test_packaging_{metadata,bundle,launcher,pins}.py tests/test_code_quality.py` in the Python 3.14 test environment passed all 33 cases. The gate covered Ruff lint and format and mypy views for Linux, Windows and macOS. Standalone Ruff lint and format passed across app, tests and packaging.
- `python -m pip wheel --no-build-isolation --no-deps --wheel-dir <tmp>/wheels .` from an archived source tree built the 1,514,090-byte wheel. `python -m pip check` reported no broken requirements.
- Read GitHub run metadata for round-2 commit `e263e88`. Both native build and installed-app smoke jobs passed and GitHub listed the installer, disk image and both screenshot artifacts. Linux, Windows and macOS arm64 test jobs passed. [Package run](https://github.com/aeygenson/pdf-signer/actions/runs/46482225135) · [CI run](https://github.com/aeygenson/pdf-signer/actions/runs/46482225782)

## Still open

- GitHub showed no run for round-3 developer commit `42acb66`. Native Windows/macOS builds and desktop smoke tests require their respective runners. The orchestrator owns the push.
- Gatekeeper, SmartScreen, Finder and Explorer integration, the real MAPI compose window and interactive uninstall remain live checks. The design documents the same-file and uninstall/update races. Whiteout remains a visual cover.
- `pip-audit` was unavailable locally, so an ecosystem dependency audit did not run.

Only this file and `handoff.json` were written to the harness inbox. No project source or configuration changes.
