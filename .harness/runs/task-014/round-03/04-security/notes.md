# Task 014 · round 3 security review

**Approved for security.** No high or critical findings. The round-three patch only adjusts the fake Cocoa routing fixture when it creates a file on Windows. Linux and macOS retain double-quote coverage. The earlier same-title routing issue remains fixed because opaque IDs preserve the selected native service and a refreshed menu invalidates stale choices.

## Reviewed

- Compared the project against the pre-task commit and read the share design, implementation, tests and earlier handoffs. Saved-file identity checks reject an already changed file. The eventual handoff uses a path or file URL, so a local replacement after the last check remains a race. Sharing does not write to the source PDF. Whiteout retains its documented visual-cover limitation.
- Finder and app launches pass arguments separately. Cocoa uses file NSURLs and Yahoo opens a fixed HTTPS URL. The attachment stays local until the user hands it to an app, extension or website. I found no embedded credentials or new sensitive error logging. The three bridge suppressions cover two native exception boundaries and one untyped NSURL return (PY-ERR-2 and PY-TYPE-3). The launcher failure test still requires the GUI heartbeat while sharing is busy and the correct error afterward. The task diff adds no skip to that test.
- The LibreOffice fallback checks a strict SHA-256 value from the official HTTPS release site before mounting. The checksum protects against corrupted or mismatched downloads. The design accepts the shared trust in the publisher for the disk image and checksum. LibreOffice remains required. The only new pins are PyObjC core and Cocoa 13.1, both darwin-only. No lockfile changed. I checked the published CPython 3.14 ARM64-compatible wheels and the release notes. [Core](https://pypi.org/project/pyobjc-core/13.1/) [Cocoa](https://pypi.org/project/pyobjc-framework-Cocoa/13.1/) [Release notes](https://pyobjc.readthedocs.io/en/latest/changelog.html#version-13-1)

## Verification

- Independently ran the full Linux suite three times with Qt offscreen and LibreOffice required using `python -m pytest -q -ra -p no:cacheprovider -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true`. All three runs returned **679 passed, 17 skipped**, including Ruff lint and format and the mypy gate.
- Built a wheel from a temporary copy with `python -m pip wheel --no-deps --no-build-isolation --wheel-dir <temp>/dist .` and verified both darwin-only requirements in its metadata. `bash -n .github/scripts/install-libreoffice-macos.sh` passed. The official 26.8.3 SHA-256 response had the expected format and filename. A mocked checksum mismatch failed clearly, removed the temporary download and never called the mount or copy tools. A fake Cocoa preflight independently reproduced the late handoff below. `git diff --check` found trailing whitespace at `docs/design/task-014.md:65`.
- The previous GitHub run passed on Linux and macOS and failed on Windows before the round-three test fix. The macOS native desktop step succeeded, and I downloaded and verified the light and dark Share menu PNGs. The first cask attempt failed checksum verification and the cask retry installed LibreOffice, so this run did not exercise a real fallback mount. The branch has no GitHub run covering the corrected commit yet. [GitHub run 46411324934](https://github.com/aeygenson/pdf-signer/actions/runs/46411324934)

## Still open

- **Medium, carried from round 2.** At `pdf_signer/core/share/macos_bridge.py:198`, a selected native service can receive the file after PDF Signer reports failure if its preflight was already running when the dispatch wait expired. The queued-callback cancellation covers callbacks that have yet to start. The late handoff can lead to a duplicate action if the user retries.
- **Low, carried from round 2.** At `pdf_signer/core/share/linux.py:54`, Yahoo Mail (web) is hidden when `xdg-open` is absent. The short task design follows Evernote's launcher probe, while the task and main design specify that Yahoo is always visible.
- The macOS live check remains deferred. Apple Mail compose and delivery via Messages, AirDrop, Telegram and WhatsApp require the user's Mac. I did not mount a real DMG locally or run native OS checks on Linux. `pip-audit` is unavailable in the review environment.

Only these two review artifacts were written.
