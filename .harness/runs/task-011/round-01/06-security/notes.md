# Security review for task-011, round 1

Approved under the security verdict criteria. The ZIP metadata reader has one medium-severity denial-of-service gap, and the design has one low-severity network documentation issue. Both are recorded in the handoff.

## What I checked

- Reviewed the task diff from `cba8d69`, the approved design and the existing code reached by argv, Qt file-open events and LibreOffice conversion. Qt events check suffixes and dispatch through the existing document validation and discard-confirmation path. The handlers add no path logging, and conversion uses a temporary copy and profile. The existing source overwrite checks and macro and PDF JavaScript controls remain in place.
- Checked that the ZIP size, entry-count and directory-size bounds run before `ZipFile` on the same stream, and that Word still uses the same directory checks. Python 3.14's ZIP reader can inflate LZMA metadata without an output cap before applying the declared member size. A small benign LZMA metadata member passed the preflight. I reviewed the decompression path in the installed standard library without running a resource-exhaustion test.
- Reviewed CI permissions, triggers, expressions, commands and artifact inputs. Checkout disables credential persistence. The workflow uses read-only repository permissions, GitHub-hosted runners and three first-party action commits. Each pin resolves in its official GitHub repository. The screenshot script generates the sample PDF under an isolated temporary profile. The capture commands use OS executable paths, separate path arguments or an environment variable, and timeouts. The full desktop capture is part of the approved runner evidence. I found no secret references or document data from a user profile in the artifact inputs. The runner documentation matches the suspended launch and pre-resume Windows job assignment.
- Reviewed every flagged suppression. The Qt override uses `N802` (PY-NAME-6). The two app imports in the capture script use `PLC0415` so the isolated profile is set before import (PY-IMP-5). The four `S603` lines cover fixed capture commands, a fixed test script, fixed process-query tools with test PIDs, and fixed `mklink` arguments with a separate working directory (PY-SEC-2). Each cites its rule and reason. The screenshot script's offscreen branch captures and validates an image and exits with an error on failure. The offscreen screenshot test runs on Linux, with Windows and macOS native capture exercised by the workflow.
- Checked dependency manifests and lock-file changes. The task changes neither. `pip-audit` was unavailable on PATH and in the test environment.

## Local verification

- `PYTHONPATH="$PWD" PDF_SIGNER_REQUIRE_LIBREOFFICE=1 /home/alex/code/pdf-signer/.venv/bin/python -m pytest -p no:cacheprovider -q -ra --basetemp=<temp>` with caches redirected to temporary directories passed with **525 passed and 10 skipped** in 127.65 seconds. The skips were the eight native OS or desktop cases and two network-namespace tests whose capability probe failed. The run included required LibreOffice conversion, the offscreen screenshots, and all five quality-gate cases including the three mypy platform views.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests` and `mypy pdf_signer tests` passed directly. Ruff checked formatting and mypy checked types across 197 files.
- `python -m pip wheel --no-deps --no-build-isolation --wheel-dir <temp>/wheels .` built `pdf_signer-0.1.0-py3-none-any.whl` from a temporary archive of the committed source.
- `git diff --check cba8d69` flagged trailing whitespace at `docs/design/task-011.md:193`.

## Pending

GitHub matrix results, Windows and macOS native tests and screenshots, and the user's Linux live check remain pending. The local environment did not run those checks. I wrote only the two inbox reports.
