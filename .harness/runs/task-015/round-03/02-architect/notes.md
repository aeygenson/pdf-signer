Architect review, round 3. Read package.yml (signing step, lines 73-78) and tests/test_packaging_metadata.py (160-183).
- No `secrets.` and no `secrets:` key anywhere in the workflows; tests enforce it.
- Sign step is an inert hook: no env, `if:` only on event/ref (not on secrets), runs signing.py, which skips with exit 0. Matches design A1.
- Did not run the suite myself; relying on the developer's report. Next: tester.
