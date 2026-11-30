# Task 012 security review, round 2

## Read and checked

- Reviewed the task diff against `eaefa85`, task 010 Step 4 and risks, task 012 design, design §§3.8 and 8a, architecture §11, Python guidelines, and prior security and human handoffs.
- Traced source paths and document contents through the private copies, ZIP limits, OOXML link guard, converter selection, script arguments, process cleanup, and atomic Save/Save As. The round 2 fixes cover oversized prefixed ZIPs, cross-process macOS Word locking, and verification of the Windows cleanup target through a live process handle. The Windows save size check runs before commit and uses the reopen limit.
- Checked macro-disable readback before Word opens the file, read-only Word opens, the absence of global Word Options changes, constant scripts with separate path values, and status-only helper logs. Found no added credentials, runtime dependencies, lockfile changes, or analyzer suppressions. The flagged skip applies only on Windows to the POSIX `flock` contention test. It ran on Linux.
- Checked the required Homebrew retry and failure path. Checked all three macOS app quits for default save prompts. The round 2 human decision accepts the residual name-addressed cleanup race if the app is relaunched during conversion. The design and deferred live checklist document it. The original Windows startup attribution race and network limitations remain accepted.

## Changes

Wrote this note and `handoff.json` only.

## Commands and results

- `QT_QPA_PLATFORM=offscreen PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra -p no:cacheprovider -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true` completed with **619 passed, 10 skipped**. This includes real LibreOffice `.docx` conversion and the five quality checks. Two skips required a network namespace, one required desktop opt-in, and seven required Windows or macOS.
- `ruff check --no-cache pdf_signer tests`, `ruff format --no-cache --check pdf_signer tests`, `mypy --cache-dir /tmp/pdf-task012-security-mypy pdf_signer tests`, and `git diff --check eaefa85 -- . ':!.harness'` passed.
- `python -m pip wheel --no-build-isolation --no-deps --wheel-dir "$temp_build/wheels" .` passed in a temporary checkout of the reviewed tree.
- Simulated a PowerShell exit of 1 without a status marker using a mocked `run_tree`. `run_helper` returned `failed` and `raise_for` raised `ConvertError("convert.failed")`. The chain catches only `ConverterUnavailable` and therefore skips LibreOffice on this path.

## Open

- Medium, new in task 012. Windows users with a policy that blocks PowerShell before the encoded script starts can receive a damaged/password-protected document message for a valid file, even with LibreOffice installed. No document sender is needed to trigger this. Classify verified helper startup denial as unavailable and test that the next converter runs. Preserve terminal handling for explicit document failures, cancellation, and timeouts. See `pdf_signer/core/office/word_windows.py:61`, `script_run.py:53`, and task 010 §C Risks (PY-ERR-6, PY-DES-5).
- GitHub CI remains the orchestrator's check. Real Word, Pages, and the Homebrew retry were unavailable on this Linux host. `pip-audit` was unavailable in the review environment.
