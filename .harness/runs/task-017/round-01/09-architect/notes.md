# Architect final review, task-017 round 1

Verdict: rejected (one gap for the developer).

I read: `pdf_signer/ui/save_actions.py`, `tests/test_library_private_group.py`, the project's existing use of `FzErrorBase` (`core/bake.py:93`), and security's handoff. I did not re-run the suite.

## Gap
- `save_actions.py:176-190` (`_after_save`) catches only `OSError`, `ValueError` and `RuntimeError`. `FzErrorBase` derives from `Exception` directly, so a native MuPDF failure during `set_document` or the form rebuild escapes. The user then sees no "file saved" warning. The project already treats `pymupdf.mupdf.FzErrorBase` as a real error at `bake.py:93`. Task item 2 says any error after the save must be shown as the saved warning.
- Fix: include `pymupdf.mupdf.FzErrorBase` in the post-save handlers, make sure cleanup (`saved.close()`) cannot mask the warning, and add a UI test that injects the native error.

## Security's low findings
- `test_library_private_group.py`: the test already carries `@posix_only` at line 22, so the Windows skip inside `_fake_accounts` is a redundant guard. Not a gap. Leaving it is fine. The developer may remove the dead skip, but it is not required.
- The design file is over 200 lines by `wc -l`. This is a docs-only deviation and does not affect behaviour. I am not holding the work for it. The orchestrator approved the design as written.

## Not checked
Beyond the gap above, I did not re-verify the rest of the design (splits, table, suppressions). Security and the tester reported them as passing.
