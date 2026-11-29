"""Generate the blank sample form for the AcroForm live check."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tests"))

from form_factory import build_form_pdf

if __name__ == "__main__":
    build_form_pdf(HERE / "sample_form.pdf")
