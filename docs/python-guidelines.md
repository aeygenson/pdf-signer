# Python guidelines (PDF Signer)

Short, checkable rules for all Python in `pdf_signer/` and `tests/`. Target: CPython 3.14.
Goal (design.md 8a, 10 item 4): small, readable, conventional, typed, checked by tools.

Sources checked 2026-11-28 against the live pages; Azure rules cited by their rule IDs.

## Sources

| Tag | Source |
|---|---|
| PEP8 | https://peps.python.org/pep-0008/ |
| PEP257 | https://peps.python.org/pep-0257/ |
| PEP484 | https://peps.python.org/pep-0484/ and https://docs.python.org/3.14/library/typing.html (typing docs) |
| AZ | Azure SDK for Python guidelines: https://azure.github.io/azure-sdk/python_design.html and https://azure.github.io/azure-sdk/python_implementation.html (general rules only) |
| MS | Microsoft Engineering Playbook, Python code review recipe: https://microsoft.github.io/code-with-engineering-playbook/code-reviews/recipes/python/ |
| GG | Google Python Style Guide: https://google.github.io/styleguide/pyguide.html |
| PRJ | This project ([design, sections 8a and 10](design.md), [architecture, section 11](architecture.md), task decisions) |

## Where sources disagree (decisions)

| Topic | Choice | Why |
|---|---|---|
| Line length | 88 (ruff format default). PEP8 says 79, GG §3.2 says 80, Black 88 | A formatter decides; fewer wrapped lines in Qt code; one number, no debate. |
| Formatter | `ruff format` (Black style); MS recommends a formatter, GG has its own style | Automatic, deterministic, same tool as the linter. |
| Docstring style | PEP257 shape, Google sections (`Args:`, `Returns:`, `Raises:`) as in GG | PEP257 leaves section format open and AZ examples use reST fields. Google sections are readable and Ruff supports them (`convention = "google"`). |
| Imports | `from module import name` allowed, sorted by isort rules. GG §2.2 favors module imports, with exemptions such as `typing` and `collections.abc` | PEP8 allows both; modules-only makes Qt code very verbose. |
| Quotes | Double quotes (formatter default). PEP8 has no preference | Formatter decides. |
| Type hints | Annotate every function (GG and AZ: public API; MS: run a type checker). We go further: also private ones and tests | `mypy --strict` is simpler than "public only" and catches more. |
| Typing syntax | Built-in generics and `X \| None`, no `typing.List/Optional` | Python 3.14 supports PEP 585/604 syntax directly. AZ `python-codestyle-union-optional` prefers `Optional` and `Union` for older Python versions. |
| Logging format | `logger.info("x %s", v)` lazy `%` args (GG, stdlib docs), not f-strings | Avoids building strings when disabled; ruff `G`. |
| Exceptions | Built-ins for bad arguments (AZ), project exceptions only for domain errors | Callers can catch narrowly. |
| Public exports | Reserve `__all__` for package re-exports. AZ `python-codestyle-public-api` uses it for all public names. | Module naming already marks private names. |
| Static methods | Allow them when the operation belongs to the class and needs neither class nor instance state. AZ `python-codestyle-static-methods` bans them. | Preserve clear associations and existing callable interfaces. |
| Lint and format tools | Use Ruff in place of MS's Flake8, Pylint, Black and Bandit recommendations. | Ruff implements relevant E/W/F/N/D/PL/S checks and formats code in the same tool. |
| Type checker | Use strict mypy in place of MS's Pyright. | Azure `python-tooling-mypy` recommends mypy. |

## Which rules are enforced by tools

- Enforced automatically (ruff, mypy, run by `tests/test_code_quality.py`): groups NAME, STYLE,
  IMP, DOC (shape only), TYPE, DEF, ERR (bare/blind except, raise from), LOG (format, print),
  SEC (bandit subset), and the size limit (`tests/test_file_size.py`).
