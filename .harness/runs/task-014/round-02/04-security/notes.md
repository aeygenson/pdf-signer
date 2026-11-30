# Security review, task 014 round 2

**Approved for the architect.** No high or critical findings. The two findings below are non-blocking under the Security verdict rules.

## Reviewed

- Compared the task changes against `1950934`. Read the task designs, the earlier Security finding and human decision, and the share, saved-file, worker, clipboard and launch code. Round 2 assigns a fresh ID to each native service and retains the original object for dispatch. The worker checks the document path and saved-file identity. The regression test reverses two same-title services and checks both original-object dispatch and rejection after a fresh discovery.
- Checked application launches, file ownership and error paths. Native services get file URLs, Finder and app launches use separate arguments, and Yahoo opens a fixed HTTPS URL. Sharing does not write the source PDF. The diff leaves whiteout behavior unchanged. Share failure logs suppress exception details that could contain paths. Found no added secrets.
- Read the CI installer and workflow. Version strings are validated before use in URLs. HTTPS is required even for redirects. The DMG hash must match before the image is mounted read-only. Temporary files use a private directory and any elevated copy targets the fixed LibreOffice location. The same-publisher checksum trust assumption is recorded in the design. Repository permissions remain read-only and LibreOffice remains mandatory.
- Confirmed CPython 3.14 Apple Silicon wheels for both exact PyObjC pins and read the release changelog. The wheel metadata makes both pins Darwin-only. No tracked lockfile changed. [PyObjC core](https://pypi.org/project/pyobjc-core/13.1/) · [PyObjC Cocoa](https://pypi.org/project/pyobjc-framework-Cocoa/13.1/) · [PyObjC changelog](https://pyobjc.readthedocs.io/en/latest/changelog.html)
- Compared the launcher test to baseline. It adds no skip and still asserts both a GUI heartbeat during the launch and a visible launch error. The process test handles the `/proc` disappearance race and still asserts that the process tree is dead. The three suppressions in `macos_bridge.py` are narrow and documented under PY-TOOL-2. The two BLE001 suppressions isolate native dispatch and scheduling errors under PY-ERR-2. The ANN401 suppression is limited to the untyped NSURL boundary under PY-TYPE-3.

## Findings

- **Medium, new in round 1.** A selected native service can receive the PDF after the worker reports failure. The cancellation check is at callback entry, and the irreversible handoff occurs after native preflight. I reproduced the sequence on Linux with a fake service whose `canPerformWithItems_` waited for the worker to report failure, then returned true. `performWithItems_` was still called once. This concerns the timing of dispatch to the chosen service and is separate from the resolved wrong-service issue. Honor cancellation before starting the handoff and distinguish an already-started handoff from a failure to start. Native frequency is unknown. `pdf_signer/core/share/macos_bridge.py:198`
- **Low, new in round 1.** Linux hides Yahoo Mail (web) if `xdg-open` is absent. That matches the short task design's Evernote-style probe and differs from the explicit always-shown rule in section 3.9 and the task brief. Reconcile the rule and test the missing-launcher case. `pdf_signer/core/share/linux.py:54`

## Verification

- Built the wheel from a temporary Git archive with `python -m pip wheel --no-deps --no-build-isolation --no-index . -w wheel`. Build and both Darwin-only metadata checks passed.
- `bash -n .github/scripts/install-libreoffice-macos.sh` passed. `git diff 1950934 --check` reported one trailing space in `docs/design/task-014.md:65`.
- Independently ran `QT_QPA_PLATFORM=offscreen PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -p no:cacheprovider` on Linux. **679 passed, 17 skipped** in 138.00 seconds. Also inspected all three existing round 2 Linux suite logs, each with the same counts.
- Ran `python -m pytest -q -p no:cacheprovider` with `tests/test_code_quality.py`, the two same-title service cases, the UI launcher failure case and the Linux conversion exit case. **9 passed** in 38.05 seconds, including Ruff lint, Ruff format and all three mypy platform views.
- `pip-audit` was unavailable. Round 2 CI, its native-desktop tests and Share menu screenshots, and the deferred Mac live checks remain outside this local Linux review. Security did not push or start CI.
- Wrote only the two harness handoff files. No project source or tests were changed.
