# Task 11 developer notes

## Read

- The approved design in `docs/design/task-010.md` and `docs/design/task-011.md`, the human decision from round 1, the Python guidelines, and the existing app, runner, converters and test fixtures.

## Changed

- `pdf_signer/app.py`, `ui/open_events.py`, `ui/shortcuts.py` and `ui/main_window.py` handle startup arguments, bounded Qt file-open replay and standard bindings alongside the existing shortcuts. Tests exercise delivery, errors, busy handling, queue limits, window creation and the binding table.
- `core/zip_bounds.py`, `core/office/word_guard.py` and `core/convert_archive.py` share the preflight. Writer previously constructed `ZipFile` before bounding directory allocation. Tests reject excess size/count before constructing it and exercise malformed directory records. The ZIP caps are 64 MiB for the file, 2048 entries and 2 MiB for the central directory.
- The `run_tree` docstring describes suspended launch and job containment. The architect already corrected the design's runner description, and the source/test search found no other stale Windows runner comments.
- `.github/workflows/ci.yml` adds the four-runner matrix, the native desktop step, and per-runner screenshot and JUnit uploads. Verified the full SHA pins against the official repositories' v5 checkout, v5 setup-python and v4 upload-artifact tags. The macOS setup resolves the temporary-directory symlink so the private-storage tests exercise the actual fixture directories.
- `tests/ci_screenshots.py` waits for page zero in `window.pages.renders.cache`, then captures and validates eight PNGs. Added native desktop, Windows junction and job-object, macOS symlink and process-group, and real LibreOffice tests. Updated the CI evidence table and the run-from-source, architecture, design and Python-guideline docs.

## Shortcut audit

All eleven standard keys match registered actions, including `save` and `save.as` in `ui/save_actions.py`. Actions without a standard mapping are `fit_width`, `fit_page`, `thumbnails`, `larger_thumbnails`, `smaller_thumbnails`, `dark_pages`, `settings`, `share`, `page.left`, `page.right`, `page.delete`, `form.next`, `form.prev`, `form.highlight` and `form.flatten`. The recorder test checks every existing literal.

## Verified on Linux

- `PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra --durations=10 -o faulthandler_timeout=300 --junitxml=/tmp/task011-final-junit-linux.xml` passed with 522 passed and 10 skipped in 130.38 s. Skips were eight native desktop or OS-gated tests and two existing namespace checks. LibreOffice conversion, cancellation and timeout ran.
- `python -m pytest -q -ra tests/test_code_quality.py` passed all five checks. Direct `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests` and `git diff --check` also passed. Mypy ran for Linux, Windows and macOS in the gate.
- `python -m pip wheel --no-deps --no-build-isolation --wheel-dir <temp> .` built `pdf_signer-0.1.0-py3-none-any.whl`.
- The offscreen screenshot smoke test produced all eight images. An isolated `python -m pdf_signer -x <document>` launch opened both a PDF and a DOCX on Linux, confirmed through recent-file persistence.
- Rule-tagged suppressions cover Qt's override spelling (PY-NAME-6), imports after home isolation (PY-IMP-5), and subprocess calls with controlled programs and arguments (PY-SEC-2).

## Design conflicts settled

- Task 010 section G (`docs/design/task-010.md:369`) listed Linux screenshot artifacts and fewer triggers. Task 011 Change 7 (`docs/design/task-011.md:137`) explicitly supersedes that workflow description. The workflow captures Windows/macOS desktops and includes harness pushes and manual dispatch.
- Native screenshot and process tests use isolated temporary data. Existing private-storage validation rejects symlink ancestors, so the macOS workflow resolves `TMPDIR` before running the tests.

## Pending checks

- The orchestrator still needs to run GitHub CI on all four runners and show the Windows and macOS light/dark artifacts. Review native capture permissions, screenshot validation and the junction/job-object and macOS process-group results. The workflow was reviewed as text locally.
- The Linux live shortcut check remains with the user. Word, Pages, MAPI, PyObjC and native sharing remain later tasks. Explorer/Finder integration, Dock drop and other live platform checks are listed in `docs/run-from-source.md`.

## Noticed, not touched

No additional defects identified outside this task.
