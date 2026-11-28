# Task 002 security review, round 1

Verdict **rejected**. Two reproducible disclosures go to the developer. This is the first security review of this task.

## Findings

- **High** — `pdf_signer/core/bake.py:55`. Whiteout can leave covered pixels in the output. I generated a two-page PDF with a single 100×100 image object. Page 1 displayed the whole image. Page 2 reused the object with its dark half off-page. I applied Whiteout over the dark half on page 1 and ran the normal bake and Save As functions. After reopening, the darkest rendered pixels were 255 and 254 on the two pages, but decoding the saved image objects recovered the original bitmap byte for byte. In the single-use control, the original bitmap was absent. A recipient of a seemingly redacted PDF can recover the covered scan data. This is new in task 2. Remove the covered pixels from every retained copy that would expose them through the saved file, or fail closed for surfaces the save pipeline cannot safely redact. Verify the image objects in a regression test as well as the rendered pages.
- **High** — `pdf_signer/core/fsutil.py:23`. The writer copies the existing destination mode onto the temporary file before writing or verifying it. With a generated AES-256 source at `0644`, a simulated verification failure observed an unencrypted, readable `0644` temporary PDF containing the private fixture marker. The encrypted original stayed byte-identical and the temp was cleaned up, but in a directory other accounts can traverse, a reader can copy the plaintext during the attempt. A successful overwrite also produced an unencrypted `0644` output. Mode inheritance predates the task, but task 2 newly uses it for decrypted documents. Keep the staging file private throughout write and verification, and give decrypted output restrictive permissions by default, including overwrites of existing files.

## Checked

- Compared the project diff with `29847e8`, reviewed the design and risk list, and checked the human decisions and earlier handoffs for this task. The human live thumbnail approval is recorded in round 1, step 04.
- Reviewed the boundaries from CLI, file picker, recent files and drops into the PDF parser, link activation, password dialog and retry, settings and date inputs, overlay baking, and output paths. The password uses a masked field and is passed to authentication without an application persistence or logging path. The existing link scheme checks remain in place. Save As checks resolved paths and existing file aliases. The task adds no dependency pin, lockfile change, or analyzer suppression. The bundled font and licence are included in the wheel.
- Changed only the two harness inbox files. Generated probes and the wheel build used temporary directories.

## Commands and results

- `QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 /home/alex/code/pdf-signer/.venv/bin/python -m pytest -q -p no:cacheprovider` → **85 passed in 7.10s**.
- Built from a temporary `git archive HEAD` source copy with `/home/alex/code/pdf-signer/.venv/bin/python` and `setuptools.build_meta.build_wheel("dist")`. A ZIP content check printed `Verified pdf_signer-0.1.0-py3-none-any.whl` after checking the font and licence.
- Ran generated-PDF scripts via `PYTHONDONTWRITEBYTECODE=1 /home/alex/code/pdf-signer/.venv/bin/python -`. The redaction probe printed `original image recovered: True` for the shared image. The failed-save probe printed `temp mode: 0o644 needs_pass: False marker visible: True` and `save failed: save.verify original unchanged: True temp cleaned: True`.
- `git diff --check 29847e8 -- pdf_signer tests docs THIRD_PARTY.md` flagged trailing spaces on two lines of the bundled licence.

## Checks pending

- `pip-audit` was unavailable on PATH and in the project virtual environment. No ecosystem vulnerability scan ran.
- This review ran offscreen. It did not repeat the earlier KDE/Wayland thumbnail approval or run the remaining live CV editing and saving checks.
