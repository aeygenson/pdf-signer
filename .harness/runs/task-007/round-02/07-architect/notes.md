# Architect review, task-007 round 2

Approved. I read the code and ran no tests, since I have no shell. I rely on the developer's log of 331 passing tests plus the earlier tester and security steps.

- `forms_audit.py` collects the covered widgets and their form graph. It walks field ancestors, appearance states and nested resources, and handles cycles.
- `bake.py` computes `covered_fields` before `prepare_forms`. It prunes resources before serializing the candidate. It then checks the serialized candidate and raises `save.retained_content` before any destination write. This matches the human's fail-closed decision.
- File sizes are within 300 lines: `bake.py` has 299, `forms_audit.py` has 71 and `forms_read.py` has 237.
- No scope or Ask-first violations.
- `bake.py` is at the line limit, so any further growth needs a split.
- The refusal may be conservative: a surviving object that shares a font with a covered field also triggers it. The developer disclosed this.

The live check on KDE/Wayland (Firefox and Okular) stays with the user.
