# Security review of task 014, round 1

**Verdict** Approved for the architect's next step. No high or critical findings.

## Reviewed

- Read the task diff from `1950934`, the approved task designs, the Python guidelines, and the existing saved-file validation, launcher and clipboard paths. The macOS launcher uses an absolute executable and argv with `--`. Cocoa gets an NSURL, and the subject is the basename. The share code rechecks the saved file before dispatch. Yahoo opens a fixed HTTPS URL and prepares a local clipboard attachment. The changes neither write the source PDF nor change whiteout behavior. Reviewed error paths and logs for secrets, document text and full paths.
- The CI installer filters version strings before using them in URLs, downloads over HTTPS including redirects, requires a valid SHA-256 match before mounting, uses a private temporary directory, and limits the privileged copy to the fixed LibreOffice path. The official checksum endpoint for 26.8.3 returned a 64-character checksum and the expected DMG filename. The same-publisher checksum trust assumption is recorded in the design. The CI workflow retains the mandatory LibreOffice check and read-only repository permissions.
- Reviewed the [PyObjC changelog](https://pyobjc.readthedocs.io/en/latest/changelog.html) and confirmed CPython 3.14 Apple Silicon wheel availability for both approved 13.1 dependencies. The built wheel metadata has exact Darwin-only pins. No tracked lockfile changed. [PyObjC core](https://pypi.org/project/pyobjc-core/13.1/) · [PyObjC Cocoa](https://pypi.org/project/pyobjc-framework-Cocoa/13.1/)
- Compared `tests/test_share_ui.py` to the baseline. The launcher test acquires no skip and retains both the heartbeat assertion and failure-message assertion. The `/proc` test handles the process-disappearance race and still checks that the process is gone. The three bridge suppressions are scoped and carry rule IDs and reasons. The two BLE001 handlers cover native dispatch and scheduling and omit exception details to keep paths private. The ANN401 suppression is for the untyped NSURL boundary. Native tests use a platform skip as designed.

## Finding

- **Medium, new in this task.** `pdf_signer/core/share/macos_bridge.py:154` derives a choice ID from its title and order. The fresh lookup at `pdf_signer/core/share/service.py:93` can resolve that ID to a different installed extension. A local fake-bridge check returned two services titled “Upload” in order A, B for menu discovery and B, A for dispatch. Choosing the first menu item handed the disposable PDF path to B. Native list reordering was unverified on Linux. If the list changes this way, an unintended installed extension can receive the PDF. Keep the choice tied to the original service and recheck it, or return unavailable when the identity cannot be verified.

## Verification

- Built the wheel from a temporary Git archive with `python -m pip wheel --no-deps --no-build-isolation --no-index`. Build and wheel metadata inspection passed. The `build` module was unavailable in the existing environment.
- Ran the code-quality gate, fake Cocoa tests and both affected flaky-test cases together with `python -m pytest -q -p no:cacheprovider` and explicit test paths. **18 passed**, including Ruff lint, Ruff format and the three mypy platform checks.
- Independently ran `QT_QPA_PLATFORM=offscreen PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -p no:cacheprovider` on Linux. **677 passed, 17 skipped** in 126.51 seconds. Three earlier full-suite logs from this round also recorded **677 passed, 17 skipped** each. `bash -n .github/scripts/install-libreoffice-macos.sh` passed. `git diff --check` reported one trailing space in the task design at line 65.
- `pip-audit` was unavailable. Native macOS and Windows tests, the real DMG install, Cocoa screenshots and the deferred Mac live check require their respective environments and are still open. No push or CI run was initiated by Security.
- Wrote only the two security handoff files.
