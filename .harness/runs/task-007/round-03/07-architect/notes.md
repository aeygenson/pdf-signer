# Task 007 final review (architect)

**Approved, sent to you for the live check.** The code, tests and fixes match docs/design/task-007.md. The tester's and security's findings are fixed or accepted. Security reports 352 tests, ruff, mypy and the wheel build passing; I did not re-run them.

The suppression comments are narrow and have reasons (checked by security). No new dependency was added. The design Risks now record the accepted deleted-widget appearance-stream risk.

## What you should check (KDE/Wayland, `examples/sample_form.pdf`)
1. Open it. The fields are tinted. Check light and dark themes, and toggle the highlight off and on.
2. Type Latin and Cyrillic in the text fields. Type a long text in the multi-line field. Try to exceed the 5-character field.
3. Tick the check box. Pick a radio option and a list value. Choose from both combos, and type a free value in the editable one.
4. Tab and Shift+Tab through all fields, including the rotated second page. Try Ctrl+Z and Ctrl+Shift+Z.
5. Save as `filled.pdf`. Open it in Firefox and Okular and confirm all values, including Cyrillic.
6. Use File → "Save flattened copy as…" and reopen the result. There should be no fields (no tint, clicks do nothing) and the text should still be visible. The original sample must be unchanged.
