# Task 018 developer round 2

## Read

- Task 018 design, project design section 9 and plan item 13, architecture, install docs, Python guidelines, acceptance map, Linux installer and test, CI workflow, and the round 1 handoffs.

## Changed

- Restored `.github/workflows/ci.yml` to its pre-task contents. The install test depended on a task-specific workflow setting and skipped with only `CI=true`. It now uses `CI=true` and requires Python 3.14 on Linux CI. The acceptance map gives the equivalent local opt-in command.
- The Linux-only and local opt-in skips are intentional. The existing two S603 suppressions cite PY-SEC-2 for the fixed argument lists and timeouts used by the installer and desktop validator. The existing `ignore[index]` in `tests/test_settings.py` cites PY-TYPE-4 because the test deliberately attempts an assignment to verify runtime immutability.

## Design conflicts settled

- The round 1 orchestrator decision allowed an extra workflow variable to make the real install opt-in locally and required on Linux CI. The approved design at `docs/design/task-018.md:124` and the round 1 architect review specify using `CI=true`. Using `CI=true` keeps both execution requirements and removes the workflow edit.

## Ran on Linux

- With CI=true and the custom variable absent, the targeted installer previously skipped. A JUnit assertion requiring it to execute failed. After the fix, the same assertion passed with 1 passed in 18.25 s. The installer call took 18.22 s and desktop-file-validate was available.
- The targeted installer skipped with CI unset. With CI=true and an empty executable search path it failed at the expected Python 3.14 assertion.
- `python -m pytest -q -ra tests/test_code_quality.py tests/test_ci_workflow.py tests/test_acceptance_doc.py` passed all 8 checks, including Ruff, mypy for the three platforms, and the node ID limit.
- `CI=true PDF_SIGNER_REQUIRE_LIBREOFFICE=1 python -m pytest -q -ra --durations=10 -o faulthandler_timeout=180 -o faulthandler_exit_on_timeout=true` passed with 941 passed and 19 skipped in 203.20 s. The installer took 18.60 s. The skips were for native platform and desktop checks and two unavailable network namespace probes.
- `git diff --check` and `git diff --exit-code 5cfb56d -- .github/workflows` passed.

## Pending

- The orchestrator runs GitHub Actions CI on Linux, Windows and Apple Silicon macOS, plus the native Windows and macOS Package checks. The real Linux installer built and installed the source locally. The native bundles and the live checklist remain for the later stages.

## Noticed, not touched

- No new out-of-scope issues observed.
