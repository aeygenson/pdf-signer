import json
from pathlib import Path

import pytest

from pdf_signer import settings as settings_module
from pdf_signer.settings import Settings


@pytest.mark.parametrize(
    "payload",
    [b"[]", b"null", b"1", b'"x"', b"{", b"\xff", b"[" * 2000],
    ids=["list", "null", "number", "string", "invalid-json", "invalid-utf8", "deep"],
)
def test_bad_settings_file(tmp_path: Path, payload: bytes) -> None:
    path = tmp_path / "settings.json"
    path.write_bytes(payload)
    assert Settings.load(path) == Settings()
    assert not path.exists()
    assert path.with_suffix(".json.bad").read_bytes() == payload


@pytest.mark.parametrize(
    ("key", "invalid"),
    [
        ("version", 0),
        ("version", True),
        ("language", "de"),
        ("theme", "blue"),
        ("toolbar_style", "other"),
        ("dark_pages", 1),
        ("thumbnail_width", 0),
        ("thumbnail_width", 16777216),
        ("thumbnail_width", True),
        ("thumbnail_size", True),
        ("recent_files", ["relative"]),
        ("recent_files", ["\x00"]),
        ("recent_files", [1]),
        ("date_format", ""),
        ("zoom_mode", "other"),
        ("thumbnails_visible", 1),
        ("form_highlight", 0),
        ("window", []),
        ("window", {"w": True}),
        ("window", {"w": 0}),
        ("window", {"w": 16777216}),
    ],
)
def test_bad_field_preserves_other_settings(
    tmp_path: Path, key: str, invalid: object
) -> None:
    path = tmp_path / "settings.json"
    payload = json.dumps({"language": "ru", key: invalid})
    path.write_text(payload, encoding="utf-8")
    assert Settings.load(path) == Settings(language=None if key == "language" else "ru")
    assert path.with_suffix(".json.bad").read_text(encoding="utf-8") == payload


@pytest.mark.parametrize(("width", "clamped"), [(50, 100), (999, 400)])
def test_normalize_and_preserve_extra(tmp_path: Path, width: int, clamped: int) -> None:
    path = tmp_path / "settings.json"
    recent = [str(tmp_path / str(index)) for index in range(11)]
    path.write_text(
        json.dumps(
            {
                "thumbnail_size": width,
                "recent_files": [recent[0], *recent],
                "future": {"setting": True},
                "window": {"w": 1, "h": 16777215, "future": "value"},
            }
        ),
        encoding="utf-8",
    )
    result = Settings.load(path)
    assert result.thumbnail_size == clamped
    assert result.recent_files == recent[:10]
    assert result.window == {"w": 1, "h": 16777215, "future": "value"}
    assert not path.with_suffix(".json.bad").exists()
    result.save(path)
    assert json.loads(path.read_text(encoding="utf-8"))["future"] == {"setting": True}


def test_missing_and_unreadable_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / "settings.json"
    calls = []

    def explicit(parent: Path, *, create: bool) -> None:
        calls.append((parent, create))

    def private(parent: Path, *, create: bool) -> None:
        calls.append((parent, create))
        raise OSError

    monkeypatch.setattr(settings_module, "config_dir", lambda: tmp_path)
    monkeypatch.setattr(settings_module, "ensure_safe_parent", explicit)
    monkeypatch.setattr(settings_module, "ensure_private_dir", private)
    assert Settings.load(path) == Settings()
    assert Settings.load() == Settings()
    assert calls == [(path, False), (tmp_path, False)]
    assert "Could not read settings" in caplog.messages
    assert not path.with_suffix(".json.bad").exists()


def test_failed_backup_keeps_loaded_values(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / "settings.json"
    path.write_text('{"theme":"dark","version":0}', encoding="utf-8")

    def fail(_path: Path, _target: Path) -> Path:
        raise OSError

    monkeypatch.setattr(Path, "replace", fail)
    assert Settings.load(path) == Settings(theme="dark")
    assert path.exists()
    assert "Could not back up settings" in caplog.messages
