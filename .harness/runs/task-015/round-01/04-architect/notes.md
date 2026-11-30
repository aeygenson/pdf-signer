Architect review, round 1: approved.

Read: design, package.yml, signing.py, the grep of silenced checks, developer notes. I ran no tests (no shell in this role); I rely on the developer's logged Linux run (695 passed, gate clean).

- The flagged "silenced checks" are justified: S603 for subprocess calls with fixed tools, N802 for AppKit selector names. The "skipped" and "unfinished" hits are false positives: the `skipifsilent` flag in the .iss, the signing step's name "skipped without secrets", and `sign()`, which deliberately fails loudly.
- Workflow matches the design: first-party actions pinned by SHA, `contents: read`, two sign steps guarded by `if:`, secrets only in the job-level env, and uploads as designed. It runs on the `harness/**` branches as well, as ci.yml does.
- Two deviations, both justified and documented by the developer:
  1. macOS minimum is 14.4 instead of 13.0, because the pinned Qt/PySide wheels need it.
  2. The OpenWithProgids value is an empty REG_SZ, because Inno `none` creates only the key.
- Open, not provable on Linux: native CI builds, installer, smoke tests and sizes. The orchestrator pushes the branch to run them. The user's live checks remain as in the design.
