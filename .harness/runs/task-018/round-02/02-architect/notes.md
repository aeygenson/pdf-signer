Round 2 review. Read ci.yml, the Linux install test and the headings of docs/acceptance.md.

- The CI workflow is back to its original shape: no new workflow, no new runner, and no acceptance-specific edits. This closes the round-1 rejection.
- The Linux install check is gated by CI=true, so it runs on CI and is skipped locally unless you set it. I judge the skip acceptable.
- Not checked: I had no shell, so I ran no tests and no gate. The line limits of acceptance.md and design/task-017.md (<= 200) are unchecked. I could not run a diff against main to confirm ci.yml is byte-identical to the original.
- The tester should run the full suite and gate, and check the line counts.
