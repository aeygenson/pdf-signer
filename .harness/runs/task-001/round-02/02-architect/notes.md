# Architect review, task-001 round 2

Verdict: approved.

Read: install.sh, pdf_signer/__main__.py, docs/architecture.md (install section), security round 1 notes.

- Security High: the launcher is now `exec <venv python> -I -m pdf_signer "$@"` (install.sh:29). `-I` drops the working directory from sys.path, so a same-name package in the cwd is not imported. Resolved.
- Security Low: pip runs with `PIP_NO_CACHE_DIR=1` (install.sh:25), which also covers the build-dependency installer. Uninstall will no longer leave `~/.cache`. Resolved.
- architecture.md describes both changes. The `__main__.py` skip signal is a false alarm: it only calls `main()`.
- The diff touched only install.sh and architecture.md. Nothing from Out of scope or Ask first was done.

Not run: I did not run the tests or the install and uninstall scripts. This was a code and design review only. I did not re-verify the developer's claim that both regressions were checked. The tester should re-run install and uninstall in a temporary HOME, and confirm the launcher works from a directory containing a same-name package.
