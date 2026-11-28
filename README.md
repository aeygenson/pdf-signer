# PDF Signer

A local Linux desktop app to read and fill PDF files and to place signatures and initials
from a saved library: typed in a handwriting font (Latin and Cyrillic) or cut out of a scanned sheet.

Python + PySide6 (Qt 6) + PyMuPDF. Works offline.

Status: in development. See [docs/design.md](docs/design.md) (in Russian) for the approved design.

Licence: [GNU AGPL-3.0](LICENSE) (PyMuPDF is AGPL-licensed).

## Development

Install the dev extras in a CPython 3.14 virtual environment with
`python -m pip install -e '.[dev]'`. From the repository root, run:

```sh
python -m ruff check pdf_signer tests
python -m ruff format --check pdf_signer tests
python -m mypy pdf_signer tests
QT_QPA_PLATFORM=offscreen python -m pytest
```

The pytest suite also runs the three quality checks when their tools are installed.
See the [Python guidelines](docs/python-guidelines.md) for the rules and their checks.
