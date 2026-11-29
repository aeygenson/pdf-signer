# Architect review, task-010 round 1 (Step 1: platform base)

**Read:** design (A, F, Steps), `core/platform.py`, `paths.py`, the `sys.platform` guards in `fsutil.py`, `process_group.py` and `runner.py`, `tests/conftest.py`, `tests/platform_marks.py`, `tests/test_code_quality.py`, `tests/test_platform_paths.py`, and the skip markers in the library tests.

**Matches the design:**
- `HostOs`, `Probe`, `current_os`, `system_probe` and the Windows and macOS LibreOffice candidate lists have the designed names and behaviour. The registry read is lazy, tries both the 64-bit and 32-bit views, and never raises.
- `paths.py` gives `%APPDATA%\pdf-signer` on Windows (falling back to `~\AppData\Roaming` when unset or relative) and `~/Library/Application Support/pdf-signer` on macOS. Linux paths are unchanged.
- All `os.name == "posix"` guards in the three modules are now `sys.platform != "win32"`.
- `conftest.py` has the autouse home isolation (`HOME`, `USERPROFILE`, `APPDATA`, `LOCALAPPDATA`), conditional offscreen mode, and the `real_desktop` marker.
- `platform_marks.py` provides `posix_only`, `windows_only`, `macos_only` and `needs_libreoffice` (fails instead of skipping when `PDF_SIGNER_REQUIRE_LIBREOFFICE=1`).
- `test_code_quality.py` runs ruff check, ruff format and mypy for linux, win32 and darwin.
- `tests/test_platform_paths.py` covers path selection per OS, Linux call-time resolution, a settings and library round trip, and the Windows and macOS detection with fakes.

**The harness's "weakened checks" signs are justified:**
- The skips in the library and storage tests are POSIX-only tests (modes, FIFOs, owners) that now skip with a stated reason.
- The `noqa PLC0415` in `platform.py` carries a PY-IMP-5 reason, because only Windows has `winreg`.

**Not run:** I have no shell in this step, so I did not run pytest or mypy. I rely on the developer's report of a green Linux suite plus my reading of the code. The tester should run the full suite and all three mypy targets.

**Open:** Steps 2-8 (runner, converters, share, open-with, CI) are still ahead. The developer correctly did only Step 1.
