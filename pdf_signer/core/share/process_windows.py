"""Contain Windows helper processes in a kill-on-close job."""

import ctypes
import logging
import subprocess
import sys
from ctypes import wintypes
from pathlib import Path
from typing import Protocol

_LOGGER = logging.getLogger(__name__)
_KILL_ON_CLOSE = 0x2000
_EXTENDED_LIMIT_INFORMATION = 9
CREATE_NEW_PROCESS_GROUP = 0x200
CREATE_NO_WINDOW = 0x08000000
DETACHED_PROCESS = 0x8


class _BasicLimits(ctypes.Structure):
    _fields_ = [
        ("process_time", ctypes.c_int64),
        ("job_time", ctypes.c_int64),
        ("flags", wintypes.DWORD),
        ("min_working_set", ctypes.c_size_t),
        ("max_working_set", ctypes.c_size_t),
        ("active_process_limit", wintypes.DWORD),
        ("affinity", ctypes.c_size_t),
        ("priority_class", wintypes.DWORD),
        ("scheduling_class", wintypes.DWORD),
    ]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [
        ("basic", _BasicLimits),
        ("io_counters", ctypes.c_uint64 * 6),
        ("memory_limits", ctypes.c_size_t * 4),
    ]


class JobApi(Protocol):
    """Expose the kernel operations required for process containment."""

    def create(self) -> int | None:
        """Create an unnamed job and return its handle."""

    def configure(self, job: int) -> bool:
        """Enable kill-on-close on the job."""

    def assign(self, job: int, pid: int) -> bool:
        """Assign the helper process to the job."""

    def terminate(self, job: int) -> bool:
        """Stop all processes assigned to the job."""

    def close(self, handle: int) -> None:
        """Release the supplied kernel handle."""


class _KernelJobs:
    _kernel: ctypes.CDLL

    def __init__(self) -> None:
        if sys.platform == "win32":
            self._kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        else:
            raise OSError("Windows jobs are unavailable")
        signatures = (
            ("CreateJobObjectW", (ctypes.c_void_p, wintypes.LPCWSTR), wintypes.HANDLE),
            (
                "SetInformationJobObject",
                (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD),
                wintypes.BOOL,
            ),
            (
                "OpenProcess",
                (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD),
                wintypes.HANDLE,
            ),
            (
                "AssignProcessToJobObject",
                (wintypes.HANDLE, wintypes.HANDLE),
                wintypes.BOOL,
            ),
            ("TerminateJobObject", (wintypes.HANDLE, wintypes.UINT), wintypes.BOOL),
            ("CloseHandle", (wintypes.HANDLE,), wintypes.BOOL),
            ("GetSystemDirectoryW", (wintypes.LPWSTR, wintypes.UINT), wintypes.UINT),
        )
        for name, arguments, result in signatures:
            function = getattr(self._kernel, name)
            function.argtypes = arguments
            function.restype = result

    def create(self) -> int | None:
        handle = self._kernel.CreateJobObjectW(None, None)
        return int(handle) if handle else None

    def configure(self, job: int) -> bool:
        limits = _ExtendedLimits()
        limits.basic.flags = _KILL_ON_CLOSE
        return bool(
            self._kernel.SetInformationJobObject(
                job,
                _EXTENDED_LIMIT_INFORMATION,
                ctypes.byref(limits),
                ctypes.sizeof(limits),
            )
        )

    def assign(self, job: int, pid: int) -> bool:
        # Assignment requires PROCESS_SET_QUOTA and PROCESS_TERMINATE.
        process = self._kernel.OpenProcess(0x100 | 0x1, 0, pid)
        if not process:
            return False
        try:
            return bool(self._kernel.AssignProcessToJobObject(job, process))
        finally:
            self.close(process)

    def terminate(self, job: int) -> bool:
        return bool(self._kernel.TerminateJobObject(job, 1))

    def close(self, handle: int) -> None:
        self._kernel.CloseHandle(handle)

    def taskkill_path(self) -> Path | None:
        buffer = ctypes.create_unicode_buffer(32768)
        length = self._kernel.GetSystemDirectoryW(buffer, len(buffer))
        return Path(buffer.value) / "taskkill.exe" if 0 < length < len(buffer) else None


def taskkill(pid: int) -> None:
    """Force termination of the Windows process tree rooted at pid."""
    try:
        executable = _KernelJobs().taskkill_path()
        if executable is not None:
            subprocess.run(  # noqa: S603  # PY-SEC-2: Absolute system executable and integer PID.
                [str(executable), "/PID", str(pid), "/T", "/F"],
                shell=False,
                check=False,
                timeout=5,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=CREATE_NO_WINDOW,
            )
    except OSError, subprocess.TimeoutExpired:
        _LOGGER.debug("Process tree fallback failed")


class WindowsJob:
    """Own the job containing one helper and its descendants."""

    def __init__(self, pid: int, api: JobApi | None = None) -> None:
        """Create a job and assign the helper process to it."""
        self._api = api if api is not None else _KernelJobs()
        self._handle = self._api.create()
        if self._handle is not None and not (
            self._api.configure(self._handle) and self._api.assign(self._handle, pid)
        ):
            self._api.close(self._handle)
            self._handle = None
        if self._handle is None:
            _LOGGER.debug("Process job unavailable")

    def terminate(self) -> None:
        """Terminate the job and release its kernel handle."""
        if self._handle is not None:
            try:
                if not self._api.terminate(self._handle):
                    _LOGGER.debug("Process job termination failed")
            finally:
                self._api.close(self._handle)
                self._handle = None
