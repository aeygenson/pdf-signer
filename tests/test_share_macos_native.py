import logging
import sys
from pathlib import Path

import pytest
from conftest import PdfFactory
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from pdf_signer.app import create_window
from pdf_signer.core.share import ShareResult
from pdf_signer.core.share.host_env import system_host_env
from pdf_signer.core.share.macos_bridge import _CocoaBridge, system_bridge
from pdf_signer.core.share.macos_files import show_in_folder
from pdf_signer.settings import Settings

pytestmark = [
    pytest.mark.skipif(sys.platform != "darwin", reason="Native macOS APIs"),
    pytest.mark.real_desktop,
]
_NAME = "Договор 'a' \"b\" $(touch x) `echo x`; draft.pdf"


def test_cocoa_discovers_sharing_services_and_round_trips_file_url(
    qapp: QApplication, pdf_factory: PdfFactory, caplog: pytest.LogCaptureFixture
) -> None:
    assert qapp.platformName() == "cocoa"
    path = pdf_factory(_NAME)
    bridge = system_bridge()
    assert isinstance(bridge, _CocoaBridge), "The pinned PyObjC bridge did not load"
    assert Path(str(bridge._file_url(path).path())) == path
    with caplog.at_level(logging.INFO):
        options = bridge.services(path)
        logging.getLogger(__name__).info("Native share services: %s", options)
    titles = [option.title for option in options]
    assert all(titles)
    assert len(titles) == len(set(titles))
    bundle = bridge.default_mail_bundle()
    assert bundle is None or bundle, "Native mail-handler lookup failed"
    assert show_in_folder(system_host_env(), path).ok


def test_cocoa_copy_file_publishes_a_native_file_url(
    qapp: QApplication, qtbot: QtBot, pdf_factory: PdfFactory
) -> None:
    assert qapp.platformName() == "cocoa"
    path = pdf_factory(_NAME)
    bridge = system_bridge()
    assert bridge is not None
    window = create_window(qapp, Settings(language="en"))
    qtbot.addWidget(window)
    assert window.open_pdf(path)
    document = window.document
    assert document is not None
    assert document.saved_file is not None
    sharing = window.editing.sharing
    sharing._path = path
    sharing._saved_file = document.saved_file
    try:
        sharing._done(ShareResult(ok=True, copy_file=True))
        assert bridge.pasteboard_files() == [path]
    finally:
        qapp.clipboard().clear()
