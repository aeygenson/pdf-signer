"""Expose the OS-neutral share interface."""

from .model import ShareChoice, ShareResult, ShareTarget, TargetId
from .service import ShareService

__all__ = ["ShareChoice", "ShareResult", "ShareService", "ShareTarget", "TargetId"]
