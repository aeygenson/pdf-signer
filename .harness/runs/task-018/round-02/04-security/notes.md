# Security review for task-018, round 2

## Reviewed

- Reviewed the complete project diff against `49a6876`, the task design and prior handoffs, and the relevant sections of the project design, architecture, install guide, and Python guidelines.
- Traced PDF preparation through serialization, output checks and atomic replacement. The bake refactor preserves audit order, passes the same bytes through verification, and keeps the save exception boundary. The acceptance map documents whiteout as a visual cover and records the residual save and library races.
- Checked settings validation and private storage, the allowed link schemes, Office conversion coverage, the installer process and generated metadata, and the desktop mail helper. The mail test exercises rejection of an unsafe resolved path. Existing tests cover an absent helper and replacement of an inherited MAILER. Found no added secrets, workflow changes, dependency changes, or lockfile changes.
- The installer skips unsupported platforms and is opt-in locally. On Linux with `CI=true` it requires Python 3.14 and runs. The two S603 suppressions cover argv-based subprocess calls with timeouts (PY-SEC-2). The settings index suppression intentionally tests runtime immutability (PY-TYPE-4). All three are scoped to one line and cite a reason (PY-TOOL-2).

## Changed

Only these two review files in the harness inbox. Builds and tests used temporary copies of the reviewed commit.

## Ran on Linux

- `CI=true PDF_SIGNER_REQUIRE_LIBREOFFICE=1 QT_QPA_PLATFORM=offscreen python -m pytest -q -ra --durations=10 -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true` passed with 941 passed and 19 skipped in 186.33 s. The installer test passed in 16.87 s with desktop-file-validate available. Skips covered native platform or desktop checks and two unavailable native network-namespace probes.
- `python -m pytest -q -ra tests/test_code_quality.py` passed all 6 checks, including Ruff and mypy views for all three systems.
- `python -m pip wheel --no-build-isolation --no-deps --wheel-dir <temporary-directory> .` built `pdf_signer-0.1.0-py3-none-any.whl`. `git diff --check` on the project diff passed.

## Open

- A slow Linux install lasting over 180 s can terminate pytest before the 300 s timing assertion. The measured install was comfortably below both thresholds.
- Windows Package can miss an absent application open command or a broken ProgID open command. The current generated installer declares both.
- The first-launch checklist should carry forward the install guide's provenance requirement before users override SmartScreen or Gatekeeper.
- GitHub Actions CI, native Windows and Apple Silicon Package, and the live checks were outside this Linux review. The orchestrator still owns CI and Package verification. The Python dependency audit tool was unavailable.
