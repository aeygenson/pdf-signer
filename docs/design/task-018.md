# Task 018: polish and full acceptance run (plan item 13)

## Goal

Every machine-checkable part of design.md section 9 (criteria 1-11) runs as an automated test
in CI on linux, windows and macos-arm. The installed-app checks run in the Package workflow
(windows, macos-arm). `docs/acceptance.md` maps each criterion to its tests and ends with a
short per-system checklist of what only a person can check (the Mac live check is planned
around 2026-12-07). Real bugs found by the new tests are fixed with the smallest change.
Small low-severity leftovers from earlier reviews are cleaned up. No behaviour change except
real bug fixes.

## Out of scope

- New features, new dependencies, new workflow files, new runners, workflow edits
  (see Ask first).
- Redesign of bake, settings or the library. Item 14 (PDF to Word/Excel).
- Visual comparison in other viewers (Firefox, Okular, Preview, Acrobat): live checklist only.
  PyMuPDF read-back is the machine substitute.
- Redaction. Whiteout stays a visual cover (user rule). Races caused by the user's own
  action within a split second are listed as residual risks in docs/acceptance.md.

## Changes

The developer first greps `tests/` for each criterion to reuse what exists (a large part of
the suite already covers pieces: test_viewer, test_forms_*, test_bake_*, test_render_typed,
test_from_scan, test_library_*, test_settings*, test_editing_save_ui, test_save_*_ui,
test_convert_*, test_real_libreoffice, test_open_events, test_real_desktop,
tests/ci_installed.py, tests/ci_smoke_built.py). A new test is written only where a
criterion has no end-to-end test. New test files are named `tests/test_acceptance_<topic>.py`,
each <= 300 lines, sharing helpers via `tests/acceptance_helpers.py` (not a test module).
Use the existing fixtures (`pdf_factory`, `form_factory`, `scan_factory`, `qtbot`, `platform_marks`).

### A. docs/acceptance.md (<= 200 lines, English, same style as docs/install.md)

For each criterion 1-11: one table row or short block with: criterion in one line; automated
tests (file::test name, short); systems (linux/windows/macos-arm, and "Package" for installed
checks); left for a person. After the 11 blocks: "Residual risks" (whiteout is not redaction;
the user's own split-second actions, e.g. editing/removing the file between open and save;
tests measure, they do not replace a look in another viewer) and the live checklist.

Live checklist (each item one line: action -> expected result), grouped Windows / macOS / Linux:
- Windows: first start through SmartScreen (unsigned installer: "More info" -> "Run anyway",
  app starts); "Open with" for .pdf/.docx/.odt shows PDF Signer; double-click opens the file;
  open a signed PDF in Firefox and Acrobat: positions and sizes equal; scroll a 100+ page PDF:
  no visible stutter; Word conversion of a .docx with Cyrillic (if Word is installed); share by
  mail opens the default mail client with the attachment; uninstall keeps user data.
- macOS: first start with Gatekeeper (right click -> Open); "Open with" in Finder for the same
  types; dock drop opens a file; visual check in Preview; scroll feel on trackpad; Pages
  conversion; Apple Mail share opens a compose window with the attachment; light/dark
  follows and switches.
- Linux: `./install.sh` on a clean user, entry in the menu and in "Open with" (file manager);
  result in Firefox and Okular; scroll feel; xdg-email share opens the default mail client;
  KDE Connect entry if installed.

### B. New automated tests (one per gap; skip the ones that already exist)

Expected gaps (check each before writing):

