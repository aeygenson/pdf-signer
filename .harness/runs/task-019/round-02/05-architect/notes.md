# task-019 round 2: architect (design revised)

Design: `docs/design/task-019.md` (247 lines, <= 250). I read only the design and `ui/render_queue.py`; no code was run or changed.

Changes for the orchestrator's answers:
1. **Threading.** Every PyMuPDF call (bake, open of the snapshot, text/table/image extraction, mark rendering) is now on the GUI thread. The new `ExportStepper` (`ui/export_stepper.py`, single-shot `QTimer`, as `RenderQueue`) does one page per tick. `Extractor.step()` is in `core/export/extract.py`. Cancel and the 60 s limit are checked between ticks and steps. A determinate `QProgressDialog` is shown. No second process.
2. **Worker.** Only `build_export` (pure Python: docx, xlsx, odt, ods from the frozen neutral model) and `atomic_write_bytes` run on a worker (`ExportWriteWorker`). No PyMuPDF objects cross threads.
3. **Residual risk.** One uninterruptible MuPDF call (`find_tables`, `bake`) blocks the GUI while it runs. This is documented under Failure and Risks.
4. **Tests.** Test 6 asserts `Extractor.step` runs on the main thread and `build_export` on a worker. "Ask first" now forbids moving PyMuPDF off the GUI thread.
5. **Linux packaging.** Package covers windows and macos-arm only; no Linux Package job (stated in the design header).

Everything else (libraries, decisions on whiteout, added items, limits) is unchanged.

For approval: the orchestrator approves the design; then one developer round.
