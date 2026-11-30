Review (architect, round 2): approved.

Read: docs/design/task-012.md, pdf_signer/core/office/mac_cleanup.py, tests/test_office_mac_cleanup.py (skip).
- The macOS quit uses the default save prompt and the relaunch risk is documented in the design Risks, as the user approved.
- The only skip is a platform skipif (win32, POSIX file locks), which is legitimate and not a weakening.
- Not run by me: the suite and CI; the tester and CI check those.
