# Tester, task 014 round 2

Read: the round 2 diff (macos.py, macos_bridge.py, service.py, tests/test_share_macos.py), the UI choice path (share_actions.py), and the round 1 human rejection.
Fix is correct: each discovery gives opaque uuid IDs; the share sheet uses the menu's discovery for that path; a stale or missing ID gives share.error.unavailable and nothing is sent. A single-service menu still works, because the UI sends the service's own ID.

Ran (Linux, offscreen, PDF_SIGNER_REQUIRE_LIBREOFFICE=1): the full suite 3 times, 679 passed and 17 skipped each time, so the two flaky tests held.
Mutation in a temporary copy: restoring the re-discovery in service._dispatch makes test_cocoa_share_choice_cannot_switch_to_a_same_title_service[False] fail. The copy is deleted.
Not run: real CI (the orchestrator runs it) and native macOS (the Mac live check).
Residual: the user's own action in a split second between menu and click is outside scope.
