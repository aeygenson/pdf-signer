# Tester, round 3
Ran: full suite on Linux with PDF_SIGNER_REQUIRE_LIBREOFFICE=1, offscreen: 529 passed, 10 skipped (gate included). Same as developer's claim.
Read the round-3 diff (ci.yml, document.py Windows stream branch). Probed pymupdf stream open with filetype "pdf"/"PDF"/"": all work.
Not run: real Windows/macOS behaviour (the Windows stream branch is only exercised on Linux by a test). Four-runner CI rerun is pending with the orchestrator.
No new tests or issues.
