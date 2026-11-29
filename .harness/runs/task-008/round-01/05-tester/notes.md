# Tester notes, task-008 round 1

Ran: full suite with the project venv, QT offscreen: 388 passed. tests/test_convert*.py: 36 passed, 0 skipped, so the real LibreOffice tests ran. No stray soffice and no pdf-signer-convert-* dirs left after the run.
Weakened-check flags: the skips (Linux-only, soffice missing) and the noqa lines carry a rule ID and a reason; OK.
Read convert.py, process_group.py and run_tree against the design: argv, copy-in, tree kill, temp dir cleanup all match.

## Defect found (rejected)
`_matches_format` (core/convert.py ~line 85) is not in the design. It refuses input whose content does not match the suffix, but LibreOffice detects the real format and converts these files fine:
- an RTF file named `.doc` (common: generators and mail systems save RTF/HTML as .doc);
- an RTF or an old .doc named `.docx`.
Repro: write `{\rtf1\ansi Hello world}` to `a b.doc`, call `convert_to_pdf(path)`: ConvertError('convert.failed'). The same file with `soffice --convert-to pdf` produces `a b.pdf`.
The goal of the gate (reject text imported from damaged files) is reasonable, but the result is that valid documents cannot be opened. Needs either the developer relaxing it (accept any of the known signatures for any suffix: zip, OLE, RTF) or an architect decision.

Mutation tests: not run (no time for a copy of the project); I only did the reproduction above.
Not tested: the user's live KDE/Wayland check.
