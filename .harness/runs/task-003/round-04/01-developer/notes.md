# Developer round 4

**Read.** Reviewed the task design, the cross-platform conventions, earlier handoffs and the round 3 user decision. Inspected the reported test module, the neighboring library test and the filesystem helper. The collection issue first appeared in round 3 and had no prior fix attempt.

**Changed.** Moved `grp` and `pwd` imports into the POSIX-only helper and the test that directly patches `pwd` in `tests/test_tester_private_group.py`. Previously, the imports raised during collection on Windows before pytest could apply the platform skip marker. All existing cases, assertions and skip conditions are preserved.

**Ran.**

- `PYTHONDONTWRITEBYTECODE=1 /tmp/pdf-task003-heif/bin/python /tmp/task003-check-posix-imports.py` blocked imports of both POSIX modules and loaded the test module. Before the fix it raised `ModuleNotFoundError` for `grp`. After the fix it loaded all six test functions, one of which is parametrized.
- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 /tmp/pdf-task003-heif/bin/python -m pytest -p no:cacheprovider -q -rs` passed all 241 tests in 23.89 seconds, with zero skips.
- `/tmp/pdf-task003-heif/bin/python -m pip --disable-pip-version-check wheel --no-deps --no-build-isolation --no-index --wheel-dir "$wheel_dir" .` built `pdf_signer-0.1.0-py3-none-any.whl` offline.
- `git diff --check` passed.

**Open checks.** Native Windows pytest was unavailable in the Linux workspace. On Windows, verify that the module collects and all eight POSIX-specific cases are skipped. The project specifies no required formatter or linter. The user's live CV and PDF form check in Okular and Firefox remains pending.

**Design conflicts settled.** None.

**Noticed, not touched.** None.
