# Architect review, task-002 round 2

Read: bake.py, save.py, fsutil.py, save_actions.py usage, developer notes. I did not run the tests (no shell for this role); the developer's log claims 91 passed.

Findings:
- bake.py: whiteout over an image now fails the save with `save.retained_image` if the original image stream survives garbage collection. The failure happens before any target write, so edits and target bytes are kept. This is consistent with design (uncovered pixels kept, nothing leaked). ru/en strings added.
- fsutil/save: the temp file stays private until verified, then gets the target's mode. Output from an encrypted source (including permission-only) gets 0600. `fchmod` and `O_DIRECTORY` are guarded with hasattr, so this follows the cross-platform rule. Small deviation from the architecture's mode inheritance, justified (a decrypted copy must not become world-readable); keep.
- The skipped test in test_password_pdf.py is `skipif(os.name != "posix")` for mode bits only. It is legitimate.
- Nothing out of scope was touched.

Still for the user: live KDE/Wayland check with the CV (thumbnails, editing, saving).
