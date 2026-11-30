"""Convert a private Writer document with an isolated LibreOffice profile."""

import logging
import shutil
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from threading import Event
from time import monotonic
from typing import TYPE_CHECKING, ClassVar, Final, Literal

from pdf_signer.core.convert_types import (
    CONVERTIBLE_SUFFIXES,
    ConvertCancelled,
    ConvertError,
)
from pdf_signer.core.platform import HostOs, current_os
from pdf_signer.core.share.runner import TreeOutcome, run, run_tree

if TYPE_CHECKING:
    from pdf_signer.core.converter_find import Converter

_IsolationMode = Literal["isolated", "links-disabled"]
_UNSHARE_OPTIONS: Final = ("--net", "--map-root-user")
_PROFILE_SETTINGS: Final = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry">
 <item oor:path="/org.openoffice.Office.Common/Security/Scripting">
  <prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop>
  <prop oor:name="DisableMacrosExecution" oor:op="fuse"><value>true</value></prop>
  <prop oor:name="BlockUntrustedRefererLinks" oor:op="fuse"><value>true</value></prop>
  <prop oor:name="DisableOLEAutomation" oor:op="fuse"><value>true</value></prop>
 </item>
 <item oor:path="/org.openoffice.Office.Writer/Content/Update">
  <prop oor:name="Link" oor:op="fuse"><value>2</value></prop>
  <prop oor:name="Field" oor:op="fuse"><value>false</value></prop>
  <prop oor:name="Chart" oor:op="fuse"><value>false</value></prop>
 </item>
</oor:items>
"""
_LOGGER = logging.getLogger("pdf_signer.core.convert")


def build_argv(
    converter: Converter, profile: Path, outdir: Path, source: Path
) -> list[str]:
    """Build the conversion command using absolute workspace paths."""
    return converter.argv(
        [
            f"-env:UserInstallation={profile.as_uri()}",
            "--headless",
            "--invisible",
            "--norestore",
            "--nolockcheck",
            "--nodefault",
            "--nologo",
            "--convert-to",
            "pdf",
            "--outdir",
            str(outdir),
            str(source),
        ],
        profile.parent,
    )


@cache
def network_namespace_launcher() -> str | None:
    """Return the native isolation launcher after a bounded capability probe."""
    if current_os() is not HostOs.LINUX:
        return None
    unshare = shutil.which("unshare")
    if unshare and run([unshare, *_UNSHARE_OPTIONS, "true"], timeout=1).returncode == 0:
        return unshare
    return None


def isolate_argv(
    converter: Converter, argv: list[str]
) -> tuple[list[str], _IsolationMode]:
    """Return the command and the isolation mode applied to it."""
    if converter.kind == "flatpak":
        return argv, "isolated"
    if converter.kind == "native" and (unshare := network_namespace_launcher()):
        return [unshare, *_UNSHARE_OPTIONS, *argv], "isolated"
    return argv, "links-disabled"


@dataclass(frozen=True, slots=True)
class LibreOfficeConverter:
    """Export Writer documents through a detected LibreOffice launcher."""

    launcher: Converter
    name: ClassVar[str] = "libreoffice"
    suffixes: ClassVar[frozenset[str]] = CONVERTIBLE_SUFFIXES

    def convert(
        self, src: Path, outdir: Path, cancel: Event | None, *, timeout: float
    ) -> None:
        """Convert the private copy using a fresh profile next to the output."""
        deadline = monotonic() + timeout
        profile = outdir.parent / "profile"
        user = profile / "user"
        user.mkdir(parents=True)
        (user / "registrymodifications.xcu").write_text(
            _PROFILE_SETTINGS, encoding="utf-8"
        )
        argv, mode = isolate_argv(
            self.launcher, build_argv(self.launcher, profile, outdir, src)
        )
        _LOGGER.info("Conversion mode for %s: %s", src.suffix.lower(), mode)
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise ConvertError("convert.timeout")
        result = run_tree(argv, timeout=remaining, cancel=cancel)
        if result.outcome == TreeOutcome.CANCELLED:
            raise ConvertCancelled
        if result.outcome == TreeOutcome.TIMEOUT:
            raise ConvertError("convert.timeout")
        if result.outcome != TreeOutcome.DONE or result.returncode != 0:
            raise ConvertError("convert.failed")
