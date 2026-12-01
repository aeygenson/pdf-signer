# Final review, task-016 round 3 (architect)

Verdict: approved, next human (the design asks for a user-only live check).

Read: design, storage.py `_check_export_target` and `_check_location`, security's handoff. I did not rerun the suite; I rely on the developer's, tester's and security's logs for the Linux run.

Round 3 fix matches the design: export rejects aliases of the database, sidecars, legacy files and backup folder (`_same_file` over the target and its ancestors).

Security's medium finding (an absent `-wal` spelled in another case on case-insensitive APFS) is accepted as a documented residual risk. It needs the user to choose that exact name inside the library folder. It is recoverable and leaves the database bytes intact. I added it to the Risks section of the design.
Security's low finding: I fixed the design text (Windows export ACL is set at CreateFileW, not via icacls).

User should check (design, "Only the user can check"): install the app on Windows and on macOS, put an old `library.json` + `signatures/` library in the data folder, start the app, and confirm that:
- the library migrates and the signatures are all present;
- the old files are in the backup folder;
- export and import in «Управление подписями» work (round trip, summary shown).

Also look at the CI screenshots (light and dark) of «Управление подписями» with the export/import buttons, and confirm CI and Package are green on linux, windows and macos-arm.
