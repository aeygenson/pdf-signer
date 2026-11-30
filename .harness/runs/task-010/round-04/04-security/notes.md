# Security review, round 4

**Approved for Steps 1–3.** The two required security fixes are in place. Two follow-ups are recorded in the handoff.

## Reviewed

- Compared the project diff from `217d245` with the scoped design, architecture, Python guidelines, and earlier security handoffs. Traced user-supplied paths and document bytes through private storage, format detection, conversion, argument construction, process cleanup, and the UI. The scoped subprocesses use argument lists and suppress stderr. Conversion logs carry the supported suffix and outcome. The diff adds no runtime dependencies or lockfile changes.
- The Windows tree runner starts helpers suspended, configures a kill-on-close job, assigns the helper, and resumes only on success. The fake-kernel test checks assignment before resume and failure with the helper still suspended. Linux exercised native descendant cleanup after leader exit, cancellation, and timeout.
- The Word guard checks archive size, the directory byte limit, and the actual count of directory headers before initializing `ZipFile`. Regression tests cover excessive count, forged count, and excessive directory size. The live LibreOffice format check still has its inherited unbounded ZIP metadata read before the converter deadline check. CPython's local `ZipFile._RealGetContents` confirms that it reads the declared directory before building entries.
- Reviewed the added suppressions and skips. The suppressions cover conditional standard-library imports, the approved exception names, Expat's positional flag, and argument-list subprocess calls. Platform gates cover POSIX-only assertions and fixtures or optional desktop and LibreOffice capabilities. The three mypy platform configurations ran. Windows reparse-point behavior still needs native evidence.
- The source guide labels CI and screenshot artifacts as planned. The reusable design's runner section still describes the superseded post-launch assignment and fallback.

## Changed

- Wrote the two requested inbox reports. The tracked working tree is clean.

## Ran

- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 MYPY_CACHE_DIR=/tmp/task010-mypy RUFF_CACHE_DIR=/tmp/task010-ruff PATH=/home/alex/code/pdf-signer/.venv/bin:$PATH /home/alex/code/pdf-signer/.venv/bin/python -m pytest -ra -q -p no:cacheprovider` → **493 passed, 2 skipped** in 109.90 seconds, including Ruff lint, Ruff format, and mypy for Linux, Windows, and macOS. Both skips were network-namespace checks because the native probe failed. The suite included real LibreOffice conversion on Linux.
- `/home/alex/code/pdf-signer/.venv/bin/python -B -m pip wheel --no-build-isolation --no-deps --no-cache-dir -w /tmp/task010-wheel .` → built `pdf_signer-0.1.0-py3-none-any.whl`.
- `git diff --check 217d245 -- pdf_signer tests docs` → clean.

## Unverified

- Native Windows and macOS APIs, GitHub Actions, screenshots, and the deferred live checks. This run was on Linux and CI is a later task. The accepted Windows/macOS LibreOffice network limitation remains.
- Dependency audit tooling was unavailable in the active environment.
