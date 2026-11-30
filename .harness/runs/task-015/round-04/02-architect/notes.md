Round 4 review: approved.
- Launcher test now sets cwd and PYTHONPATH to the repo root, so it imports the tree under test.
- The workflow check rejects any standalone `secrets` token (dot, index, bare, mapping key), with tests for both index forms. Only the signing-step label is exempt.
- I did not run the suite. The developer reports 714 passed and 17 skipped. CI on Windows and macOS is still to run.
