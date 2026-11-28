import logging
from pathlib import Path

import pytest

from pdf_signer.core.share import (
    ShareChoice,
    ShareResult,
    ShareService,
    ShareTarget,
    TargetId,
)


class Backend:
    def __init__(self) -> None:
        self.available = True
        self.fail = False

    def targets(self) -> list[ShareTarget]:
        return [
            ShareTarget(
                "test",
                "share.mail",
                available=self.available,
                choices=(ShareChoice("one", "One"), ShareChoice("two", "Two")),
            )
        ]

    def share(self, target_id: str, path: Path, choice: str | None) -> ShareResult:
        assert target_id == "test"
        assert choice == "two"
        if self.fail:
            raise OSError(str(path))
        return ShareResult(ok=True)


def test_cache_expiry_and_share_refresh(tmp_path: Path) -> None:
    backend = Backend()
    now = 0.0
    service = ShareService(backend, clock=lambda: now, ttl=3)
    path = tmp_path / "private.pdf"
    path.touch()
    assert [target.id for target in service.targets()] == ["test", TargetId.COPY_FILE]
    backend.available = False
    assert [target.id for target in service.targets()] == ["test", TargetId.COPY_FILE]
    assert [target.id for target in service.targets(refresh=True)] == [
        TargetId.COPY_FILE
    ]
    backend.available = True
    now = 4.0
    assert [target.id for target in service.targets()] == ["test", TargetId.COPY_FILE]
    backend.available = False
    assert service.share("test", path, "two").error_key == "share.error.unavailable"


def test_share_validates_file_and_choice_and_redacts_errors(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    backend = Backend()
    service = ShareService(backend)
    path = tmp_path / "private.pdf"
    assert service.share("test", path, "two").error_key == "share.error.file"
    path.touch()
    assert service.share("unknown", path).error_key == "share.error.unavailable"
    assert service.share("test", path, "unknown").error_key == "share.error.unavailable"
    assert service.share("test", path).error_key == "share.error.unavailable"
    assert service.share("test", path, "two").ok
    assert service.share(TargetId.COPY_FILE, path).copy_file
    backend.fail = True
    with caplog.at_level(logging.INFO):
        assert service.share("test", path, "two").error_key == "share.error.failed"
    assert "target=test ok=False" in caplog.text
    assert str(path) not in caplog.text


def test_share_revalidates_after_target_discovery(tmp_path: Path) -> None:
    path = tmp_path / "original.pdf"
    path.touch()
    replacement = tmp_path / "replacement.pdf"
    replacement.write_bytes(b"different file")

    class ReplacingBackend(Backend):
        def targets(self) -> list[ShareTarget]:
            replacement.replace(path)
            return super().targets()

    service = ShareService(ReplacingBackend())
    assert service.share("test", path, "two").error_key == "share.error.file"