- Enforced by a project test: PY-PRJ-1 (size), PY-PRJ-3 (i18n key parity, existing
  `tests/test_i18n.py`).
- **Review only** (no tool can decide): PY-NAME-5, PY-DEF-4, PY-DOC-4, PY-ERR-6, PY-ERR-7,
  PY-LOG-3, PY-LOG-4, PY-PRJ-2, PY-PRJ-4, PY-PRJ-5, PY-PRJ-6, PY-DES-*. Reviewers (architect,
  security) check these and name the rule ID in an issue.

"Check" column: a ruff code means the rule set is on in `[tool.ruff.lint] select`; `mypy` means
`strict = true`; `test` names the test; `review` means a human decides.

## NAME: naming

| ID | Rule | Reason | Source | Check |
|---|---|---|---|---|
| PY-NAME-1 | Modules and packages: `lower_snake_case`, short, no dashes. | Importable, conventional. | [PEP 8][pep8], [Google][google] | ruff N999 |
| PY-NAME-2 | Functions, methods, variables, arguments: `snake_case`. Classes: `PascalCase`. Constants: `UPPER_SNAKE_CASE` at module level. | One look tells what a name is. | [PEP 8][pep8], [Google][google] | ruff N801, N802, N803, N806, N816 |
| PY-NAME-3 | Exceptions end with `Error` and derive from `Exception` (never `BaseException`). | Standard convention. | [PEP 8][pep8], [Azure][azure-design] | ruff N818 |
| PY-NAME-4 | Do not shadow built-ins (`id`, `type`, `input`, `format`, `file`, `dict`, `list`). | Silent bugs, confusing code. | [Google][google] | ruff A001, A002, A003 |
| PY-NAME-5 | Names say what a thing is or does; no one-letter names except loop indices, `x`/`y`/`w`/`h` in geometry, `e` in a short `except`; no abbreviations a stranger cannot read. | Readability is the goal of the whole document. | [PEP 8][pep8], [Google][google] | review |
| PY-NAME-6 | A leading underscore marks non-public names; Qt overrides keep Qt's camelCase (`paintEvent`) and carry `# noqa: N802  # PY-NAME-6: Qt override`. | Qt API is fixed. | [PEP 8][pep8] | ruff N802 |

## STYLE: layout and formatting

| ID | Rule | Reason | Source | Check |
|---|---|---|---|---|
| PY-STYLE-1 | Code is formatted by `ruff format`; nobody formats by hand. Line length 88. | No style debates in review. | [Microsoft][microsoft], [PEP 8][pep8] | `ruff format --check` |
| PY-STYLE-2 | Indent 4 spaces, no tabs, no trailing whitespace, file ends with one newline. | PEP8 basics. | [PEP 8][pep8] | ruff W, E1 (formatter) |
| PY-STYLE-3 | No unused imports, variables or arguments; no wildcard imports. | Dead code hides bugs. | [PEP 8][pep8], [Google][google] | ruff F401, F841, F403, ARG |
| PY-STYLE-4 | Compare to `None` with `is`; test emptiness by truthiness; no `== True`. | Correct semantics. | [PEP 8][pep8], [Google][google] | ruff E711, E712, SIM |
| PY-STYLE-5 | No commented-out code. | Git has history. | [Microsoft][microsoft] | ruff ERA001 |
| PY-STYLE-6 | Comments explain why, not what; keep them current. Block comments are full sentences. | Noise comments rot. | [PEP 8][pep8], [Google][google] | review (see PY-DOC-4) |
| PY-STYLE-7 | Use f-strings for text building; no `%` or `.format()` except in logging calls. | Readable, fast. | [Google][google], [PEP 8][pep8] | ruff UP031, UP032 |
| PY-STYLE-8 | Use `pathlib.Path`, not string path joins or `os.path`. | Cross-platform (also PY-PRJ-2). | [project rules][project] | ruff PTH |
| PY-STYLE-9 | Use `with` for files, locks and temporary resources. | No leaks. | [Google][google] | ruff SIM115 |

