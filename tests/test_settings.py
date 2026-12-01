import os
from pathlib import Path

import pytest

from pdf_signer.settings import _CHECKS, Settings


def test_validator_mapping_cannot_be_modified() -> None:
    with pytest.raises(TypeError):
        _CHECKS["theme"] = _CHECKS["theme"]  # type: ignore[index]  # PY-TYPE-4: Exercise runtime immutability.


@pytest.mark.parametrize(
    "content", ["", "{", "[]", '{"theme":"unknown","dark_pages":3,"language":"ru"}']
)
def test_broken_settings(tmp_path: Path, content: str) -> None:
    path = tmp_path / "settings.json"
    path.write_text(content)
    settings = Settings.load(path)
    assert settings.theme == "system"
    assert settings.dark_pages is False
    assert settings.language == ("ru" if "ru" in content else None)
    assert not path.exists()
    assert path.with_suffix(".json.bad").read_text() == content


def test_settings_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    assert Settings.load(path) == Settings()
    path.write_text('{"window":{"w":900},"theme":"dark","future":["keep"]}')
    path.chmod(0o644)
    settings = Settings.load(path)
    assert settings.window == {"w": 900, "h": 800}
    assert settings.theme == "dark"
    for index in range(12):
        pdf = tmp_path / f"{index}.pdf"
        pdf.touch()
        settings.add_recent(pdf)
        settings.add_recent(pdf)
    assert len(settings.recent_files) == 10
    assert settings.recent_files[0] == str(pdf)
    pdf.unlink()
    settings.save(path)
    if os.name == "posix":
        assert path.stat().st_mode & 0o777 == 0o600
    assert Settings.load(path) == settings
    assert '"future"' in path.read_text()
    assert not list(tmp_path.glob("*.tmp"))
    assert len(settings.recent_files) == 9


def test_toolbar_style_defaults_in_existing_settings(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text('{"theme":"dark"}', encoding="utf-8")
    settings = Settings.load(path)
    assert settings.toolbar_style == "icons"
    assert settings.theme == "dark"
    assert path.is_file()


def test_invalid_toolbar_style_backs_up_settings(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    content = '{"toolbar_style":"unknown","theme":"dark"}'
    path.write_text(content, encoding="utf-8")
    settings = Settings.load(path)
    assert settings.toolbar_style == "icons"
    assert settings.theme == "dark"
    assert path.with_suffix(".json.bad").read_text(encoding="utf-8") == content
