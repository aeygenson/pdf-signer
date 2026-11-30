import ctypes
from ctypes import wintypes
from pathlib import Path
from unittest.mock import Mock

import pytest

from pdf_signer.core.office import word_windows_process


@pytest.mark.parametrize(
    ("current_creation", "wait_result", "terminate"),
    [(100, 258, True), (101, 258, False), (100, 0, False), (100, 0xFFFFFFFF, False)],
)
def test_windows_word_keeps_verified_process_handle_open_during_taskkill(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    current_creation: int,
    wait_result: int,
    *,
    terminate: bool,
) -> None:
    kernel = Mock()
    handle = 4321
    kernel.OpenProcess.return_value = handle
    kernel.WaitForSingleObject.return_value = wait_result

    def process_times(
        process: int, created: ctypes._Pointer[wintypes.FILETIME], *_remaining: object
    ) -> bool:
        assert process == handle
        created.contents.dwLowDateTime = current_creation
        return True

    kernel.GetProcessTimes.side_effect = process_times
    monkeypatch.setattr(word_windows_process, "_kernel", lambda: kernel)
    taskkill = tmp_path / "taskkill.exe"

    def run_while_handle_open(_argv: list[str], *, timeout: float) -> None:
        assert timeout == 5
        kernel.CloseHandle.assert_not_called()

    run = Mock(side_effect=run_while_handle_open)
    monkeypatch.setattr(word_windows_process, "run", run)
    word_windows_process.terminate_word(taskkill, 1234, 100)

    kernel.OpenProcess.assert_called_once()
    kernel.CloseHandle.assert_called_once_with(handle)
    if terminate:
        run.assert_called_once_with(
            [str(taskkill), "/PID", "1234", "/T", "/F"], timeout=5
        )
    else:
        run.assert_not_called()
