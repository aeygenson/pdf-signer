# Task 007 security review, round 2

**Needs human decision.** The same redaction privacy issue has another variant. The recommended decision is to require one fix that verifies covered field payloads across both dictionary and appearance references before committing the output.

## Open finding

- **High · A covered field’s appearance can remain recoverable.** The round 2 audit at `pdf_signer/core/forms_audit.py:44` and `:55` records the widget, its field ancestors, and indirect values from `/V`, `/DV`, and `/RV`. It omits the field’s appearance streams. If a source PDF shares a vector appearance between a covered widget and a non-widget annotation’s inactive rollover appearance outside the whiteout, the surviving annotation can keep that stream reachable after the field and its value objects are removed. Outlined glyphs yield no search terms. The no-terms branch at `pdf_signer/core/whiteout.py:145` treats remaining annotation appearances as interpreted, and `pdf_signer/core/whiteout_payloads.py:252` skips those streams. A recipient could extract and render the retained appearance to recover a field value even though the page looks redacted. This is a static finding in the new flatten workflow, which uses the existing stream audit. The ordinary Cyrillic test and the retained-dictionary tests do not cover an independently retained appearance. Verify that covered appearance payloads are removed or sanitized, or fail before replacing the destination (PY-ERR-7).

## Prior rounds

- Round 1 Security rejected the flattened-whiteout path at `pdf_signer/core/forms_save.py:87` because a retained PDF action could keep covered form data reachable despite successful visual redaction. The round 1 human decision requires that covered values be unrecoverable.
- Round 2 Developer added the object audit above. The regressions at `tests/test_forms_save.py:162` check field and indirect value references and the Tester’s case at `tests/test_forms_tester.py:78` checks Cyrillic. Those variants now pass. The retained appearance has the same root cause, so the decision goes to the user under the Security role’s repeat-finding rule.

## Read and checked

- Compared against `f6531f5`. Reviewed the task design and risks, architecture, Python guidelines, prior handoffs, form read/edit/flatten paths, existing whiteout audit, save and share entry points, and form regressions.
- Checked PDF values and names at serialization, permission and signature gates, XFA handling, atomic replacement and Save As source protection. No JavaScript activation or action execution call was found in the form paths. No new process, network, package, or lock-file change. Form logs record counts, and test inputs are synthetic. The round 2 per-widget exception guard covers the earlier loader failure.
- The five flagged suppressions are narrow and reasoned under PY-TOOL-2. `form_actions.py:52` accepts Qt’s positional signal value, `form_editors.py:138` and `:158` preserve Qt overrides, `page_view.py:184` preserves a Qt override and its positional argument, and `test_forms_write.py:23` exercises Cyrillic.

## Changed

Only the two harness inbox reports.

## Ran

- `QT_QPA_PLATFORM=offscreen python -m pytest -q -p no:cacheprovider` with the project virtual environment and caches directed to /tmp. **327 passed in 43.85s.**
- `ruff check --no-cache pdf_signer tests` passed. `ruff format --check --no-cache pdf_signer tests` reported 152 files formatted. `mypy --cache-dir /dev/null pdf_signer tests` reported no issues in 152 source files.
- `git diff --check f6531f5 HEAD` passed.
- `python -m pip wheel --no-cache-dir --no-build-isolation --no-deps --wheel-dir <temporary directory> .` built the wheel from a Git archive in /tmp.

## Did not run

- No reproduction of the retained-appearance variant was run. The finding follows the source paths above.
- `pip-audit` was absent from PATH and the project virtual environment.
- The KDE/Wayland live check in Firefox and Okular remains with the user.
