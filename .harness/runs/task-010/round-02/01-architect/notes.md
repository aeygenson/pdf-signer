Design updated: docs/design/task-010.md (all three security findings addressed; docs only, code not touched).

1. Link update (high): Word has no per-open switch and we must not change its global setting, so a pre-open Python scan (`office/word_guard.py`) refuses Word for docx with external links/fields/updateFields/external template (fail closed, falls to LibreOffice). `.doc/.rtf/.dot` skip Word.
2. macOS force-disable (medium): AppleScript saves, sets and reads back `automation security` before `open`, restores after; unavailable if it can't be set. Windows reads `AutomationSecurity` back before open too.
3. Windows reparse (medium): native junction test (and macOS symlink ancestor) must refuse and leave the target untouched.

Decision for you (new Q6): Word is NOT used for old .doc/.rtf/.dot, and for docx that have external links. They go to LibreOffice (or Pages on macOS). Recommended: yes, accept. Alternative: temporarily switch Word's UpdateLinksAtOpen off and restore it (changes the user's Word setting; I advise against it).
Nothing was run (docs-only step).
