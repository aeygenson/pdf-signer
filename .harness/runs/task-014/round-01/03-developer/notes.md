# Task 014 · Developer round 1

## Read

- Approved task design and human handoff, task 010 Step 6 and Q4, design §3.9 and §8a, architecture, Python guidelines, and the relevant share, process runner, installer, and tests.
- Confirmed that PyPI lists CPython 3.14 universal2 wheels for both PyObjC 13.1 packages.

## Changes

- Added Yahoo Mail (web) in Russian and English using each desktop backend’s existing browser, reveal, and clipboard flow.
- Added the macOS backend, PyObjC bridge, Finder and application launches, and macOS-native tests. Share service discovery and dispatch use AppKit on the main thread. Finder and chat launches receive paths as argv elements.
- Synchronized the share UI regression test with a heartbeat and a child-process marker. The launch grace and the overall wait both have deadlines, and the test reports early if launch finishes without delivering an error.
- Handled `ProcessLookupError` in the existing Linux test probe. The conversion runner already kills the process group in its `finally` block and waits for the leader, which the test continues to check.
- Added a verified Apple Silicon LibreOffice DMG fallback to CI, enabled the Cocoa Share menu screenshots, and documented the deferred Mac live checks.

## Design conflicts settled

- `docs/design/task-014.md` §2 requires native availability checks on the active file, while the existing backend protocol exposes a pathless `targets()`. The existing worker now carries the saved path to `ShareService`, which supplies it to the Mac backend. This keeps the menu presentation and backend protocol intact and avoids probing with a substitute file.
- A failed default-mail lookup is kept distinct from having no registered mail handler. A failed lookup hides the Apple Mail action, so it cannot open an unintended mail client.
- The approved task explicitly requires the two new licence notices in `THIRD_PARTY.md`. Existing notices and bundled licences were preserved.

## Verification

- Linux suite with `QT_QPA_PLATFORM=offscreen PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra` and the CI watchdog options passed in three successive runs. Each run reported 677 passed and 17 skipped. Skips were platform-specific, desktop-only, or due to the sandbox’s unavailable native network namespace.
- `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, and `mypy pdf_signer tests` passed. The five pytest quality checks passed, including the Linux, Windows, and macOS mypy views.
- The original conversion exit test passed 40 isolated runs on this host. Injecting `ProcessLookupError` reproduced the failure deterministically, and the same regression test passed with the fix.
- An initial full run found the Linux share test file two lines over the limit and a workflow test still tied to the replaced cask-only retry loop. The Linux test keeps the same assertions in one result equality check. The workflow test now checks the fallback wiring, verification, and required LibreOffice gate.
- The final wheel built with `pip wheel --no-deps --no-build-isolation`. Wheel metadata includes both exact PyObjC pins, evaluates their markers as false on Linux and Windows, and evaluates them as true on macOS.
- `bash -n` and `git diff --check` passed. A Linux simulation of the installer rejected two corrupt downloads for the cask release, verified and installed the preceding release, detached it, and gave an explicit failure without mounting anything when both releases were corrupt.
- `curl` fetched the official 26.8.3 and 26.8.2 SHA-256 sidecars. Both use the 64-hex first-field format consumed by the installer. Native DMG mounting and installation are left to macOS CI.
- The Linux offscreen screenshot command produced `share-light.png` and `share-dark.png`. The Cocoa artifacts and native tests await the orchestrator’s CI run on macOS. Windows CI also awaits the push.
- Native Apple Mail compose with the attachment, Messages, AirDrop, Telegram, WhatsApp, Finder selection, native pasting, and Yahoo Mail remain on the documented Mac live check.
- Native services receive a file URL and can open it after the final saved-file check. Replacing the file externally in that interval can change what the receiver sees. A service that has already begun can also outlast the worker’s dispatch deadline.
- New suppressions in `macos_bridge.py` document PY-ERR-2 for native dispatch/scheduling exceptions and PY-TYPE-3 for the untyped NSURL boundary. The exception logs omit path-bearing details.

## Noticed, not touched

- No unrelated defects identified.

## Tester focus

- Check both `share-<theme>.png` files in `screenshots-macos-arm` and the Cocoa test report for the native clipboard, Finder, and service discovery.
- In the deferred Mac check, verify the attachment and subject in Apple Mail and confirm the available sharing extensions match the machine’s installed apps.
