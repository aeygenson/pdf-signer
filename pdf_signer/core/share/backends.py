"""Select the share backend for the current host."""

from pdf_signer.core.platform import HostOs, Probe, current_os

from .host_env import system_host_env
from .linux import LinuxBackend
from .model import ShareBackend
from .windows import WindowsBackend


def default_backend(probe: Probe | None = None) -> ShareBackend | None:
    """Return the current platform's backend when implemented."""
    host = current_os() if probe is None else probe.os
    if host is HostOs.LINUX:
        return LinuxBackend()
    if host is HostOs.WINDOWS:
        return WindowsBackend(system_host_env(probe))
    return None
