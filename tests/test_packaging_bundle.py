import shutil
import sys
from io import BytesIO
from pathlib import Path

import pytest
from packaging_modules import PACKAGING, ROOT, load
from PIL import Image

from pdf_signer.paths import config_dir, data_dir
from pdf_signer.ui.icons import ICON_DIR


@pytest.mark.parametrize("target", ["windows", "macos"])
def test_freezer_argv_keeps_paths_with_spaces(
    target: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    build = load(f"{target}/build_{target}.py", monkeypatch)
    out = tmp_path / "build folder"
    icon = out / "app icon"
    argv = build.pyinstaller_argv(out, icon)
    assert {"--onedir", "--windowed", "--noconfirm", "--clean", "--noupx"} <= set(argv)
    assert not {"--onefile", "--upx-dir", "--argv-emulation"} & set(argv)
    assert argv[argv.index("--icon") + 1] == str(icon)
    assert argv[argv.index("--distpath") + 1] == str(out / "dist")
    assert (
        argv[argv.index("--add-data") + 1]
        == f"{ROOT / 'pdf_signer/resources'}:pdf_signer/resources"
    )
    assert argv[-1] == str(PACKAGING / "launcher.py")
    if target == "windows":
        assert argv[argv.index("--hidden-import") + 1] == (
            "pdf_signer.core.share.windows_mapi"
        )


def test_clean_output_removes_failed_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    shared = load("bundle_build.py", monkeypatch)
    out = tmp_path / "build-out"
    shared.prepare_output(out)
    (out / "old.exe").touch()
    shared.prepare_output(out)
    assert list(out.iterdir()) == []


def test_windows_bundle_requires_all_resources(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    build = load("windows/build_windows.py", monkeypatch)
    (tmp_path / "pdf-signer.exe").touch()
    data = tmp_path / "_internal"
    shutil.copytree(ROOT / "pdf_signer/resources", data / "pdf_signer/resources")
    for notice in ("LICENSE", "THIRD_PARTY.md"):
        (data / notice).touch()
    template = data / "docx/templates/default.docx"
    template.parent.mkdir(parents=True)
    with pytest.raises(FileNotFoundError, match=r"default\.docx"):
        build.verify_bundle(tmp_path)
    template.touch()
    build.verify_bundle(tmp_path)
    (data / "pdf_signer/resources/fonts/DejaVuSans.ttf").unlink()
    with pytest.raises(FileNotFoundError, match=r"DejaVuSans\.ttf"):
        build.verify_bundle(tmp_path)


def test_bundle_size_limit(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    shared = load("bundle_build.py", monkeypatch)
    monkeypatch.setattr(shared, "MAX_SIZE", 4)
    artifact = tmp_path / "bundle"
    artifact.write_bytes(b"four")
    assert shared.bundle_size(tmp_path) == 4
    artifact.write_bytes(b"eight")
    with pytest.raises(ValueError, match="exceeds"):
        shared.bundle_size(tmp_path)


def test_macos_requires_single_arm64_slice(monkeypatch: pytest.MonkeyPatch) -> None:
    build = load("macos/build_macos.py", monkeypatch)
    build.verify_arches("arm64\n")
    with pytest.raises(ValueError, match="arm64-only"):
        build.verify_arches("x86_64 arm64\n")


def test_native_icons_contain_the_requested_sizes(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    icons = load("icons.py", monkeypatch)
    sizes = (16, 32, 64, 128, 256, 512, 1024)
    pngs = icons.render_pngs(PACKAGING / "pdf-signer.svg", sizes)
    assert set(pngs) == set(sizes)
    for size, data in pngs.items():
        with Image.open(BytesIO(data)) as image:
            assert image.size == (size, size)
            assert len(image.getcolors(size * size) or []) > 1
    ico = tmp_path / "app.ico"
    icns = tmp_path / "app.icns"
    icons.write_ico({size: pngs[size] for size in sizes if size <= 256}, ico)
    mac_sizes = {32, 64, 128, 256, 512, 1024}
    icons.write_icns({size: pngs[size] for size in mac_sizes}, icns)
    with Image.open(ico) as image:
        assert {(size, size) for size in sizes if size <= 256} == image.info["sizes"]
    with Image.open(icns) as image:
        assert mac_sizes == {width * scale for width, _, scale in image.info["sizes"]}


def test_frozen_flags_do_not_change_settings_or_icon_paths(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    normal = config_dir(), data_dir()
    original_icon_dir = ICON_DIR
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert (config_dir(), data_dir()) == normal
    assert original_icon_dir == ICON_DIR
    for source in (ROOT / "pdf_signer").rglob("*.py"):
        contents = source.read_text(encoding="utf-8")
        assert "_MEIPASS" not in contents
        assert "sys.frozen" not in contents
