# Task 014, round 2, developer

## Source and decision

- Read the task 014 design, task 010 step 6 and Q4, design sections 3.9 and 8a, the architecture and Python guidelines, and the round 1 handoffs. Traced menu actions through ShareWorker, ShareService, MacBackend and the Cocoa bridge.

## Fix

- `macos_bridge.py` gives each discovered native object an opaque choice ID and preserves the existing display labels. The next discovery replaces the retained objects and issues new IDs.
- `service.py` dispatches a macOS share-sheet choice from the menu's discovery for that path. `macos.py` requires a choice ID, including for a single service. The bridge still checks that the retained object can share the file before sending it.
- `tests/test_share_macos.py` covers two extensions titled “Upload” with their order reversed, both while the original menu is current and after a new discovery invalidates it. The other extension receives nothing in either case.

## Design conflicts settled

- The round 2 decision supersedes title-derived IDs in task 014 section 2. The existing unavailable error handles an invalidated or missing choice and no extension receives the PDF.

## Verification

- `python -m pytest -q tests/test_share_macos.py -k cannot_switch` reproduced the wrong dispatch in both cases before the fix. Both passed after the fix.
- Focused macOS, Windows and Linux sharing tests, Share UI and conversion-process tests passed, 72 tests total.
- Three consecutive Linux runs of `python -m pytest -q -ra -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true` with `QT_QPA_PLATFORM=offscreen` and `PDF_SIGNER_REQUIRE_LIBREOFFICE=1` each passed with 679 tests and 17 skips. The skips were for native platforms, real desktop, and native network namespace checks.
- Ruff lint and format checks, mypy, and `git diff --check` passed.
- `python -m pip wheel --no-deps --no-build-isolation` built the wheel from a temporary copy of the source.
- The offscreen screenshot command passed and generated `share-light.png` and `share-dark.png`.

## Still open

- The orchestrator owns the Windows, Linux and macOS-arm CI rerun for this patch. Native macOS sharing remains for the documented live check.
- No new suppressions or test skips. The launcher failure UI test runs with its heartbeat and error checks. The three existing Cocoa suppressions cover two exception boundaries and the untyped NSURL return.

## Noticed, not touched

- None.