| Crit. | New test (file) | What it proves |
|---|---|---|
| 1 | test_acceptance_viewer.py | 120-page PDF: `MainWindow.open_pdf` returns within a generous budget (>= 30 s, measured with `time.perf_counter`, the measured value is written in the assertion message); jump to page 110 and a full scroll in 10 steps each render without error within a budget. Budgets are constants at the top, comments say "generous for CI runners". |
| 2 | test_acceptance_forms.py | Fill text, check box, choice via the app's form code; save through the normal save path; read back with PyMuPDF (`widget.field_value`); original file unchanged for Save As. |
| 3 | test_acceptance_overlay_roundtrip.py | PDF without form: Latin and Cyrillic text, date, check mark, two persons' signatures and initials placed at known rects; bake; read back text with `page.get_text("dict")` (position within 1 pt, font size equal) and images with `page.get_image_info()` (bbox within 1 pt of the placed rect). |
| 4 | test_acceptance_signatures.py | Typed Latin and Cyrillic and a scan-cut signature (`scan_factory`, paper becomes transparent) are added to `Library`, reopened with a fresh `Library()` (restart), baked: the saved PDF image has an alpha/soft mask and the pixels around the strokes are not opaque white (render the page, compare the corner of the signature bbox with the page background). |
| 5 | test_acceptance_pages.py | Page with /Rotate 90 and 270: a signature placed at a view point lands at the expected PDF position (inverse of the rotation, within 1 pt); rotate and delete pages, save, reopen: page count and rotation as expected. |
| 6 | test_acceptance_i18n.py | MainWindow with ru then en and light then dark switched live (no new window): every `tr` key used in `pdf_signer/` exists in both catalogues; no visible widget text (actions, menus, labels, buttons of the main window and the main dialogs) equals a raw key or is empty. Reuse the catalogue helpers of tests/test_i18n.py. |
| 7 | test_acceptance_date.py | Default insert gives `YYYY-MM-DD` for a fixed `date`; after the settings change, the new format is used; the date item text read back from the saved PDF. Inject the date through the existing clock seam (find it in the date code; do not add one if it exists). |
| 8 | test_acceptance_save.py | Save As: source bytes identical (hash) before/after; Save with `os.replace` forced to fail (monkeypatch): the original is byte-identical and no temp file remains; user message shown. Reuse test_save_failed_replace_ui where it already does this and only reference it. |
| 9 | none | Existing write/library/scan tests; just list them in acceptance.md. |
| 10 | test_acceptance_office.py | Uses real LibreOffice (CI sets `PDF_SIGNER_REQUIRE_LIBREOFFICE=1`; keep the existing skip rule when the variable is not set): Cyrillic .docx and .odt created in the test, opened, a text overlay added, saved to `<name>_signed.pdf`, Cyrillic text read back by PyMuPDF; source file hash unchanged; with converters absent (monkeypatch) the clear message appears. Reuse test_real_libreoffice helpers. |
| 11 | test_acceptance_install_linux.py | Linux only (`posix_only`, skip if `python3.14` is not on PATH): run `install.sh` with `HOME` and `XDG_DATA_HOME` in tmp_path, a timeout of 600 s; check `applications/pdf-signer.desktop` exists, `Exec` points to an existing executable launcher, `MimeType` contains pdf, docx, odt types, icon file exists; run `desktop-file-validate` when found; run the launcher with `--help` or the existing no-GUI flag if one exists (else skip that line). |
| 11 | extend tests/ci_installed.py and ci_smoke_built.py | macOS: after the copy from the dmg read `Info.plist` with `plistlib` and check `CFBundleDocumentTypes` lists pdf, docx, odt (same set as the Windows `SUFFIXES` minus doc/rtf only if the plist lacks them: compare with `packaging/` metadata, do not invent). Windows: the registry checks exist already; add a check that `Applications\pdf-signer.exe\shell\open\command` points at the installed exe, if the key exists. Both are called from the existing steps; no workflow change. |

Fixtures with Windows paths: no hard-coded `/` or `:`; use `Path`; no POSIX-only calls outside
`posix_only`. Test node ids <= 200 characters (parametrize ids short).

### C. Fixes found by the tests

Smallest change in `pdf_signer/`. Each fix gets a regression test (the acceptance test itself
is enough if it failed before) and one line in notes.md: file:line, what was wrong. The
developer may change code under `pdf_signer/` only for a bug the acceptance tests show; an
unclear case (a behaviour decision) stops with `needs_human`.

### D. Leftovers (all low; each separate, small)

1. `tests/test_library_private_group.py:60`: the `sys.platform == "win32"` skip in
   `_fake_accounts` runs after `_prepare_library`/chmod. Move the guard so nothing is set up on
   Windows: the test is already `@posix_only`, so delete the redundant skip and keep the
   deferred `grp`/`pwd` imports (import is safe because `posix_only` skips first). If pytest
   still evaluates the setup before the mark, put the check at the top of the test body
   (`pytest.importorskip("grp")`) before `_prepare_library`.
2. `pdf_signer/settings.py:17`: `_CHECKS` becomes `Mapping[str, Callable[[object], bool]]`
   wrapped in `types.MappingProxyType`. Test: item assignment on it raises `TypeError`
   (add to tests/test_settings.py). Values and lookups unchanged.
3. `pdf_signer/core/bake.py:32` `bake`: ~60 lines now. Move the "verify and decide" tail
   (`_verify_saved`, `verify_stream_text`, affected union, `_raise_if_affected`) into one private
   helper `_verified(out, data, ...)` in bake.py (or bake_audit.py if bake.py would pass 300
   lines), and the form/whiteout preparation into a helper returning a small dataclass. Target
   about 40 lines. Do it only if tests/test_bake_characterization.py, test_adversarial_bake.py,
   test_bake_save.py and all test_whiteout_* stay green with no test edits; otherwise revert
   this item and write why in notes.md. The order of operations must not change (security).
