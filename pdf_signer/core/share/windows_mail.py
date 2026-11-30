"""Detect a registered Simple MAPI client and launch the compose helper."""

import re
from pathlib import Path
from typing import Final

from pdf_signer.core.platform import Probe

from .host_env import HostEnv
from .runner import LaunchStatus

_MAIL_KEY: Final = r"Software\Clients\Mail"


def mapi_client(probe: Probe) -> bool:
    """Check whether the default client's registered MAPI DLL exists."""
    name = probe.registry("HKCU", _MAIL_KEY, "") or probe.registry(
        "HKLM", _MAIL_KEY, ""
    )
    if not name or "\\" in name or "/" in name:
        return False
    key = rf"{_MAIL_KEY}\{name}"
    dll = probe.registry("HKLM", key, "DLLPathEx") or probe.registry(
        "HKLM", key, "DLLPath"
    )
    if not dll:
        return False
    env = {key.upper(): value for key, value in probe.env.items()}
    expanded = re.sub(
        r"%([^%]+)%", lambda match: env.get(match[1].upper(), match[0]), dll
    )
    return probe.is_file(Path(expanded))


def launch_mail(env: HostEnv, path: Path) -> LaunchStatus:
    """Open a compose window through the isolated MAPI helper."""
    return env.launch(
        [env.python, "-I", "-m", "pdf_signer.core.share.windows_mapi", str(path)]
    )
