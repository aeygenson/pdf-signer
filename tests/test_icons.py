import re
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest
from conftest import PdfFactory
from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QIcon, QImage, QKeySequence, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QWidgetAction
from pytestqt.qtbot import QtBot

from pdf_signer.i18n import set_language, tr, translator
from pdf_signer.settings import Settings
from pdf_signer.themes import apply_theme
from pdf_signer.ui.icons import ICON_DIR, ICON_FILES, IconColors, load_svg, make_icon
from pdf_signer.ui.main_window import MainWindow
from pdf_signer.ui.settings_dialog import SettingsDialog


@pytest.fixture
def window(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> MainWindow:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    apply_theme(qapp, "light")
    result = MainWindow(Settings(language="en", theme="light"))
    qtbot.addWidget(result)
    return result


def test_bundled_icons_are_valid_and_licensed() -> None:
    assert {path.stem for path in ICON_DIR.glob("*.svg")} == set(ICON_FILES.values())
    for name in ICON_FILES.values():
        svg = load_svg(name)
        assert b'stroke="currentColor"' in svg
        assert QSvgRenderer(QByteArray(svg)).isValid()
    assert "ISC License" in (ICON_DIR / "LICENSE.txt").read_text(encoding="utf-8")
    source = (ICON_DIR / "SOURCE.txt").read_text(encoding="utf-8")
    assert re.search(r"^Release: \d+\.\d+\.\d+$", source, re.MULTILINE)


def test_toolbar_and_menu_actions_have_icons(window: MainWindow) -> None:
    assert set(window.actions) == ICON_FILES.keys() - {"signature"}
    assert all(not action.icon().isNull() for action in window.actions.values())
    for action in window.toolbar.actions():
        if not action.isSeparator() and not isinstance(action, QWidgetAction):
            assert not action.icon().isNull()
    signature = window.editing.signature_menu.button
    assert not signature.icon().isNull()
    assert window.actions["open"] in window.file_menu.actions()
    assert window.actions["zoom_in"] in window.view_menu.actions()


def test_toolbar_style_changes_live_and_is_saved(
    window: MainWindow, qtbot: QtBot
) -> None:
    dialog = SettingsDialog(window.settings, window)
    qtbot.addWidget(dialog)
    dialog.changed.connect(window.apply_settings)
    signature = window.editing.signature_menu.button
    assert window.toolbar.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly
    for value, style in (
        ("icons_text", Qt.ToolButtonStyle.ToolButtonTextUnderIcon),
        ("text", Qt.ToolButtonStyle.ToolButtonTextOnly),
        ("icons", Qt.ToolButtonStyle.ToolButtonIconOnly),
    ):
        dialog.toolbar_style.setCurrentIndex(dialog.toolbar_style.findData(value))
        assert window.toolbar.toolButtonStyle() == signature.toolButtonStyle() == style
        assert Settings.load().toolbar_style == value


def test_tooltips_follow_the_action_language(window: MainWindow) -> None:
    original_language = translator.language
    try:
        for language in ("en", "ru"):
            set_language(language)
            for key, action in window.actions.items():
                name = tr(key).replace("&", "").removesuffix(" ▾").rstrip("…")
                assert name in action.toolTip()
                shortcut = action.shortcut().toString(
                    QKeySequence.SequenceFormat.NativeText
                )
                if shortcut:
                    assert shortcut in action.toolTip()
            assert (
                tr("whiteout.description") in window.actions["tool.whiteout"].toolTip()
            )
            assert window.editing.signature_menu.button.toolTip() == tr(
                "tool.signature"
            )
    finally:
        set_language(original_language)


def test_toolbar_fits_document_window_in_icons_only_mode(
    window: MainWindow, qapp: QApplication, pdf_factory: PdfFactory
) -> None:
    assert window.open_pdf(pdf_factory())
    window.show()
    qapp.processEvents()
    assert window.width() == 1100
    for action in window.toolbar.actions():
        widget = window.toolbar.widgetForAction(action)
        assert widget is not None
        assert widget.isVisible()


def _mean_opaque_luminance(image: QImage) -> float:
    opaque = []
    for y in range(image.height()):
        for x in range(image.width()):
            pixel = image.pixelColor(x, y)
            if pixel.alpha() == 255:
                opaque.append(
                    0.2126 * pixel.red()
                    + 0.7152 * pixel.green()
                    + 0.0722 * pixel.blue()
                )
    return sum(opaque) / len(opaque)


def _icon_image(icon: QIcon, mode: QIcon.Mode) -> QImage:
    return icon.pixmap(QSize(24, 24), mode).toImage()


def _opaque_colours(image: QImage) -> set[str]:
    return {
        image.pixelColor(x, y).name()
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y).alpha() == 255
    }


def test_active_toolbar_icon_uses_normal_colour(qapp: QApplication) -> None:
    apply_theme(qapp, "light")
    colors = IconColors.from_palette(qapp.palette())
    icon = make_icon("open", colors)
    active = _icon_image(icon, QIcon.Mode.Active)
    assert active == _icon_image(icon, QIcon.Mode.Normal)
    assert _mean_opaque_luminance(active) < 128
    selected = _icon_image(icon, QIcon.Mode.Selected)
    assert _opaque_colours(selected) == {colors.selected.name()}


