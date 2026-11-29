# Tester, task-007 round 2

Approved.

## Ran
- Full suite with the main repo's venv, which imports the worktree code: 331 passed before my change. 332 should pass after it. The last full run was before I rewrote my new test, so I reran only tests/test_forms_tester.py (7 passed).
- `ruff check`, `ruff format` and `mypy` on pdf_signer and tests are clean (152 files).

## Added
- `tests/test_forms_tester.py::test_flatten_drops_appearance_shared_with_other_widget`. A covered field's vector appearance is also in an uncovered widget's `/AP /D`. After the flattened save, no widget remains and the stream is absent from the output. The source bytes are unchanged.
- My first version expected a refusal. Flatten removes the other widget too, so the shared stream is not retained. The audit is correct here, and the test now asserts the real outcome.

## Not done
- I did not run mutation checks (flipping conditions in a temporary copy). The developer's regressions were reported failing on the old code.
- The KDE/Wayland check in Firefox and Okular is left to the user.