## IMP: imports

| ID | Rule | Reason | Source | Check |
|---|---|---|---|---|
| PY-IMP-1 | Imports at the top, one per line, grouped: standard library, third party, project; sorted. | Predictable. | [PEP 8][pep8], [Google][google] | ruff I001, E402 |
| PY-IMP-2 | Absolute imports (`from pdf_signer.core import x`); relative only inside one package if shorter. | No ambiguity. | [PEP 8][pep8], [Google][google] | ruff TID252 (ban relative-parent) |
| PY-IMP-3 | Omit `from __future__ import annotations` on 3.14, where annotations are deferred by default. | Keeps module headers small. | [PEP 749](https://peps.python.org/pep-0749/) | review |
| PY-IMP-4 | No import cycles; `core/` does not import `ui/`. | Core is testable without Qt. | [Google][google], [project rules][project] | review |
| PY-IMP-5 | Heavy or optional imports inside a function only with a reason in a comment. | Startup time, clear dependencies. | [Google][google] | ruff PLC0415 |

## DOC: docstrings and comments

| ID | Rule | Reason | Source | Check |
|---|---|---|---|---|
| PY-DOC-1 | Every module, public class and public function has a docstring: `"""One-line summary ending with a period."""`. | Reader knows the purpose without reading the body. | [PEP 257][pep257], [Google][google] | ruff D100, D101, D102, D103, D104, D200, D400/D415 |
| PY-DOC-2 | Summary line in the imperative ("Return the path"), one blank line, then details. Triple double quotes. | Convention. | [PEP 257][pep257] | ruff D205, D300, D401, D403 |
| PY-DOC-3 | Google sections `Args:` / `Returns:` / `Raises:` only where the name and type hints do not already say it; never repeat types in them. | Types live in hints (PY-TYPE-1). | [Google][google] | ruff D417 (convention google) |
| PY-DOC-4 | A docstring or comment states a non-obvious fact: units (pt vs px), coordinate space (page vs view), ownership, thread. | These are the real bug sources here. | [Google][google], [project rules][project] | review |
| PY-DOC-5 | Tests: a docstring is not required (`D` is off in `tests/`), but the test name states the behaviour. | Keep tests light. | [project rules][project] | per-file-ignores |
| PY-DOC-6 | `TODO` needs an owner or task id: `# TODO(task-9): ...`. | Findable. | [Google][google] §3.12 | ruff TD, FIX |

## TYPE: type hints

| ID | Rule | Reason | Source | Check |
|---|---|---|---|---|
| PY-TYPE-1 | All function arguments and return values are annotated (including `-> None`), also in tests. | Strict typing catches whole classes of bugs. | [PEP 484][pep484], [Google][google], [Azure][azure-design] `python-codestyle-pep484` | ruff ANN; mypy `disallow_untyped_defs` |
| PY-TYPE-2 | Use built-in generics and `X \| None`; do not import `List`, `Dict`, `Optional`, `Union`. | Modern syntax on 3.14. | [typing docs][typing], [Azure][azure-design] `python-codestyle-use-builtin-generics` | ruff UP006, UP007, UP045 |
| PY-TYPE-3 | `Any` only at a boundary where the library has no types; narrow it at once. | `Any` switches the checker off. | [PEP 484][pep484], [Microsoft][microsoft] | mypy `disallow_any_explicit` off, `warn_return_any` on; ruff ANN401 |
| PY-TYPE-4 | No `# type: ignore` without an error code and a reason on the same line: `# type: ignore[arg-type]  # PY-TYPE-4: PyMuPDF stub is wrong`. | Suppressions stay auditable. | [Microsoft][microsoft] | mypy `enable_error_code = ignore-without-code`; `warn_unused_ignores` |
| PY-TYPE-5 | Run strict mypy. Allow calls to untyped PyMuPDF and pytest-qt's untyped input-event wrappers with `untyped_calls_exclude`. Document other dependency stub exceptions at the affected call site. | Check annotated dependency calls and keep local code strict. | [Microsoft][microsoft], [Azure][azure-implementation] `python-tooling-mypy` | mypy |
| PY-TYPE-6 | Use `dataclass(frozen=True, slots=True)` or `NamedTuple` for plain records; `Protocol` instead of loose duck typing; `Final` for constants that must not change. | Clear, immutable data. | [Google][google], [PEP 484][pep484] | mypy; review |
| PY-TYPE-7 | Use `collections.abc` types for parameters (`Sequence`, `Iterable`, `Mapping`), concrete types for returns. | Flexible inputs, precise outputs. | [Google][google], [Azure][azure-design] | review |

## DEF: functions, classes, defaults

| ID | Rule | Reason | Source | Check |
|---|---|---|---|---|
| PY-DEF-1 | No mutable default arguments (`[]`, `{}`, `set()`); use `None` and create inside, or `field(default_factory=...)`. | Shared state between calls. | [Google][google] §2.12, [PEP 8][pep8] | ruff B006, B008 |
| PY-DEF-2 | A function does one thing, about 40 lines at most, at most 5 positional parameters; more parameters become a dataclass or keyword-only (`*`). | Short functions are the project rule. | [Google][google], [project rules][project], [Azure][azure-design] `python-codestyle-long-args`, `python-codestyle-optional-args` | ruff PLR0913 (max-args 6), PLR0915 (max-statements 50), C901 (complexity 12) |
| PY-DEF-3 | New Boolean flags are keyword-only. Preserve existing public signatures that accept positional flags with a same-line rule-ID suppression and reason. Pass flags by keyword where the interface allows. | Named arguments make the flag's purpose clear and existing callers keep working. | [Azure][azure-design] `python-codestyle-optional-args`, `python-client-optional-arguments-keyword-only`; [Google][google]; [project rules][project] | ruff FBT001, FBT002, FBT003 |
| PY-DEF-4 | Keep `__init__` simple: no I/O, no heavy work. Use an explicit loading function or constructor for new code. Legacy exception: `Library()` loads and recovers storage eagerly. | Testability. The legacy constructor guarantees loading and recovery before it returns. | [Google][google]; [project rules][project] | review; existing library load and recovery tests |
| PY-DEF-5 | No lambdas longer than one expression; no assigned lambdas. | Named functions read better and show in tracebacks. | [Google][google], [PEP 8][pep8] | ruff E731 |
| PY-DEF-6 | `return` consistently: either every path returns a value or none; no `else` after `return`/`raise`. | Simple flow. | [Google][google] | ruff RET |
| PY-DEF-7 | No global mutable state except the translator and settings instance passed explicitly (architecture.md 11). | Predictable, testable. | [Google][google] §2.5, [project rules][project] | ruff PLW0603 (global statement) |
| PY-DEF-8 | Use comprehensions and built-ins where they are clearer; no more than one nested level. | Readability. | [Google][google], [PEP 8][pep8] | ruff C4, SIM, PERF |
| PY-DEF-9 | Properties only for cheap, side-effect-free access. | Surprise-free API. | [Google][google] §2.13 | review |

## ERR: errors and exceptions

| ID | Rule | Reason | Source | Check |
|---|---|---|---|---|
| PY-ERR-1 | No bare `except:`. | Hides `KeyboardInterrupt` and bugs. | [PEP 8][pep8], [Google][google] | ruff E722 |
| PY-ERR-2 | Catch `Exception` only at a UI or worker boundary that logs with `logger.exception` and informs the user, or to clean up and immediately re-raise with bare `raise`. Mark broad handlers on the same line with this rule ID and a reason, using `noqa: BLE001` when Ruff flags the handler. | Cleanup preserves resources and callers still see the original failure. | [Google][google], [Azure][azure-design], [project rules][project] | ruff BLE001 and review |
| PY-ERR-3 | Never swallow silently: no `except X: pass`; at least log at `debug`, or return a defined fallback and say why in a comment. `contextlib.suppress` only for one named, harmless exception. | Silent failures are the worst bugs. | [Google][google], [Azure][azure-design], [project rules][project] | ruff S110, S112, SIM105 |
| PY-ERR-4 | Raise built-ins (`ValueError`, `TypeError`, `FileNotFoundError`, `OSError`) for bad input. For domain failures, use the relevant existing project exception hierarchy. | Callers can catch narrowly without changing which operations share a handler. | [Azure][azure-design] `python-params-client-validation`, `python-errors-use-standard-exceptions`; [Google][google] §2.4 | ruff TRY004; review |
| PY-ERR-5 | Re-raise with `raise NewError(...) from err` (or `from None` on purpose); keep the traceback. | Root cause stays visible. | [Azure][azure-design] `python-errors-use-chaining`, [Google][google] §2.4 | ruff B904 |
| PY-ERR-6 | Error messages say what failed and what to do, with no secrets and no document contents; user-facing text goes through `tr()`. | Safe and helpful. | [Azure][azure-design], [project rules][project] | review |
| PY-ERR-7 | Write atomically (temporary file then replace). A pre-commit failure leaves the original untouched. Post-commit cleanup errors occur after the replacement is visible. Legacy exception: `atomic_write_bytes()` still propagates a directory-close error after commit. | Preserve file contents on pre-commit failure and distinguish cleanup from the commit itself. | [project rules][project] (design.md 9 item 8; task decision) | review; existing bake/save tests |
| PY-ERR-8 | Keep `try` blocks small: only the line that can raise; success code goes in `else`. | Do not catch unrelated errors. | [Google][google] | ruff TRY300, TRY301 |
| PY-ERR-9 | `assert` is for tests and invariants only, never for validating input or security checks. | Removed under `-O`. | [Google][google] §2.4 | ruff S101 (off in `tests/`) |

## LOG: logging

| ID | Rule | Reason | Source | Check |
|---|---|---|---|---|
| PY-LOG-1 | Use a module-named logger. Preserve the established logger name when moving code. Use stdout only for a probe's documented output, such as JSON read by a test. | Keep log filtering stable and machine-readable output separate. | [Azure][azure-implementation] `python-logging-usage`, `python-logging-nameed-logger`; [Google][google] §3.10.1 | ruff T201, T203, LOG |
| PY-LOG-2 | Lazy arguments: `logger.warning("failed: %s", err)`; no f-strings or `.format()` in log calls. | No wasted work. | [Google][google] §3.10.1 | ruff G001, G002, G004 |
| PY-LOG-3 | Never log signature images, image bytes, document text, passwords, or full library paths. Log a file name or an id at most. | Privacy (architecture.md 11, design.md). | [project rules][project]; stricter than [Azure][azure-implementation] `python-logging-sensitive-info`, which permits sensitive data at DEBUG | review; security test on log output |
| PY-LOG-4 | Levels: `debug` for flow details, `info` for user actions, `warning` for a recovered problem, `error`/`exception` for a failure the user sees. Do not log and re-raise the same error at several layers. | Useful logs, no duplicates. | [Azure][azure-implementation] | review |
| PY-LOG-5 | The library never calls `logging.basicConfig`; only `app.py` configures handlers. | Applications configure, modules emit. | [Azure][azure-implementation], [Google][google] | ruff LOG015 / review |

## SEC: safety of code

| ID | Rule | Reason | Source | Check |
|---|---|---|---|---|
| PY-SEC-1 | No `eval`, `exec`, `pickle` on files, `shell=True`, `os.system`. | Code injection. | [Google][google], [Azure][azure-design] | ruff S102, S301, S602, S605 |
| PY-SEC-2 | Subprocess with a list of arguments and a timeout; paths are passed as arguments, never built into a command string. | No injection, no hang. | [Google][google] | ruff S603, S607, PLW1510 |
| PY-SEC-3 | Temporary files through `tempfile` (`NamedTemporaryFile`, `TemporaryDirectory`), not fixed names in `/tmp`. | Races. | [Google][google] | ruff S108 |
| PY-SEC-4 | Secrets (passwords) are not stored in module globals, logs or exception text. | Leaks. | [Azure][azure-implementation], [project rules][project] | review (see PY-LOG-3) |

## PRJ: project rules (in force before this task)

| ID | Rule | Reason | Source | Check |
|---|---|---|---|---|
| PY-PRJ-1 | No `.py` file in `pdf_signer/` or `tests/` over 300 lines; split by responsibility, never raise the limit. | design.md 8a, architecture.md 11. | [project rules][project] | test `tests/test_file_size.py` |
| PY-PRJ-2 | No Linux-only code outside `paths.py`, `core/platform.py`, `core/share/` and `packaging/`: no `~/.config` strings, no string path joins, no shell commands, no POSIX-only call without a fallback. | Windows/macOS in task 8. | [project rules][project] | ruff PTH, S605; review |
| PY-PRJ-3 | Every UI string goes through `tr()`, with the key in both `strings/ru.py` and `strings/en.py`. Preserve intentional Cyrillic and typography in translation tables. | Full ru/en interface. | [project rules][project] | test `tests/test_i18n.py`; review for literals and translation characters (`RUF001` exempt in translation tables) |
| PY-PRJ-4 | Embed signatures in PDFs the user saves. Keep standalone signature image files inside the library and never log signature images or full library paths. | Keep signing functional and protect private library data. | [project rules][project] | review |
| PY-PRJ-5 | No unwrap-like shortcuts: no unchecked `[0]`, `next(it)`, `dict[key]` on outside data where a missing value is possible; check, or catch the specific error (see PY-ERR-2, PY-ERR-3). | Silent failures. | [project rules][project] | review; ruff B (partly) |
| PY-PRJ-6 | Do not edit the bundled fonts or licence files (`THIRD_PARTY.md`, font folder). | Legal. | [project rules][project] | review |
| PY-PRJ-7 | Dev tools are dev-only (`[project.optional-dependencies] dev`), pinned; no new runtime dependency without the user. | Small install. | [project rules][project] | review |

## DES: design in the small

| ID | Rule | Reason | Source | Check |
|---|---|---|---|---|
| PY-DES-1 | Prefer composition to inheritance, except for Qt classes that must subclass Qt. | Simpler. | [Google][google] | review |
| PY-DES-2 | Logic that needs no widgets lives in `core/` or `library/` and is tested without Qt; `ui/` only wires. | Testability, architecture.md 10. | [project rules][project] | review |
| PY-DES-3 | Use `enum.Enum` or `StrEnum` or `Literal` instead of magic strings and numbers. | Typo-safe. | [Google][google] | ruff PLR2004 (magic value) is off; review |
| PY-DES-4 | Public API of a module is small; use `__all__` only in package `__init__` re-exports. | Clear surface. | [project rules][project]; differs from [Azure][azure-design] `python-codestyle-public-api` | ruff PLE0604 / review |
| PY-DES-5 | Write tests with pytest, plain `assert`, `tmp_path`, `monkeypatch`; no test depends on another or on the real HOME. | Isolation. | [Microsoft][microsoft], [project rules][project] | ruff PT; review |
| PY-DES-6 | Avoid metaclasses, dynamic attribute tricks and import hacks. | Ordinary Python is easier to trace and type-check. | [Google][google] §2.19 | review |

## TOOLS: the toolchain (MS code review recipe)

| ID | Rule | Reason | Source | Check |
|---|---|---|---|---|
| PY-TOOL-1 | Three commands must report nothing: `ruff check pdf_signer tests`, `ruff format --check pdf_signer tests`, `mypy pdf_signer tests`. | Formatter, linter, type checker. | [Microsoft][microsoft] (tool categories), [Azure][azure-implementation] `python-tooling-mypy`, [project rules][project] (tool choice) | `tests/test_code_quality.py` on all CI runners, with mypy views for Linux, Windows and macOS |
| PY-TOOL-2 | Suppressions (`# noqa`, `# type: ignore`) need a rule ID and a reason on the same line; the final report lists them. Blanket `# noqa` is forbidden. | Auditable. | [Microsoft][microsoft], [Google][google] | ruff PGH003, PGH004, RUF100, mypy `ignore-without-code` |
| PY-TOOL-3 | Tool versions are pinned in `pyproject.toml`; configuration lives only in `pyproject.toml`. | Same result on every machine. | [project rules][project] | review |
| PY-TOOL-4 | A pre-commit config is optional for this project (one developer); the quality test is the gate instead. Add `.pre-commit-config.yaml` only if the user asks. | Avoids a new moving part; MS recommends pre-commit, we choose a test. | [Microsoft][microsoft] | review |

## Legacy exceptions and follow-ups

| Rule | Definition | Current exception | Follow-up |
|---|---|---|---|
| PY-DEF-2 | `core/bake.py` · `bake` | C901 and PLR0915 on the definition, per the task decision. | Split the function in the later rewrite with a security review. |
| PY-DEF-2 | `core/whiteout.py` · `verify_stream_text` | C901 and PLR0915 on the definition, per the task decision. | Split the function in the later rewrite with a security review. |
| PY-DEF-2 | `settings.py` · `Settings.load` | C901 on the definition preserves validation, safe path handling, and backup sequencing. | Split in the later rewrite with a security review. |
| PY-DEF-2 | `tests/test_library_private_group.py` · `test_library_behind_group_writable_ancestors` | PLR0915 on the definition keeps the ordered permission and recovery scenario together. | Review test structure when revising library storage. |
| PY-DEF-4 | `library/storage.py` · `LibraryStorage.__init__` | `Library()` still loads or recovers the index before it returns. | Keep this contract for existing callers. |
| PY-ERR-7 | `core/fsutil.py` · `atomic_write_bytes` | A post-commit directory-close error still propagates. | Treat it like the existing post-commit sync warning in a later change. |

## Rule count

77 rules in 12 groups (NAME 6, STYLE 9, IMP 5, DOC 6, TYPE 7, DEF 9, ERR 9, LOG 5,
SEC 4, PRJ 7, DES 6, TOOL 4).

## Notes for the developer

- Enable ruff sets: `E, W, F, I, N, D, UP, ANN, B, A, C4, C90, SIM, RET, PTH, T20, G, LOG,
  BLE, S, TRY, PL (selected), ARG, ERA, RUF, PGH, PT, TD, FIX, FBT, TID`. If a code above is
  renamed or missing in the pinned ruff, ruff's own message wins; fix the table here.
- If a rule produces a flood of findings with no value for this app (for example `FBT`,
  `TRY003`, `D` in `tests/`, `S101` in `tests/`, `PLR2004`), turn it off in `[tool.ruff.lint]`
  `ignore` or `per-file-ignores` **with a comment**, and update the "Check" cell here so the
  document stays true. Do not leave a rule written here but disabled silently.
- Rules marked "review" are not satisfied by tools being clean; the developer still applies them.

[pep8]: https://peps.python.org/pep-0008/
[pep257]: https://peps.python.org/pep-0257/
[pep484]: https://peps.python.org/pep-0484/
[typing]: https://docs.python.org/3.14/library/typing.html
[azure-design]: https://azure.github.io/azure-sdk/python_design.html
[azure-implementation]: https://azure.github.io/azure-sdk/python_implementation.html
[microsoft]: https://microsoft.github.io/code-with-engineering-playbook/code-reviews/recipes/python/
[google]: https://google.github.io/styleguide/pyguide.html
[project]: design.md
