# Architect review, task-015 round 2

I read the code and compared it with the design. I did not run the test suite or the gate, so the "706 passed" claim is the developer's and is unconfirmed.

All four amendments are implemented as designed:
- **A1:** `secrets.` appears only in the `env:` of the `Sign` step in `package.yml`. That step runs only on a push to main. `signing.py` prints "signing skipped" and exits 0 without credentials, and `sign()` raises. The tests cover this.
- **A2:** `docs/install.md` points only to the main branch. A test covers it.
- **A3:** `launcher.py` has `mapi_helper_args`, which accepts only the exact `-I -m pdf_signer.core.share.windows_mapi` form. `build_windows.py` has the hidden import. The Windows smoke test runs the helper. Tests exist.
- **A4:** `constraints-windows.txt`, `constraints-macos.txt` and `check_pins.py` exist, with `diff_pins`. The workflow installs with `-c` and runs the pin check. Tests exist.

The "silenced check" flags are single `noqa` comments with a stated reason (for example S603 on the pip call in `check_pins.py`). I accept them.

The Windows and macOS CI results and the user's live checks are still open, as the design says.
