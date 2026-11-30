from pathlib import Path


def test_python_file_size() -> None:
    root = Path(__file__).resolve().parents[1]
    oversized = {}
    for folder in ("pdf_signer", "tests"):
        for path in (root / folder).rglob("*.py"):
            count = len(path.read_text(encoding="utf-8").splitlines())
            if count > 300:
                oversized[str(path.relative_to(root))] = count
    assert not oversized, oversized
