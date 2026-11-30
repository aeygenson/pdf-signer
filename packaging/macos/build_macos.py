"""Build the Apple Silicon application and disk image."""

import platform
import plistlib
import shutil
import sys
from pathlib import Path

from bundle_build import (
    OUT,
    bundle_size,
    freezer_args,
    prepare_output,
    report_sizes,
    run,
    verify_resources,
)
from doctypes import (
    APP_NAME,
    BUNDLE_ID,
    EXE_NAME,
    ROOT,
    app_version,
    plist_document_types,
)
from icons import render_pngs, write_icns


def pyinstaller_argv(out: Path, icon: Path) -> list[str]:
    """Return the macOS freezer command with Apple Event emulation disabled."""
    return [
        *freezer_args(out, APP_NAME, icon),
        "--target-arch",
        "arm64",
        "--osx-bundle-identifier",
        BUNDLE_ID,
        "--hidden-import",
        "AppKit",
        "--hidden-import",
        "PyObjCTools.AppHelper",
        str(ROOT / "packaging/launcher.py"),
    ]


def patch_info_plist(plist_path: Path) -> None:
    """Set the bundle's document types and metadata."""
    with plist_path.open("rb") as stream:
        info = plistlib.load(stream)
    info.update(
        CFBundleExecutable=EXE_NAME,
        CFBundleDocumentTypes=plist_document_types(),
        CFBundleShortVersionString=app_version(),
        CFBundleVersion=app_version(),
        LSMinimumSystemVersion="14.4",
        NSHighResolutionCapable=True,
        NSAppleEventsUsageDescription=(
            "PDF Signer asks Word or Pages to convert a document to PDF."
        ),
    )
    with plist_path.open("wb") as stream:
        plistlib.dump(info, stream)


def verify_arches(arches: str) -> None:
    """Require an arm64-only executable."""
    if arches.split() != ["arm64"]:
        raise ValueError(f"Expected an arm64-only executable, got {arches.strip()!r}")


def verify_bundle(app_dir: Path) -> None:
    """Check resources, uncompressed size and the executable architecture."""
    contents = app_dir / "Contents"
    verify_resources(contents / "Frameworks")
    bundle_size(app_dir)
    executable = contents / "MacOS" / EXE_NAME
    verify_arches(run(["/usr/bin/lipo", "-archs", str(executable)]))


def adhoc_sign(app_dir: Path) -> None:
    """Restore the local code signature after editing bundle metadata."""
    run(["/usr/bin/codesign", "--force", "--deep", "--sign", "-", str(app_dir)])
    run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(app_dir)])


def make_dmg(app: Path, artifact: Path) -> None:
    """Put the signed bundle next to an Applications shortcut in a disk image."""
    staging = artifact.parent / "dmg-staging"
    staging.mkdir()
    shutil.copytree(app, staging / app.name, symlinks=True)
    (staging / "Applications").symlink_to("/Applications", target_is_directory=True)
    run(
        [
            "/usr/bin/hdiutil",
            "create",
            "-volname",
            APP_NAME,
            "-srcfolder",
            str(staging),
            "-ov",
            "-format",
            "UDZO",
            str(artifact),
        ]
    )


def build(out: Path = OUT) -> None:
    """Freeze an arm64 app, update its metadata, and create the DMG."""
    if sys.platform != "darwin" or platform.machine() != "arm64":
        raise ValueError("The macOS disk image requires an Apple Silicon build host")
    prepare_output(out)
    icon = out / "pdf-signer.icns"
    write_icns(
        render_pngs(ROOT / "packaging/pdf-signer.svg", (32, 64, 128, 256, 512, 1024)),
        icon,
    )
    sys.stdout.write(run(pyinstaller_argv(out, icon)))
    app = out / "dist" / f"{APP_NAME}.app"
    executables = app / "Contents/MacOS"
    (executables / APP_NAME).rename(executables / EXE_NAME)
    patch_info_plist(app / "Contents/Info.plist")
    verify_bundle(app)
    adhoc_sign(app)
    artifact = out / f"PDF-Signer-{app_version()}-macos-arm64.dmg"
    make_dmg(app, artifact)
    report_sizes(app, artifact)


if __name__ == "__main__":
    build()
