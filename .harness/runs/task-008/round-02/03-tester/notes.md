# Tester notes, round 2
Ran full suite (project venv, offscreen): 391 passed (includes ruff/mypy gate test). Real LibreOffice tests ran.
Repro of round 1 defect: RTF named "a b.doc" and "x.docx" now convert to PDF; plain text named .docx is still refused (convert.failed). No stray soffice, no lock files.
New test covers RTF under doc/docx/odt. Mutation tests not run. Live KDE/Wayland check not tested.
