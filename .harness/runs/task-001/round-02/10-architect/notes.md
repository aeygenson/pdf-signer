# Architect final review, task-001 round 2

**Verdict: approved, handed to you (human) for the live check.** The design asks for a check only you can do, and you have not accepted this result yet.

## Checked
- Read docs/design/task-001.md, the tester's and security's round 2 notes, and install.sh.
- The round 2 fix matches the approved decision. Every Python call in install.sh runs isolated (`-I`), including the launcher, so a planted same-name module in the working directory is not imported. uninstall.sh has no Python calls.
- The earlier rounds' findings (tester, security) are covered by the architecture and design. Nothing from Out of scope or Ask first was added.
- I did not run anything myself. I rely on the tester's and security's logs:
  - 29 headless tests pass.
  - The 120-page PDF and the rotated-page PDF open and search finds text.
  - install and uninstall in a temporary HOME leave nothing behind.
- Not run by anyone: native Wayland/KDE, the interactive uninstall prompt, `pip-audit` (not installed).

## Please check (about 5 minutes)
1. Run `./install.sh` and start Pdf Signer from the menu or `pdf-signer file.pdf` on your Wayland/KDE desktop.
2. Open a real PDF (menu, drag and drop, "Open with"). Scroll, use the thumbnails, search with Ctrl+F, and check the recent files list.
3. Zoom with Ctrl+wheel and with +/-, fit width and fit page. Text should stay sharp on a HiDPI screen.
4. In Settings, switch Russian/English and light/dark/system without a restart. Try the dark pages option.
5. Run `./uninstall.sh` and confirm it asks before removing the signature library.