def test_active_menu_icon_uses_highlighted_colour(qapp: QApplication) -> None:
    apply_theme(qapp, "light")
    colors = IconColors.from_palette(qapp.palette())
    icon = make_icon("open", colors, menu=True)
    active = _icon_image(icon, QIcon.Mode.Active)
    assert active == _icon_image(icon, QIcon.Mode.Selected)
    assert _opaque_colours(active) == {colors.selected.name()}
    assert active != _icon_image(icon, QIcon.Mode.Normal)


def test_refresh_restores_toolbar_hover_colours(window: MainWindow) -> None:
    action = window.actions["open"]
    assert _mean_opaque_luminance(_icon_image(action.icon(), QIcon.Mode.Active)) < 128
    window.file_menu.hovered.emit(action)
    window.toolbar_style.refresh()
    for action in window.actions.values():
        icon = action.icon()
        assert _icon_image(icon, QIcon.Mode.Active) == _icon_image(
            icon, QIcon.Mode.Normal
        )


def test_file_menu_highlight_restores_shared_icons(
    window: MainWindow, qapp: QApplication
) -> None:
    menu = window.file_menu
    open_action = window.actions["open"]
    quit_action = window.actions["quit"]
    original = _icon_image(open_action.icon(), QIcon.Mode.Normal)
    menu.hovered.emit(open_action)
    highlighted = _icon_image(open_action.icon(), QIcon.Mode.Active)
    assert _opaque_colours(highlighted) == {
        qapp.palette().highlightedText().color().name()
    }
    assert highlighted != original
    menu.hovered.emit(quit_action)
    assert _icon_image(open_action.icon(), QIcon.Mode.Active) == original
    quit_icon = quit_action.icon()
    assert _icon_image(quit_icon, QIcon.Mode.Active) != _icon_image(
        quit_icon, QIcon.Mode.Normal
    )
    menu.aboutToHide.emit()
    quit_icon = quit_action.icon()
    assert _icon_image(quit_icon, QIcon.Mode.Active) == _icon_image(
        quit_icon, QIcon.Mode.Normal
    )


def test_theme_changes_recolour_icons_without_showing_window(
    window: MainWindow, qapp: QApplication
) -> None:
    action = window.actions["open"]
    light = action.icon().pixmap(24, 24).toImage()
    window.settings.theme = "dark"
    window.apply_settings()
    qapp.processEvents()
    dark = action.icon().pixmap(24, 24).toImage()
    dimmed = action.icon().pixmap(QSize(24, 24), QIcon.Mode.Disabled).toImage()
    assert _mean_opaque_luminance(light) < 128 < _mean_opaque_luminance(dark)
    assert _mean_opaque_luminance(dimmed) < _mean_opaque_luminance(dark)
    window.settings.theme = "system"
    window.apply_settings()
    qapp.processEvents()
    foreground = qapp.palette().windowText().color()
    system = action.icon().pixmap(24, 24).toImage()
    assert any(
        system.pixelColor(x, y) == foreground
        for y in range(system.height())
        for x in range(system.width())
    )


def test_hidpi_matches_direct_svg_render(
    window: MainWindow, qapp: QApplication
) -> None:
    pixmap = window.actions["open"].icon().pixmap(QSize(24, 24), 2.0)
    assert pixmap.size() == QSize(48, 48)
    assert pixmap.devicePixelRatio() == 2.0
    expected = QImage(pixmap.size(), QImage.Format.Format_ARGB32_Premultiplied)
    expected.fill(Qt.GlobalColor.transparent)
    color = qapp.palette().windowText().color().name().encode()
    svg = load_svg("folder-open").replace(b"currentColor", color)
    with QPainter(expected) as painter:
        QSvgRenderer(QByteArray(svg)).render(painter)
    actual = pixmap.toImage()
    actual.setDevicePixelRatio(1.0)
    assert actual == expected


def test_wheel_contains_bundled_icons(tmp_path: Path) -> None:
    project = ICON_DIR.parents[2]
    shutil.copytree(project / "pdf_signer", tmp_path / "pdf_signer")
    for filename in ("pyproject.toml", "LICENSE"):
        shutil.copyfile(project / filename, tmp_path / filename)
    subprocess.run(  # noqa: S603  # PY-SEC-2: Use the current interpreter and fixed pip arguments.
        [
            sys.executable,
            "-m",
            "pip",
            "wheel",
            ".",
            "--no-deps",
            "--no-build-isolation",
        ],
        cwd=tmp_path,
        timeout=120,
        check=True,
        capture_output=True,
        text=True,
    )
    wheel = next(tmp_path.glob("pdf_signer-*.whl"))
    with ZipFile(wheel) as archive:
        for path in ICON_DIR.iterdir():
            assert (
                archive.read(path.relative_to(project).as_posix()) == path.read_bytes()
            )
