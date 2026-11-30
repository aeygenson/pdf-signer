"""Run office helper scripts and interpret their status markers."""

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from threading import Event

from pdf_signer.core.convert_types import (
    ConvertCancelled,
    ConvertError,
    ConverterUnavailable,
)
from pdf_signer.core.share.runner import TreeOutcome, run_tree

log = logging.getLogger(__name__)


class HelperStatus(StrEnum):
    """Identify an office helper result."""

    OK = "ok"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


@dataclass(frozen=True, slots=True)
class HelperResult:
    """Record the interpreted status and original process result."""

    status: HelperStatus
    outcome: TreeOutcome
    output: str
    returncode: int | None


def last_line(output: str) -> str:
    """Return the last non-empty line of the helper output."""
    return next(
        (line.strip() for line in reversed(output.splitlines()) if line.strip()), ""
    )


def run_helper(
    argv: Sequence[str],
    env: Mapping[str, str] | None,
    cancel: Event | None,
    timeout: float,
) -> HelperResult:
    """Run the helper in a bounded process tree and read its final status."""
    result = run_tree(argv, env=env, cancel=cancel, timeout=timeout, capture=True)
    status = HelperStatus.FAILED
    if result.outcome is TreeOutcome.CANCELLED:
        status = HelperStatus.CANCELLED
    elif result.outcome is TreeOutcome.TIMEOUT:
        status = HelperStatus.TIMEOUT
    elif result.outcome is TreeOutcome.DONE and result.returncode == 0:
        status = {
            "PDFSIGNER:ok": HelperStatus.OK,
            "PDFSIGNER:unavailable": HelperStatus.UNAVAILABLE,
        }.get(last_line(result.output), HelperStatus.FAILED)
    return HelperResult(status, result.outcome, result.output, result.returncode)


def raise_for(result: HelperResult) -> None:
    """Translate helper failures to conversion control flow."""
    if result.status is HelperStatus.OK:
        return
    if result.status is HelperStatus.UNAVAILABLE:
        raise ConverterUnavailable
    if result.status is HelperStatus.CANCELLED:
        raise ConvertCancelled
    if result.status is HelperStatus.TIMEOUT:
        raise ConvertError("convert.timeout")
    raise ConvertError("convert.failed")
