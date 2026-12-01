# Architect review, round 3

Read: pdf_signer/library/storage.py (export target check), tests/test_library_export_permissions.py.

- The export target check now compares the target and each of its parents with the protected paths (database, sidecars, legacy files, backup folder) by file identity (`samefile`). A case alias on a case-insensitive filesystem is therefore rejected with `library.save_failed`. A path that does not exist yet is not an alias.
- The new test covers the database and the backup folder. On a case-sensitive volume it simulates the alias by patching `Path.stat`. It also checks that the protected content is unchanged.
- The change is within the design and touches only the two files for the fix.

Not run by me (architect review does not run tests). The developer reports the full Linux suite and gate green. The Windows and macOS case-insensitive behaviour is only confirmed by CI.
