"""Keep an identified Word process PID reserved during tree cleanup."""

import ctypes
import sys
from ctypes import wintypes
from pathlib import Path

from pdf_signer.core.share.runner import run

_PROCESS_ACCESS = 0x1000 | 0x100000  # Query limited and synchronize.
_WAIT_TIMEOUT = 258


def _kernel() -> ctypes.CDLL:
    if sys.platform != "win32":
        raise OSError("Windows process handles are unavailable")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    filetime = ctypes.POINTER(wintypes.FILETIME)
    signatures = (
        (
            "OpenProcess",
            (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD),
            wintypes.HANDLE,
        ),
        (
            "GetProcessTimes",
            (wintypes.HANDLE, filetime, filetime, filetime, filetime),
            wintypes.BOOL,
        ),
        ("WaitForSingleObject", (wintypes.HANDLE, wintypes.DWORD), wintypes.DWORD),
        ("CloseHandle", (wintypes.HANDLE,), wintypes.BOOL),
    )
    for name, arguments, result in signatures:
        function = getattr(kernel, name)
        function.argtypes = arguments
        function.restype = result
    return kernel


def terminate_word(taskkill: Path, pid: int, creation_time: int) -> None:
    """Terminate a live process only when its creation FILETIME matches."""
    try:
        kernel = _kernel()
    except OSError:
        return  # Cleanup must never fall back to termination by numeric PID.
    handle = kernel.OpenProcess(_PROCESS_ACCESS, 0, pid)
    if not handle:
        return
    try:
        created, exited, system, user = (wintypes.FILETIME() for _ in range(4))
        if not kernel.GetProcessTimes(
            handle,
            ctypes.pointer(created),
            ctypes.byref(exited),
            ctypes.byref(system),
            ctypes.byref(user),
        ):
            return
        if (created.dwHighDateTime << 32 | created.dwLowDateTime) != creation_time:
            return
        if kernel.WaitForSingleObject(handle, 0) == _WAIT_TIMEOUT:
            # Windows cannot recycle the PID until the open process handle is closed.
            run([str(taskkill), "/PID", str(pid), "/T", "/F"], timeout=5)
    finally:
        kernel.CloseHandle(handle)
