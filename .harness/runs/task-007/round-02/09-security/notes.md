# Task 007 security review, round 2

**Rejected.** Send the deleted-page privacy issue to the developer.

## Open finding

- **High · Deleted page and private form values retained.** At `pdf_signer/core/forms_save.py:17`, restoring a catalog opening action after page selection can restore a reference to a deleted page. A PDF author can supply a normal GoTo action targeting the first page. When the user deletes that page and shares the saved copy, a recipient can still recover the page and its field values from the PDF objects. The field-tree prune at line 56 only visits the AcroForm tree. The flatten check only visits displayed pages. Repair or remove destinations to deleted pages while preserving JavaScript as required, and verify the serialized copy before atomic replacement (PY-ERR-7).
- **Reproduced with the synthetic fixture.** After deleting page 1, both ordinary save and flatten showed one page but contained two page dictionaries and retained a synthetic marker in the deleted field's `/V`. Ordinary save retained 12 widget dictionaries and flatten retained nine. The selection-only control contained one page, three surviving widgets, and no marker. The source stayed in a temporary directory.

## Read and checked

- Compared the project diff against `f6531f5`. Reviewed the design, risks, architecture, Python rules, prior security handoffs, human decision, untrusted PDF names and values, action handling, encryption permissions, signature warnings, save and share entry points, atomic staging, and dependencies. No new runtime dependency, lock-file change, subprocess, or network path. Field logs reviewed contain counts or generic diagnostics. The read and write code does not invoke PDF JavaScript actions.
- The round 1 field-dictionary finding and the earlier round 2 shared-appearance finding concerned whiteouts on pages the user kept. The new graph audit covers those objects and rejects the serialized candidate when a covered appearance remains reachable. The suite exercises surviving rollover and down appearances, a nested appearance resource, and a normal flattened whiteout. This finding concerns a separate operation and cause. Restoring the opening destination after page selection reintroduces a deleted page outside the page tree, even when there are no whiteouts.
- Reviewed five narrow suppressions under PY-TOOL-2. `form_actions.py:52` accepts the positional Qt signal value. `form_editors.py:138` and `:158` preserve Qt override names. `page_view.py:184` preserves the Qt override and positional argument. `test_forms_write.py:23` exercises Cyrillic input. Each has a same-line rule ID and reason.

## Changed

Only the two inbox reports.

## Ran

- `QT_QPA_PLATFORM=offscreen python -m pytest -q -p no:cacheprovider` using the project virtual environment and temporary caches. **332 passed in 40.88s.** The initial run had 330 passes and two quality-test failures because I set Ruff's boolean cache variable to `1`. The rerun used a temporary Ruff cache directory.
- `ruff check --no-cache pdf_signer tests` passed. `ruff format --check --no-cache pdf_signer tests` reported 152 files formatted. `mypy --cache-dir /dev/null pdf_signer tests` reported no issues in 152 files.
- `git diff --check f6531f5 HEAD -- . ':(exclude).harness'` passed. `python -m pip wheel --no-cache-dir --no-build-isolation --no-deps` built the wheel from a Git archive in a temporary directory.

## Did not run

- `pip-audit` was unavailable in the project virtual environment and on PATH.
- The KDE/Wayland live check in Firefox and Okular remains with the user.
