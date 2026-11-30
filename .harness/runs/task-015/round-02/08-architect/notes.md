# Architect, round 2: design update after the user's decision

Followed the user's decision (no secret bindings in any workflow). I did not review the code in this step.

Changed (docs only):
- `docs/design/task-015.md`: A1 now says no `secrets.` or `secrets:` anywhere in `.github/workflows/`.
  The `Sign (skipped without secrets)` step stays as an inert hook (`signing.py` prints "skipped", exits 0).
  Future signing is described as a separate job on `main` with a protected environment and a fresh runner, not implemented.
  Test contract: no workflow file contains `secrets.`; `signing.py` with an empty env exits 0 and prints "skipped"; `sign()` raises.
  The old "Signing hook" binding and test 5 were aligned. The file is trimmed to 299 lines.
- `docs/install.md`: short "Signing (future, not implemented)" section.

For the developer: remove the job-level `env:` with the five `secrets.` lines (`.github/workflows/package.yml:79-83`)
and any `if:` on them. Update the workflow tests and the `signing.py` tests to the new contract.

Not run: no code or tests were touched.
