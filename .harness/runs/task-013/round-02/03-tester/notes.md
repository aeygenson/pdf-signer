Tester, round 2. Read the round-2 diff (windows_mail.py, windows_mapi.py, ci_screenshots, three test files).
Ran: full suite on Linux (offscreen) -> 656 passed, 15 skipped (gate included).
Mutations in a temp copy (deleted): inverted ANSI round-trip condition -> 5 MAPI tests fail; DLLPathEx re-added -> registry precedence test fails. Tests can fail.
All three requested fixes are covered: compact Share menu (64 px check + new test), Simple MAPI-only detection with fallback test, MAPISendMailW with Unicode flag for lossy paths (both cases tested).
Not tested: real MAPI/Explorer/clipboard on Windows (deferred live check). Residual: round-trip test mocks the code page; real mbcs is checked only on Windows CI.
