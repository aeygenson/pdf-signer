import ast
from pathlib import Path
from string import Formatter

from pdf_signer.i18n import plural, set_language, tr
from pdf_signer.strings import en, ru


def test_catalogues() -> None:
    assert en.STRINGS.keys() == ru.STRINGS.keys()
    formatter = Formatter()
    for key, english in en.STRINGS.items():
        assert {field for _, field, _, _ in formatter.parse(english)} == {
            field for _, field, _, _ in formatter.parse(ru.STRINGS[key])
        }, key
    package = Path(__file__).resolve().parents[1] / "pdf_signer"
    for path in package.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "tr"
                and node.args
                and isinstance(node.args[0], ast.Constant)
            ):
                assert node.args[0].value in en.STRINGS, (path, node.lineno)


def test_plural_and_fallback() -> None:
    assert [plural("ru", n) for n in (1, 2, 5, 11, 21)] == [
        "one",
        "few",
        "many",
        "many",
        "one",
    ]
    assert [plural("en", n) for n in (1, 2)] == ["one", "other"]
    set_language("ru")
    try:
        assert tr("untitled") == "Без имени"
        assert tr("missing-key") == "missing-key"
    finally:
        set_language("en")
