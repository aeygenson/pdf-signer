Review (architect, round 1): rejected on one gap.

Gap: `.github/workflows/ci.yml:101` adds `PDF_SIGNER_REQUIRE_INSTALL_SH` to the "Full test suite" step. The design lists any edit in `.github/workflows/` under "Ask first" and the task says no workflow changes. The design also gave a way to avoid the edit: skip only when `CI != "true"`, and fail when `python3.14` is missing on CI.

Fix: revert the ci.yml change. Gate `tests/test_acceptance_install_linux.py` on `CI == "true"` as designed, and drop the `PDF_SIGNER_REQUIRE_INSTALL_SH` variable. If the developer thinks the edit is unavoidable, they should finish `needs_human` and ask.

The rest matches the design. I read the design, `docs/acceptance.md` (63 lines, 11 criteria, three live checklists) and the install test; I only grepped `bake.py` and `test_settings.py`. I did not run the suite.
- `bake` is now about 50 lines, down from about 60. This is acceptable.
- The one `type: ignore` in `tests/test_settings.py` is the intended read-only check.
- The skip in the install test is explained by the gate above, so it goes away with the fix.
