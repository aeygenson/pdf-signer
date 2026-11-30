"""Generate document associations from the supported file types."""

import tomllib
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parents[1]
BUNDLE_ID: Final = "app.pdfsigner.PDFSigner"
APP_NAME: Final = "PDF Signer"
EXE_NAME: Final = "pdf-signer"
PROG_ID: Final = "PDFSigner.Document"
DOCUMENT_TYPES: Final = (
    (".pdf", "application/pdf", "com.adobe.pdf", "Editor"),
    (
        ".docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "org.openxmlformats.wordprocessingml.document",
        "Viewer",
    ),
    (".doc", "application/msword", "com.microsoft.word.doc", "Viewer"),
    (
        ".odt",
        "application/vnd.oasis.opendocument.text",
        "org.oasis-open.opendocument.text",
        "Viewer",
    ),
    (".rtf", "application/rtf", "public.rtf", "Viewer"),
)


def app_version() -> str:
    """Read the package version."""
    with (ROOT / "pyproject.toml").open("rb") as stream:
        return str(tomllib.load(stream)["project"]["version"])


def _registry(key: str, values: str, flag: str) -> str:
    return rf'Root: HKCU; Subkey: "Software\Classes\{key}"; {values}; Flags: {flag}'


def inno_registry_lines() -> list[str]:
    """Register per-user Open with entries and their uninstall actions."""
    application = rf"Applications\{EXE_NAME}.exe"
    command = f'ValueType: string; ValueData: """{{app}}\\{EXE_NAME}.exe"" ""%1"""'
    lines = [
        _registry(
            PROG_ID,
            f'ValueType: string; ValueName: "FriendlyTypeName"; ValueData: "{APP_NAME}"',
            "uninsdeletekey",
        ),
        _registry(
            rf"{PROG_ID}\DefaultIcon",
            f'ValueType: string; ValueData: "{{app}}\\{EXE_NAME}.exe,0"',
            "uninsdeletekey",
        ),
        _registry(rf"{PROG_ID}\shell\open\command", command, "uninsdeletekey"),
        _registry(
            application,
            f'ValueType: string; ValueName: "FriendlyAppName"; ValueData: "{APP_NAME}"',
            "uninsdeletekey",
        ),
        _registry(rf"{application}\shell\open\command", command, "uninsdeletekey"),
    ]
    for suffix, *_ in DOCUMENT_TYPES:
        lines.append(
            _registry(
                rf"{application}\SupportedTypes",
                f'ValueType: string; ValueName: "{suffix}"; ValueData: ""',
                "uninsdeletekey",
            )
        )
        lines.append(
            _registry(
                rf"{suffix}\OpenWithProgids",
                # Inno's "none" creates only a key. Explorer accepts an empty REG_SZ.
                f'ValueType: string; ValueName: "{PROG_ID}"; ValueData: ""',
                "uninsdeletevalue",
            )
        )
    return lines


def plist_document_types() -> list[dict[str, object]]:
    """Describe the bundle as an alternate handler for each document type."""
    return [
        {
            "CFBundleTypeName": suffix[1:].upper(),
            "CFBundleTypeExtensions": [suffix[1:]],
            "CFBundleTypeRole": role,
            "LSItemContentTypes": [uti],
            "LSHandlerRank": "Alternate",
        }
        for suffix, _, uti, role in DOCUMENT_TYPES
    ]