4. `docs/design/task-017.md`: trim to <= 200 lines (now more than 200): remove repeated
   rationale and long examples, keep Goal/Out of scope/Interfaces/Behaviour on failure/Tests.
   No change of decisions.
5. `pdf_signer/ui/page_links.py:41` and `:45`: docstrings are wrong. `tooltip` returns the
   escaped address, not a translated hint; `activate` opens http/https/mailto links directly
   (or blocks/reports failure) and does not ask for confirmation. Fix the wording only.
   (This is not under `docs`; the developer does it, the architect only names it.)
6. xdg-email share hook: tests/test_share_linux.py and test_share_e2e.py already cover the
   xdg-email route and the failing-exit case. Add only what is missing: a test that the hook
   is not used when the `MAILER` environment contains shell metacharacters or when
   `xdg-email` is not on PATH (pdf_signer/core/share/linux_mail.py:130-136). If both are
   already tested, say so in notes.md and add nothing.

## Interfaces

No public interface changes. New private helper(s) in bake (D3) and `MappingProxyType` (D2).
`tests/acceptance_helpers.py` exposes only small functions (build PDFs, read back items);
each with a type hint and a docstring, per docs/python-guidelines.md.

## Behaviour on failure

- A test that needs LibreOffice, install.sh or `python3.14` skips only when the tool is absent
  AND the matching `PDF_SIGNER_REQUIRE_*` variable is not set. CI sets it for LibreOffice;
  for `python3.14` the CI Linux runner has it (setup-python), so absence there must fail:
  skip only if `os.environ.get("CI") != "true"`.
- Timing tests assert a generous upper bound only and print the measured time. No lower bound,
  no sleep-based waits: use `qtbot.waitUntil` with timeouts.
- All tests use `tmp_path`, set `XDG_CONFIG_HOME`/`XDG_DATA_HOME`/`APPDATA`/`HOME` to tmp
  (as the other tests do), and never touch the real profile. Running twice gives the same
  result.
- If a leftover change (D3) breaks a characterization test, revert it.

## Tests

The tests in B are the main deliverable. Beyond them:
- Full suite and the gate (`pytest tests/test_code_quality.py`) green on Linux locally.
- `tests/test_file_size.py` stays green (files <= 300 lines).
- `tests/test_ci_workflow.py` stays green with the workflows unchanged.
- Add one test, `tests/test_acceptance_doc.py`: `docs/acceptance.md` has <= 200 lines, mentions
  criteria 1-11, and every `tests/...py` path and `::test_` name it mentions exists (parse the
  file; fail on a stale reference). Also checks the three "Live checklist" headings.

Check only the user can do: the live checklist at the end of docs/acceptance.md (Mac around
2026-12-07, Windows later). The architect hands the result to the user for acceptance after
CI and Package are green on all three systems.

## Risks

- The `install.sh` test runs `pip install` of the project (network, PySide6 download): can take
  minutes on CI. The 600 s timeout fits inside the CI "Full test suite" 20-minute step only
  if the rest stays fast. The developer measures it locally; if a run takes over 300 s, the
  developer stops with `needs_human` rather than adding a workflow step.
- Rendering and position checks differ between systems by sub-pixel/font effects: use 1 pt
  tolerance for geometry and compare text by content, fonts by size only.
- macOS CI has no real mail client or Gatekeeper; windows has no SmartScreen: they stay
  in the live checklist.
- Timing budgets too tight would flake; too loose prove nothing. Chosen as ~10x the local
  measurement, never under 30 s for open and 20 s for scroll.
- New tests can find real bugs; fixes may touch the save path, the highest-risk code.
  Any such fix runs all bake/whiteout tests.

## Ask first

- Any edit in `.github/workflows/`, a new runner, a new dependency, a pytest plugin.
- A change of the settings file, library database or saved PDF format.
- A change of user-visible behaviour (a bug whose correct behaviour is unclear).
- Dropping or changing a published test marker or a CI environment variable.

## Steps (one developer round)

1. Grep existing tests per criterion; fill a draft table (kept in notes.md).
2. Write `tests/acceptance_helpers.py` and the new tests of B in the order 3, 4, 5, 2, 7, 8, 6, 1,
   10, 11 (Linux install), run them locally, fix real bugs found (C).
3. Extend `tests/ci_installed.py` / `ci_smoke_built.py` for macOS and Windows (B, criterion 11);
   check the pure-Python parts locally with a fake plist and the existing `test_ci_*` tests.
4. Leftovers D1-D6 (D3 last, revert if unsafe).
5. Write `docs/acceptance.md` from the real test names, then `tests/test_acceptance_doc.py`.
6. Run the full suite and the gate locally; list results and every fix in notes.md.
