# Architect, round 2: design amended after security

Design: `docs/design/task-015.md`, new section "Round 2 amendments" (A1-A4). All four security findings are accepted.

- A1 (high): no job-level secrets. `secrets.` only in the `env:` of the single Sign step, which runs only on push to `main`. Skip-without-secrets is done in `signing.py` (exit 0, "skipped"). Later: a separate job with a protected environment.
- A2: I edited `docs/install.md` myself: install only from the canonical repo, a successful `main` run at a reviewed commit. PR artifacts are for reviewers.
- A3: Windows mail helper (`sys.executable -I -m ...windows_mapi`) is dispatched by `packaging/launcher.py` through an allow-list and `runpy`, plus a hidden import. No change in `pdf_signer/`. Needs a CI check and a live check with a desktop mail client.
- A4: full constraints files per OS (`packaging/constraints-*.txt`) and a `check_pins.py` drift check in CI. Licences added to `THIRD_PARTY.md`.

Not run: nothing (docs only). The developer must implement A1-A4 and the tests listed there.
