# Task 019 security review

## Verdict

Rejected, next developer. Windows private Office exports bypass the existing protected-DACL staging path. A destination directory that grants inherited read access to other accounts can expose the decrypted staging file and the final replacement. This also affects overwrites of a previously private target. The Windows PDF Save path already has the same weakness. The new export path can use the existing helper without changing Save. Native verification remains pending. [Microsoft file security documentation](https://learn.microsoft.com/en-us/windows/win32/fileio/file-security-and-access-rights)

## Read and checked

- Reviewed the change against `6220f1d^`, product design §§3.10, 4 and 5, the approved task design and its risks, architecture, acceptance, Python guidelines, and both rounds of task handoffs. No earlier security rejection exists for this task. The previously approved residual risk is one uninterruptible MuPDF call. The table finding concerns a separate limit applied after table-grid allocation.
- Followed user-selected paths, suffix and source-identity checks, existing Save and file helpers, PDF preflight and bake, whiteout fallback, extraction, cancellation, error logging, and the worker commit. Writers treat cell text as data and use generated archive member names. The test launcher accepts an explicit environment setting and caller-supplied paths as approved for Package smoke. No credentials appeared in the changes beyond a synthetic password in a test fixture.
- Compared runtime and platform constraints, installed wheel metadata and notices. Five new exact pins match the two approved writers and their declared dependencies. No lockfile or existing dependency version changed. `pip-audit` was unavailable.
- Reviewed every flagged suppression. N818 preserves the agreed cancellation exception name. Openpyxl lacks a type marker. The local imports defer loading Office libraries. LOG007 suppressions keep tracebacks out of these error logs. S314 applies to writer-generated test XML, FBT003 to the positional MuPDF argument, and S603 to fixed argv in CI. The verifier's `NotImplementedError` handler covers unsupported ZIP compression. The smoke entry is exercised by the packaging script.

## Ran

- Linux Python 3.14 project environment with the exact Office pins on `PYTHONPATH`. `CI=true QT_QPA_PLATFORM=offscreen python -m pytest -q -ra -o cache_dir=/tmp/task019-security-pytest` gave **997 passed, 19 skipped** in 182.69 s. Skips were native-platform, real-desktop, and Linux namespace probes.
- `python -m pytest -q tests/test_code_quality.py tests/test_export*.py tests/test_packaging_bundle.py tests/test_ci_screenshots.py` with offscreen Qt gave **74 passed**. The gate covered Ruff lint and format, strict mypy with Linux, Windows and macOS platform settings, and node ID length. `git diff 6220f1d^ --check` passed.
- Built the Linux bundle with the shared `freezer_args` and `python -m PyInstaller` using the checked-in launcher. Resource verification passed. The 304,202,435-byte bundle passed the DOCX/XLSX smoke check with `PYTHONPATH` unset.
- A synthetic XLSX fault check in a temporary directory forced `ZipFile.write` to raise after worksheet XML serialization. One `openpyxl.*` file still held the synthetic cell marker after failure. The temporary directory was cleaned up by the review check.

## Open

- See the handoff for the Windows privacy blocker and the two medium findings on XLSX staging cleanup and table detection allocation.
- Remote CI, Windows and macOS arm64 Package and native ACL checks, and CI screenshots remain pending. The orchestrator owns those runs.
- Changed only the two requested inbox reports.
