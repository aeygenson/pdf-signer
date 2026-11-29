# Developer round 3

## Read

- The task design, accepted round 2 Word guard decision, Python guidelines, earlier handoffs, scanner and its tests. The round 2 tester was the first to report this alternate-content defect.

## Changed

- `pdf_signer/core/office/word_guard.py:36` now treats an `altChunk` element or an `aFChunk` relationship as link risk. The scanner previously ignored internal alternate-content relationships and their import markers. Word could import an embedded DOCX or HTML payload outside the scanner's XML checks. The guard now rejects the import before examining or opening its target.
- The tester should verify that the cases exercise each marker independently. The existing ordinary-hyperlink test still passes.
- This repair adds no skips, suppressions, stubs or runtime dependencies.

## Design conflicts settled

- `docs/design/task-010.md` section C, “Link-update guard”, leaves alternate-content imports implicit. Its “unknown means risk” rule sends these documents through the existing fallback contract because the scanner cannot establish link safety for imported content. The tester's three regression cases cover this decision.

## Verified on Linux with Python 3.14

- `python -m pytest -q tests/test_tester_word_guard_altchunk.py` reproduced three failures before the fix.
- `python -m pytest -q tests/test_word_guard.py tests/test_tester_word_guard_altchunk.py` passed all 22 cases after the fix.
- `PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -rs` passed 474 and skipped 2 in 110.31 seconds. The skips require a native network namespace. The suite included Ruff and the Linux, Windows and macOS mypy platform targets.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, `mypy pdf_signer tests` and `git diff --check` passed.
- `python -m pip wheel --disable-pip-version-check --no-cache-dir --no-deps --no-build-isolation --no-index --wheel-dir /tmp/pdf-signer-task010-round3 .` built the wheel.

## Still open

- This round covers the tester's returned issue. Steps 3–8 remain, including wiring the guard into both Word converters and checking that a rejected copy never launches Word. Real Windows and macOS APIs, GitHub Actions and desktop screenshots were outside this Linux verification.

## Noticed, not touched

- No unrelated findings.
