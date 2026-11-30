# Task 011 security review, round 2

**Approved for security.** No high or critical findings remain. The earlier ZIP metadata and network documentation findings are closed. The handoff records one low-severity documentation whitespace defect.

## Reviewed

- Compared the task changes against `cba8d69` and read the approved designs and earlier findings. Traced argv and Qt file-open events into existing document validation and discard confirmation. The new code does not log paths. Office conversion still uses a private copy, disables macro execution through the LibreOffice profile, and protects the original from Save As. The PDF JavaScript handling is unchanged.
- Checked the 64 MiB archive, 2,048 entry and 2 MiB central-directory bounds before `ZipFile` parses the same private stream. The shared helper preserves the Word guard's checks. The conversion guard now rejects encrypted entries and compression methods other than STORED and DEFLATED before reading metadata. Regression tests cover LZMA, encryption and the bounds. Design §3.8 now states when Linux network isolation applies and records the accepted residual risk when only link updates are disabled.
- Checked the suspended Windows launch and job assignment against the updated runner documentation. Reviewed CI triggers, read-only repository permissions, disabled checkout credential persistence, full-SHA first-party action references, artifact paths and failure handling. The screenshots use a generated sample and temporary profile. The Windows capture passes the destination through an environment variable to a constant PowerShell script. macOS uses an absolute capture executable and separate destination argument.
- Reviewed all flagged suppressions. The Qt override has a same-line PY-NAME-6 reason. The two late screenshot imports have PY-IMP-5 reasons for profile isolation. The four subprocess suppressions cite PY-SEC-2 and cover fixed executables or scripts with separate arguments and timeouts. The XML parser suppression cites PY-SEC-1 and uses bounded input with DTD rejection. The script's offscreen branch captures and validates screenshots. The Linux-only offscreen capture test is paired with required native captures on Windows and macOS.
- Dependency manifests and lockfiles were unchanged. `pip-audit` was unavailable on PATH and in the shared Python environment.

## Changes

Wrote only the two harness inbox reports.

## Linux verification

- Python 3.14.4. The full suite passed with **528 passed, 10 skipped** in 130.36 seconds with `PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1 PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra -p no:cacheprovider -o faulthandler_timeout=120`. This covered real LibreOffice conversion, the offscreen screenshots and the five quality gate cases. Eight skips required native OS or desktop access and two required network namespaces unavailable in the sandbox. The shared environment required `PYTHONPATH` so the screenshots subprocess could import this worktree.
- `ruff check --no-cache pdf_signer tests`, `ruff format --check --no-cache pdf_signer tests` and `mypy --cache-dir /tmp/task-011-security-mypy pdf_signer tests` passed. Ruff formatting and mypy checked 197 files.
- `python -m pip wheel --no-deps --no-build-isolation --wheel-dir /tmp/task-011-security-wheel /tmp/task-011-security-src` built `pdf_signer-0.1.0-py3-none-any.whl` from a temporary source copy.
- `git diff --check cba8d69 -- . ':!.harness'` flagged trailing whitespace at `docs/design/task-011.md:193`.

## Pending

The orchestrator still needs to verify the four GitHub jobs and the native screenshot artifacts. The user’s Linux live check also remains pending. The Windows and macOS live checks remain deferred in `docs/run-from-source.md`.
