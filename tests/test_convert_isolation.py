import socket
import sys
from pathlib import Path
from typing import Final

import pytest

from pdf_signer.core.converter_find import Converter
from pdf_signer.core.office import libreoffice as convert
from pdf_signer.core.office.libreoffice import isolate_argv
from pdf_signer.core.share.runner import TreeOutcome, TreeResult, run_tree

_SOCKET_CHECK: Final = """import socket
import sys

try:
    with socket.create_connection(("127.0.0.1", int(sys.argv[1])), timeout=1):
        sys.exit(1)
except OSError:
    sys.exit(0)
"""


def test_failed_native_probe_uses_links_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(convert, "network_namespace_launcher", lambda: None)
    argv = ["/test/soffice", "--headless"]
    assert isolate_argv(Converter(argv[0]), argv) == (argv, "links-disabled")


def test_snap_uses_links_disabled_without_probing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(convert, "network_namespace_launcher", pytest.fail)
    argv = ["/test/snap/soffice", "--headless"]
    assert isolate_argv(Converter(argv[0], kind="snap"), argv) == (
        argv,
        "links-disabled",
    )


def test_native_isolation_prefixes_argv(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(convert, "network_namespace_launcher", lambda: "/test/unshare")
    argv = ["/test/soffice", "--headless"]
    assert isolate_argv(Converter(argv[0]), argv) == (
        ["/test/unshare", "--net", "--map-root-user", *argv],
        "isolated",
    )


def test_isolated_converter_cannot_connect_to_host_listener(tmp_path: Path) -> None:
    if convert.network_namespace_launcher() is None:
        pytest.skip("Native network namespace probe failed")
    script = tmp_path / "fake converter.py"
    script.write_text(_SOCKET_CHECK, encoding="utf-8")
    with socket.create_server(("127.0.0.1", 0)) as listener:
        argv = [sys.executable, str(script), str(listener.getsockname()[1])]
        isolated, mode = isolate_argv(Converter(sys.executable), argv)
        assert mode == "isolated"
        assert run_tree(argv, timeout=5) == TreeResult(TreeOutcome.DONE, 1)
        assert run_tree(isolated, timeout=5) == TreeResult(TreeOutcome.DONE, 0)
