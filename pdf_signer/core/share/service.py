"""Select a share backend and validate requests against current availability."""

import logging
from collections.abc import Callable
from pathlib import Path
from time import monotonic

from .backends import default_backend
from .macos import MacBackend
from .model import ShareBackend, ShareResult, ShareTarget, TargetId
from .saved_file import SavedFile

_log = logging.getLogger(__name__)


class ShareService:
    """Coordinate discovery and sharing from a serialized worker."""

    def __init__(
        self,
        backend: ShareBackend | None = None,
        clock: Callable[[], float] = monotonic,
        ttl: float = 3.0,
    ) -> None:
        """Configure discovery caching and defer platform probes."""
        self._backend = default_backend() if backend is None else backend
        self._clock = clock
        self._ttl = min(ttl, 5.0)
        self._expires = float("-inf")
        self._targets: list[ShareTarget] = []
        self._target_path: Path | None = None

    def targets(
        self, *, refresh: bool = False, path: Path | None = None
    ) -> list[ShareTarget]:
        """Return available targets, optionally forcing a fresh local probe."""
        backend = self._backend
        mac = isinstance(backend, MacBackend)
        if (
            refresh
            or self._clock() >= self._expires
            or (mac and path != self._target_path)
        ):
            if isinstance(backend, MacBackend):
                targets = backend.targets(path)
                self._target_path = path
            else:
                targets = backend.targets() if backend is not None else []
            hint = next(
                (
                    target.hint_key
                    for target in targets
                    if target.id == TargetId.SHOW_IN_FOLDER
                ),
                None,
            )
            self._targets = [target for target in targets if target.available]
            self._targets.append(
                ShareTarget(
                    TargetId.COPY_FILE, "share.copy_file", available=True, hint_key=hint
                )
            )
            self._expires = self._clock() + self._ttl
        return self._targets.copy()

    def share(
        self,
        target_id: str,
        path: Path,
        choice: str | None = None,
        *,
        saved_file: SavedFile | None = None,
    ) -> ShareResult:
        """Validate a saved file and dispatch its requested share action."""
        current = SavedFile.read(path)
        if current is None or (saved_file is not None and current != saved_file):
            return ShareResult(ok=False, error_key="share.error.file")
        try:
            result = self._dispatch(target_id, path, choice, current)
        except Exception:  # noqa: BLE001  # PY-ERR-2: Guard the backend at the share worker boundary.
            # Backend exceptions can contain paths and full argument lists.
            _log.exception("Share backend failed", exc_info=False)
            result = ShareResult(ok=False, error_key="share.error.failed")
        _log.info("share target=%s ok=%s", target_id, result.ok)
        return result

    def _dispatch(
        self, target_id: str, path: Path, choice: str | None, saved_file: SavedFile
    ) -> ShareResult:
        backend = self._backend
        if isinstance(backend, MacBackend) and target_id == TargetId.SHARE_SHEET:
            # Match the menu's discovery and keep its native services for dispatch.
            targets = self._targets if path == self._target_path else []
        else:
            targets = self.targets(refresh=True, path=saved_file.path)
        target = next((target for target in targets if target.id == target_id), None)
        if target is None:
            return ShareResult(ok=False, error_key="share.error.unavailable")
        if choice is None:
            valid = len(target.choices) < 2
        else:
            valid = any(option.id == choice for option in target.choices)
        if not valid:
            return ShareResult(ok=False, error_key="share.error.unavailable")
        if SavedFile.read(path) != saved_file:
            return ShareResult(ok=False, error_key="share.error.file")
        if target_id == TargetId.COPY_FILE:
            return ShareResult(
                ok=True, copy_file=True, notice_key="share.notice.copied"
            )
        if backend is None:
            return ShareResult(ok=False, error_key="share.error.unavailable")
        return backend.share(target_id, saved_file.path, choice)
