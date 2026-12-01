# Task 019 · round 2 · developer

## Decisions needed

1. **Export process.** Approve revising the task design so a separate process opens and extracts the baked snapshot. The design puts bake on the GUI thread and extraction on a Qt pool thread (`docs/design/task-019.md:26`, `:45`). The viewer's timer can call MuPDF rendering while the export worker runs (`pdf_signer/ui/render_queue.py:41`, `:76`, `:143`). The installed PyMuPDF 2.2 wheel calls `mupdf.reinit_singlethreaded()` during import (`pymupdf/__init__.py:413`). The upstream multiprocessing guide warns of incorrect behavior and Python crashes when using multiple threads. A second `Document` object still uses the same native binding. The accepted risk of a single, non-interruptible call is separate. Keep baking and the source decision, then have the architect specify snapshot transfer, cancellation and cleanup, and frozen entry point behavior for the isolated worker. [PyMuPDF multiprocessing guide](https://pymupdf.readthedocs.io/en/latest/recipes-multiprocessing.html)
2. **Linux packaging acceptance.** Confirm Linux CI's source-installer check satisfies the Linux requirement. The current acceptance document assigns Linux the source installer and Windows/macOS the Package smoke runs (`docs/acceptance.md:3`). The Package matrix has only Windows and macOS arm64 (`.github/workflows/package.yml:29`). If a Linux Package job is mandatory, the orchestrator needs to add it and specify its artifact and smoke check.

## Read and changed

Read the approved task design and earlier handoffs, the product design §§3.10, 4 and 5, the Python guidelines, architecture and acceptance docs, and the bake, save, viewer and packaging code. No repeated disagreement on either issue in the earlier handoffs.

Only the requested inbox notes and handoff were added. Export implementation, dependency declarations and workflows are pending.

## Checks

- `pip download --only-binary=:all: --platform <target> --python-version 3.14 --implementation cp --abi cp314` resolved all five pins on Linux x86_64, Windows x64 and macOS arm64. The requested latest exact typing-extensions pin resolves to 4.16.0. lxml resolved to a manylinux x86_64 wheel, a win_amd64 wheel and a macOS universal2 wheel.
- `pip install --no-index --find-links <linux-wheel-dir> --target <tmp-dir>` installed the approved dependency set in an isolated directory. The main Python 3.14 interpreter imported `docx`, `openpyxl` and `lxml.etree`, and wrote a blank DOCX and XLSX to memory. Installed metadata reported MIT for python-docx 1.2.0, openpyxl 3.1.5 and et-xmlfile 2.0.0, BSD-3-Clause for lxml 6.2.1, and PSF-2.0 for typing-extensions 4.16.0.
- `python -m pytest -q -ra tests/test_code_quality.py` in the main venv from the task worktree passed all 6 checks, including Ruff, mypy platform views and node ID lengths.
- `python -m pytest -q tests/test_icons.py::test_wheel_contains_bundled_icons` built the baseline source wheel and passed (1 test).
- `CI=true PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true` in the main venv passed on Linux (941 passed, 19 skipped, 178.94 s). Skips were for native Windows/macOS coverage, opt-in desktop mode, and unavailable native namespace isolation.

## Pending checks

The export test suite, PyInstaller build and bundle size, frozen-app smoke tests, CI screenshots, native wheel installation on Windows and macOS, and cross-platform CI and Package results require an implementation and the orchestrator's CI run. The local checks are for the baseline and dependency candidates.

## Design conflicts settled

None. Both decisions above require the handoff.

## Noticed, not touched

The baseline native namespace probe skipped the two isolation checks at `tests/test_convert_isolation.py:54` and `tests/test_convert_libreoffice.py:274` in this environment.
