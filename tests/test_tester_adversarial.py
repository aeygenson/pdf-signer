import json
from pathlib import Path

import pymupdf
import pytest

from pdf_signer.library.hand_fonts import FONTS
from pdf_signer.library.imaging import make_png
from pdf_signer.library.model import SIGNATURE
from pdf_signer.library.store import Library

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def lib_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    return tmp_path / "pdf-signer"


def _png() -> bytes:
    return make_png(bytes([255, 0]) * 300, 600, 1, (0, 0, 0))


def test_font_inventory_independent() -> None:
    assert 8 <= len(FONTS) <= 10
    cyr = [f for f in FONTS if f.cyrillic]
    assert len(cyr) >= 4
    for f in FONTS:
        font = pymupdf.Font(fontfile=str(f.path))
        has = all(font.has_glyph(ord(c), fallback=False) for c in "АБВЭЮЯабвэюяЁё")
        assert has == f.cyrillic
        assert (f.path.parent / "OFL.txt").is_file()
        assert (
            "SIL OPEN FONT LICENSE"
            in (f.path.parent / "OFL.txt").read_text(errors="ignore").upper()
        )
    third = (ROOT / "THIRD_PARTY.md").read_text()
    for f in FONTS:
        assert f.family in third


@pytest.mark.parametrize(
    "bad",
    [
        {"people": [{"id": "../../evil", "name": "x"}], "items": []},
        {"people": "x", "items": 5},
        {
            "version": 1,
            "people": [],
            "items": [{"id": "../x", "person": "p_me", "kind": "signature"}],
        },
        [1, 2, 3],
        "str",
        None,
        7,
        {"people": [{"id": "p_me", "name": "A" * 100000}], "items": []},
    ],
)
def test_hostile_index_never_crashes_and_keeps_pngs(lib_env: Path, bad: object) -> None:
    lib = Library()
    me = lib.people()[0]
    lib.add_item(me.id, SIGNATURE, _png(), label="k", source="typed")
    pngs = {p.name: p.read_bytes() for p in lib_env.rglob("*.png")}
    assert pngs
    (lib_env / "library.json").write_text(json.dumps(bad))
    again = Library()
    assert len(again.people()) >= 1
    assert all(len(p.name) < 100 for p in again.people() if p.name)
    assert {p.name: p.read_bytes() for p in lib_env.rglob("*.png")} == pngs
    # app can keep working afterwards
    again.add_item(again.people()[0].id, SIGNATURE, _png(), label="n", source="typed")
    assert not list(lib_env.parent.glob("evil*"))
    assert not (lib_env.parent.parent / "evil").exists()


def test_binary_garbage_index(lib_env: Path) -> None:
    lib = Library()
    lib.add_item(lib.people()[0].id, SIGNATURE, _png(), label="k", source="typed")
    (lib_env / "library.json").write_bytes(b"\xff\xfe\x00{{{" * 50)
    assert len(Library().people()) == 2


def test_delete_person_removes_pngs(lib_env: Path) -> None:
    lib = Library()
    p = lib.add_person("Tmp")
    it = lib.add_item(p.id, SIGNATURE, _png(), label="k", source="typed")
    before = len(list(lib_env.rglob("*.png")))
    lib.delete_person(p.id)
    assert len(list(lib_env.rglob("*.png"))) == before - 1
    assert not any(i.id == it.id for i in Library().items())
