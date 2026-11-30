PDF Signer, task 15 (plan item 10b): installers for Windows and macOS, file associations, builds in CI.

Why: items 10a-1...10a-5 are merged (tasks 10-14): the app runs from source on Linux, Windows (x64) and macOS (Apple Silicon only), with CI on ubuntu-24.04, windows-2025 and macos-15 (arm). Users on Windows and the Mac need an app they can install and open PDFs with by double-click, without installing Python.

Source of truth: docs/design.md (item 10b in the plan, 3.8 "accepts the Qt file-open event; file association planned in 10b", the "installer sets up Python/venv" note in the stack table), docs/architecture.md (row "10b installers": packaging/windows/, packaging/macos/, file association, build in CI; data paths table), docs/design/task-010.md (out-of-scope list naming 10b), docs/python-guidelines.md, docs/run-from-source.md.

## User decisions (2026-11-30)
- Unsigned for now: no Apple Developer account, no Windows code-signing certificate. No notarization. The design must keep signing easy to add later (one clearly marked step that is skipped when no identity/certificate secret is configured) and must document the first-launch steps for an unsigned app: macOS right-click -> Open (or System Settings -> Privacy & Security -> Open Anyway); Windows SmartScreen "More info -> Run anyway".
- macOS: Apple Silicon only (arm64). Windows: x64.
- LibreOffice, Word and Pages stay external apps found at run time; they are NOT bundled.

## Scope
1. A self-contained Windows build (no system Python needed) and an installer (.exe) that installs per user without admin rights, adds a Start-menu entry and an uninstaller, and registers the app for .pdf (and the documents it opens: .docx, .doc, .odt, .rtf) as an "Open with" choice. It must NOT take over the user's default PDF app.
2. A self-contained macOS .app (arm64) in a .dmg, with the icon, the bundle's document types for the same files (role Editor/Viewer as the architect decides, never claiming to be the default) and the Qt file-open event already handled by the app.
3. CI: build both on the existing runners for pull requests and main, upload them as artifacts, and smoke-test the built app (launch the built executable/bundle offscreen or headless, open a sample PDF, exit cleanly; take a screenshot of the window from the built app). Keep only first-party actions pinned by SHA, as now.
4. docs/run-from-source.md (or a new docs/install.md): how to install from the CI artifact, the unsigned first-launch steps, how to uninstall, where the user data lives.

## Decisions for the architect (write them in docs/design/task-015.md)
- The packaging tool(s) (for example PyInstaller, Briefcase, Nuitka; Inno Setup / WiX / NSIS for the Windows installer). Any new tool or dependency must be build-only, pinned, with a compatible licence for an AGPL-3.0 app (state the licence), and the orchestrator will ask the user before the developer starts. Prefer the fewest new tools.
- Python 3.14 support of the chosen tool, verified (versions and dates), and the size of the result.
- How the app finds its resources and icons when frozen; that the data/config paths from task 10 do not change between source and installed runs.
- What GitHub runners can prove vs what stays for the user's live checks (double-click a PDF in Finder/Explorer, "Open with", Gatekeeper and SmartScreen prompts, uninstall). The user expects a Mac around 2026-12-07; Windows later.
- Linux: out of scope unless the architect finds that the current Linux setup must change; say so explicitly.

## Orchestrator constraints
- The architect writes only a short task design (docs/design/task-015.md); the orchestrator approves it, or asks the user if it adds a tool/dependency.
- ONE developer round for all the work; remaining rounds are for fixes from real CI, which the orchestrator runs by pushing the task branch.
- No signing keys, certificates or secrets in the repo or logs. No publishing releases, no tags, no uploads outside CI artifacts.

## Rules
- App behaviour on all systems must not change. Files <= 300 lines, strings ru and en, gate clean.
- User rule: whiteout is a visual cover, not redaction. Rare races caused by the user's own action are documented as residual risks.

## Acceptance
- Tests for the new packaging code/config (for example the document types and associations, the "not default" rule, the signing step skipped without secrets); full suite and gate green locally on Linux; CI green on linux, windows and macos-arm, including the build and the smoke test of the built app on Windows and macOS.
- CI artifacts: the Windows installer .exe and the macOS .dmg, plus screenshots of the window from the built apps.
