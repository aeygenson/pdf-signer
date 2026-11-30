# Security review, task-015 round 2

**Needs human decision.** Should the unsigned workflow keep a credential-free signing hook until a protected signing job is implemented? I recommend removing the current secret bindings and keeping the skip behavior. The user already decided to build unsigned.

- **Round 1** bound future certificates and passwords across the packaging job (`.github/workflows/package.yml:35` in `a242b07`). Security asked for an inert unsigned hook and a protected environment for future signing.
- **Round 2** A1 scopes credential variables to one main-push step (`docs/design/task-015.md:175`, `.github/workflows/package.yml:73`). The architect and developer considered that sufficient for the placeholder and reserved a separate job for real signing. This closes direct inheritance by earlier steps. Dependency installation and build commands still run on the same runner and can modify the signing script or the Python environment it uses. The fail-closed stub runs inside that environment. Configuring repository secrets would expose certificate material to this trust boundary and leave it available to eligible same-repository workflows. No signing credentials were configured or used for this review. [GitHub's compromised runner guidance](https://docs.github.com/en/actions/concepts/security/compromised-runners)
- **Recommendation** Keep the existing hook inert without GitHub secret bindings. When signing is approved, bind credentials in a separate job on reviewed main with a protected environment and a fresh runner. Transfer the unsigned artifact as data. The architect should update A1 and its test contract if the user agrees.

## Read and checked

- Reviewed the project diff against `b9e22d1`, the task design and earlier handoffs. Traced CLI and Qt file-open paths, registry additions and uninstall ownership, bundle copy and temporary profile handling, external converters and the frozen Windows MAPI helper. The generated registrations use a quoted executable and document argument, HKCU Open With entries and the macOS Alternate rank. The launcher accepts only the fixed helper module. Real desktop mail composition still needs a live check.
- Reviewed workflow events, first-party action pins, install provenance, subprocess arguments and timeouts, build output, and credential handling. The install guide directs users to reviewed main artifacts before overriding OS prompts. A targeted scan of task files found no private key or token literals. The guide documents whiteout, update/uninstall races and macOS Automation permissions. The task design itself is 330 lines, above the requested 300-line limit.
- Reviewed both platform constraints, the build extra, exact-match tests and licence notices. No lockfile or existing runtime pin changed. Versions are pinned and hashes were explicitly deferred by design. `pip-audit` was unavailable, so no advisory audit ran.
- Checked both rounds' skip and suppression flags. The entry-point guards and test lines are ordinary control flow. The signing placeholder intentionally raises if complete credentials reach it. The S603 suppressions cover separate argv vectors with timeouts and the N802 suppressions preserve AppKit selectors. Each has a same-line rule and reason. The quality gate now includes packaging and all five checks executed.

## Changed

Only the two requested inbox reports. No project files were edited.

## Ran

- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$PWD python -m pytest -q -p no:cacheprovider` using the main checkout's venv. **706 passed, 17 skipped** on Linux in 138.98 seconds.
- The same pytest invocation restricted to the four `test_packaging_*.py` files and `test_code_quality.py`. **32 passed**, including Ruff lint and format and mypy for the three platform views.
- `python -m pip wheel --no-deps --no-build-isolation` against a temporary source export. Built `pdf_signer-0.1.0-py3-none-any.whl`.
- `python -m windows.build_windows` and `python -m macos.build_macos` from `packaging/` with the project root on `PYTHONPATH`. Both rejected the Linux host at their platform checks before writing build output. `git diff --check` passed for the project changes.

## Still open

Round-two native CI must verify the installer and DMG, real platform dependency resolution, installed smoke tests, Windows uninstall and screenshots. Finder and Explorer Open With, browser-download Gatekeeper and SmartScreen prompts, actual desktop mail composition and user-facing uninstall remain live checks.
