from pathlib import Path

import pytest
from platform_marks import macos_only
from real_process_tree import check_tree_cancellation, process_query

from pdf_signer.core.fsutil import ensure_private_dir
from pdf_signer.paths import config_dir, data_dir
from pdf_signer.settings import Settings

pytestmark = macos_only


def test_macos_application_support_and_settings_round_trip() -> None:
    expected = Path.home() / "Library" / "Application Support" / "pdf-signer"
    assert data_dir() == config_dir() == expected
    Settings(language="ru", theme="dark").save()
    assert (expected / "settings.json").is_file()
    assert Settings.load().theme == "dark"


def test_macos_rejects_symlink_ancestor(tmp_path: Path) -> None:
    root = tmp_path.resolve()
    target = root / "target"
    target.mkdir()
    sentinel = target / "sentinel"
    sentinel.write_bytes(b"untouched")
    link = root / "link"
    link.symlink_to(target, target_is_directory=True)
    with pytest.raises(PermissionError):
        ensure_private_dir(link / "storage")
    assert list(target.iterdir()) == [sentinel]
    assert sentinel.read_bytes() == b"untouched"


def _running(pid: int) -> bool:
    result = process_query(["/bin/ps", "-o", "stat=", "-p", str(pid)])
    if result.returncode == 1 and not result.stdout.strip():
        return False
    result.check_returncode()
    return bool(result.stdout.strip()) and not result.stdout.strip().startswith("Z")


def test_macos_process_group_kills_grandchild(tmp_path: Path) -> None:
    check_tree_cancellation(tmp_path, _running)
