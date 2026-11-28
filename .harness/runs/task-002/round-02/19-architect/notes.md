Review (architect, round 2): the Whiteout wording matches the user's decision across docs/design.md, docs/design/task-002.md (Risks) and the ru/en strings.

Read, not run:
- whiteout.description exists in both languages with the same meaning (text and images removed, traces possible in rare PDFs).
- The Whiteout tool tip and the save-overwrite prompt use that string (pdf_signer/ui/tools.py:99, pdf_signer/ui/save_actions.py:59).
- save.pending_redactions, save.retained_image and save.retained_content are in both ru and en and match the SaveError keys in core/bake.py and core/whiteout*.py.
- The design Risks section no longer promises full removal.

I did not run the tests. The tester runs them next.
