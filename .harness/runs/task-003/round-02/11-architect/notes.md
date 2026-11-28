# Architect review, task-003 round 2 (after developer)

Read: `fsutil.py`, `scan_source.py`, the `store.py` and `settings.py` call sites, and the strings in ru and en.

- **Storage ancestor traversal:** `ensure_safe_parent` walks every ancestor with `lstat`. It rejects symlinks, reparse points, foreign owners and group/world-writable directories, with an exception for sticky system directories such as /tmp. `ensure_private_dir` and `open_private_file` use `O_NOFOLLOW` and `O_NONBLOCK`, with a regular-file check, an ownership check, an `st_nlink == 1` check and mode enforcement. `store.py` and `settings.py` both call them, and `read_private_bytes` is bounded.
- **Scan input bound:** `_check_input_size` runs before decoding and enforces a 64 MiB file limit and a regular-file check. There is also an 80 Mpx pixel limit for Qt and for HEIF/AVIF. The AVIF read is a bounded snapshot. The new `scan.too_large` string is in ru and en.
- Nothing was found that changes behaviour or an interface, and no out-of-scope changes.

Not run: I have no shell this step, so I did not run the tests. The developer's 221 passing is not verified by me. The tester should run the full suite.
