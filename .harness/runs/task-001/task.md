PDF Signer, task 1 of 5: architecture, project skeleton and the PDF viewer (docs/design.md section 10, item 1).

Source of truth: docs/design.md (in Russian, v0.2, approved by the user). Read all of it first: later tasks build on what this task sets up.

What the application is: a local Linux desktop app (Ubuntu 26.04, Wayland, KDE Plasma) to read and fill PDF files and place the signatures and initials of two people (the user and his wife) from a saved library. Stack decided by the user: Python 3.14 + PySide6 (Qt 6) + PyMuPDF. No network access at runtime.

Architect:
1. Write docs/architecture.md: module layout (for example `pdf_signer/` package: app, viewer, document model, overlay items, save/bake, form fields, signature library, settings, i18n, themes), how page coordinates map between screen and PDF points (including rotated pages), how overlay items are kept until saving and then baked into the page, how saving is atomic, where data lives (design section 5), how translations and themes work, and how tests run headless (QT_QPA_PLATFORM=offscreen). Plan the five tasks of design section 10 so that each later task only adds modules and does not redo this one.
2. Pin dependency versions (pyproject.toml) and record their licences (PyMuPDF AGPL, PySide6 LGPL, fonts SIL OFL).

Developer, in this task only:
- Project skeleton: pyproject.toml, `pdf_signer` package, `python -m pdf_signer [file.pdf]` entry point.
- Viewer (design 3.1): open via menu, drag and drop, and a command-line argument; continuous page strip; thumbnails panel; zoom (+/-, fit width, fit page, Ctrl+wheel); text search Ctrl+F with highlights; recent files. Pages render lazily so a 100+ page PDF scrolls smoothly; renders stay sharp after zoom changes and on HiDPI.
- Interface language Russian and English from the start (design 3.7): every user-visible string goes through the translation layer; switch in a settings dialog without restart; first run follows the system locale.
- Themes (design 3.7): light, dark and "follow system", switch without restart; optional on-screen-only dark page mode that never affects saved files.
- Settings file ~/.config/pdf-signer/settings.json (design section 5).
- install.sh and uninstall.sh without sudo (design section 6): venv in ~/.local/share/pdf-signer/venv, launcher ~/.local/bin/pdf-signer, .desktop file with MimeType=application/pdf and an icon. uninstall.sh never deletes the signature library without asking.
- Toolbar buttons for later tools (text, date, signature, ...) are NOT part of this task; leave space in the layout but add no non-working buttons.

Out of scope for this task: overlay items, saving, forms, signature library, page rotate/delete (tasks 2-4).

Acceptance for this task:
- Automated tests (pytest, headless) for: opening a PDF, page count and page geometry incl. a rotated page, the coordinate mapping, text search results, settings load/save with a broken or missing file, every translation key present in both ru and en, theme switching.
- The app starts, opens a generated 120-page PDF and a PDF with a rotated page, and search finds text; record how this was checked.
- install.sh then uninstall.sh run in a temporary HOME and leave no files behind except what design section 6 keeps.
- Report test commands and their real output; do not claim checks that were not run.
