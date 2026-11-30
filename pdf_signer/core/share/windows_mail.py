"""Detect a registered Simple MAPI client and launch the compose helper."""

import ctypes
import re
import sys
from itertools import count
from pathlib import Path
from typing import Final

from pdf_signer.core.platform import Probe

from .host_env import HostEnv
from .runner import LaunchStatus

_MAIL_KEY: Final = r"Software\Clients\Mail"
_SUCCESS: Final = 0
_INSTALLMODE_NODETECTION: Final = -2
_INSTALLSTATE_LOCAL: Final = 3
_WINDOWS_PATH_CAPACITY: Final = 32768


def _installed_component(root: Path, component: str, probe: Probe) -> bool:
    if sys.platform != "win32" or not root.is_absolute():
        return False
    try:
        installer = ctypes.WinDLL(str(root / "System32" / "msi.dll"))
        enumerate_qualifier = installer.MsiEnumComponentQualifiersW
        provide = installer.MsiProvideQualifiedComponentW
        locate = installer.MsiLocateComponentW
    except OSError, AttributeError:
        # Missing installer APIs leave the web-mail actions available.
        return False

    size_pointer = ctypes.POINTER(ctypes.c_uint32)
    enumerate_qualifier.argtypes = [
        ctypes.c_wchar_p,
        ctypes.c_uint32,
        ctypes.c_wchar_p,
        size_pointer,
        ctypes.c_wchar_p,
        size_pointer,
    ]
    enumerate_qualifier.restype = ctypes.c_uint32
    provide.argtypes = [
        ctypes.c_wchar_p,
        ctypes.c_wchar_p,
        ctypes.c_uint32,
        ctypes.c_wchar_p,
        size_pointer,
    ]
    provide.restype = ctypes.c_uint32
    locate.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, size_pointer]
    locate.restype = ctypes.c_int

    path = ctypes.create_unicode_buffer(_WINDOWS_PATH_CAPACITY)
    qualifier = ctypes.create_unicode_buffer(_WINDOWS_PATH_CAPACITY)
    for index in count():
        size = ctypes.c_uint32(len(qualifier))
        if (
            enumerate_qualifier(
                component, index, qualifier, ctypes.byref(size), None, None
            )
            != _SUCCESS
        ):
            break
        size = ctypes.c_uint32(len(path))
        path.value = ""
        status = provide(
            component,
            qualifier.value,
            _INSTALLMODE_NODETECTION,
            path,
            ctypes.byref(size),
        )
        if status == _SUCCESS and _is_provider_file(path.value, probe):
            return True

    # A direct component ID can be looked up without a published qualifier.
    size = ctypes.c_uint32(len(path))
    path.value = ""
    return locate(component, path, ctypes.byref(size)) == _INSTALLSTATE_LOCAL and (
        _is_provider_file(path.value, probe)
    )


def _is_provider_file(path: str, probe: Probe) -> bool:
    candidate = Path(path)
    return candidate.is_absolute() and probe.is_file(candidate)


def mapi_client(probe: Probe) -> bool:
    """Check whether the default client's Simple MAPI provider is installed."""
    name = probe.registry("HKCU", _MAIL_KEY, "") or probe.registry(
        "HKLM", _MAIL_KEY, ""
    )
    if not name or "\\" in name or "/" in name:
        return False
    key = rf"{_MAIL_KEY}\{name}"
    env = {key.upper(): value for key, value in probe.env.items()}
    component = probe.registry("HKLM", key, "MSIComponentID")
    if component:
        # The system MAPI stub gives the installer registration precedence.
        return _installed_component(Path(env.get("SYSTEMROOT", "")), component, probe)

    # DLLPathEx registers Extended MAPI. Simple MAPI dispatch uses DLLPath.
    dll = probe.registry("HKLM", key, "DLLPath")
    if not dll:
        return False
    expanded = re.sub(
        r"%([^%]+)%", lambda match: env.get(match[1].upper(), match[0]), dll
    )
    return _is_provider_file(expanded, probe)


def launch_mail(env: HostEnv, path: Path) -> LaunchStatus:
    """Open a compose window through the isolated MAPI helper."""
    return env.launch(
        [env.python, "-I", "-m", "pdf_signer.core.share.windows_mapi", str(path)]
    )
