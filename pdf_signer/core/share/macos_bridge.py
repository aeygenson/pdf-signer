"""Isolate the optional PyObjC bridge and its main-thread AppKit calls."""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from threading import Event, current_thread, main_thread
from types import ModuleType
from typing import Any, Final, Protocol, cast
from uuid import uuid4

_log = logging.getLogger(__name__)
MAIL_SERVICE: Final = "com.apple.share.Mail.compose"
_NAMED: Final = (
    MAIL_SERVICE,
    "com.apple.share.Messages.window",
    "com.apple.share.AirDrop.send",
)
_DISPATCH_TIMEOUT: Final = 5.0


@dataclass(frozen=True, slots=True)
class ShareService:
    """Describe a native service choice."""

    id: str
    title: str


class MacBridge(Protocol):
    """Expose native operations without leaking Cocoa types."""

    def default_mail_bundle(self) -> str | None:
        """Return the bundle identifier of the default mail handler."""
        ...

    def services(self, path: Path) -> list[ShareService]:
        """Discover services able to share the file."""
        ...

    def mail_usable(self, path: Path) -> bool:
        """Check whether Apple Mail can compose with the file."""
        ...

    def perform(self, service_id: str, path: Path, subject: str | None) -> bool:
        """Start the chosen service and report whether its call completed."""
        ...

    def pasteboard_files(self) -> list[Path]:
        """Read file URLs on the general pasteboard."""
        ...


def _on_main[Result](
    call_after: Callable[[Callable[[], None]], None],
    operation: Callable[[], Result],
    *,
    fallback: Result,
) -> Result:
    done = Event()
    cancelled = Event()
    result = fallback

    def invoke() -> None:
        nonlocal result
        if cancelled.is_set():
            return
        try:
            result = operation()
        except Exception:  # noqa: BLE001  # PY-ERR-2: Isolate untyped native failures at the dispatch boundary.
            _log.exception("macOS share operation failed", exc_info=False)
        finally:
            done.set()

    if current_thread() is main_thread():
        invoke()
        return result
    try:
        call_after(invoke)
    except Exception:  # noqa: BLE001  # PY-ERR-2: Native scheduling failure is reported to the worker.
        _log.exception("Could not schedule macOS share operation", exc_info=False)
        return fallback
    if not done.wait(_DISPATCH_TIMEOUT):
        cancelled.set()
        _log.warning("Timed out waiting for macOS share operation")
        return fallback
    return result


class _CocoaBridge:
    def __init__(
        self, appkit: ModuleType, helper: ModuleType, objc_error: type[Exception]
    ) -> None:
        self._appkit = appkit
        self._call_after: Callable[[Callable[[], None]], None] = helper.callAfter
        self._discovery_errors = (
            AttributeError,
            RuntimeError,
            TypeError,
            ValueError,
            objc_error,
        )
        # Native service objects are created and used only on the main thread.
        self._services: dict[str, Any] = {}

    def _file_url(self, path: Path) -> Any:  # noqa: ANN401  # PY-TYPE-3: Untyped NSURL boundary.
        return self._appkit.NSURL.fileURLWithPath_(str(path))

    def default_mail_bundle(self) -> str | None:
        """Resolve the mail handler without opening it."""
        # Empty identifies a failed lookup, distinct from a missing mail handler.
        return _on_main(
            self._call_after, self._default_mail_bundle, fallback=cast("str | None", "")
        )

    def _default_mail_bundle(self) -> str | None:
        appkit = self._appkit
        url = appkit.NSWorkspace.sharedWorkspace().URLForApplicationToOpenURL_(
            appkit.NSURL.URLWithString_("mailto:")
        )
        if url is None:
            return None
        if bundle := appkit.NSBundle.bundleWithURL_(url):
            identifier = bundle.bundleIdentifier()
            if identifier:
                return str(identifier)
        return ""

    def services(self, path: Path) -> list[ShareService]:
        """Discover available sharing extensions on the main thread."""
        return _on_main(self._call_after, lambda: self._discover(path), fallback=[])

    def _discover(self, path: Path) -> list[ShareService]:
        self._services.clear()
        items = [self._file_url(path)]
        factory = self._appkit.NSSharingService
        try:
            services = factory.sharingServicesForItems_(items)
        except self._discovery_errors:
            _log.debug("Using named macOS share services")
            services = None
        if not services:
            services = [
                service
                for name in _NAMED
                if (service := factory.sharingServiceNamed_(name)) is not None
                and service.canPerformWithItems_(items)
            ]
        choices = []
        labels: set[str] = set()
        for service in services:
            title = str(service.title() or "").strip()
            if not title:
                continue
            label, index = title, 2
            while label in labels:
                label = f"{title} ({index})"
                index += 1
            labels.add(label)
            # An old menu choice must never resolve to a newly discovered object.
            identifier = uuid4().hex
            self._services[identifier] = service
            choices.append(ShareService(identifier, label))
        return choices

    def mail_usable(self, path: Path) -> bool:
        """Check whether the named Apple Mail service accepts the file."""
        return _on_main(
            self._call_after, lambda: self._mail_usable(path), fallback=False
        )

    def _mail_usable(self, path: Path) -> bool:
        service = self._appkit.NSSharingService.sharingServiceNamed_(MAIL_SERVICE)
        return service is not None and bool(
            service.canPerformWithItems_([self._file_url(path)])
        )

    def perform(self, service_id: str, path: Path, subject: str | None) -> bool:
        """Start sharing without waiting for user interaction."""
        return _on_main(
            self._call_after,
            lambda: self._perform(service_id, path, subject),
            fallback=False,
        )

    def _perform(self, service_id: str, path: Path, subject: str | None) -> bool:
        service = (
            self._appkit.NSSharingService.sharingServiceNamed_(MAIL_SERVICE)
            if service_id == MAIL_SERVICE and subject is not None
            else self._services.get(service_id)
        )
        items = [self._file_url(path)]
        if service is None or not service.canPerformWithItems_(items):
            return False
        if subject is not None:
            service.setSubject_(subject)
        service.performWithItems_(items)
        return True

    def pasteboard_files(self) -> list[Path]:
        """Read the file URL objects written by desktop applications."""
        return _on_main(self._call_after, self._pasteboard_files, fallback=[])

    def _pasteboard_files(self) -> list[Path]:
        appkit = self._appkit
        urls = appkit.NSPasteboard.generalPasteboard().readObjectsForClasses_options_(
            [appkit.NSURL], {appkit.NSPasteboardURLReadingFileURLsOnlyKey: True}
        )
        return [Path(str(path)) for url in urls or () if (path := url.path())]


def system_bridge() -> MacBridge | None:
    """Load the native bridge only on the macOS backend path."""
    try:
        objc = import_module("objc")
        appkit = import_module("AppKit")
        helper = import_module("PyObjCTools.AppHelper")
    except ImportError, OSError:
        _log.warning("PyObjC unavailable for macOS sharing")
        return None
    return _CocoaBridge(appkit, helper, objc.error)
