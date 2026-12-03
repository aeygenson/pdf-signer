"""Bound the dimensions of copied PDF page areas."""

from dataclasses import dataclass
from math import ceil, isfinite, sqrt

TARGET_DPI = 300
MAX_PIXELS = 25_000_000
MAX_EDGE = 12_000


@dataclass(frozen=True, slots=True)
class AreaSize:
    """Describe the chosen raster scale and dimensions."""

    scale: float
    width: int
    height: int
    capped: bool


def fits(width: int, height: int) -> bool:
    """Check both raster limits."""
    return max(width, height) <= MAX_EDGE and width * height <= MAX_PIXELS


def area_size(width_pt: float, height_pt: float) -> AreaSize:
    """Calculate a near-300 dpi size within the configured caps."""
    if not all(isfinite(side) and side > 0 for side in (width_pt, height_pt)):
        raise ValueError("Invalid area dimensions")
    target = TARGET_DPI / 72
    scale = min(
        target,
        sqrt(MAX_PIXELS) / sqrt(width_pt) / sqrt(height_pt),
        MAX_EDGE / max(width_pt, height_pt),
        MAX_PIXELS / max(width_pt, height_pt),
    )
    width, height = max(1, ceil(width_pt * scale)), max(1, ceil(height_pt * scale))
    if not fits(width, height):
        # Reserve one pixel per axis for rounding the continuous dimensions.
        scale *= min(max(1, width - 1) / width, max(1, height - 1) / height)
        width, height = max(1, ceil(width_pt * scale)), max(1, ceil(height_pt * scale))
    return AreaSize(scale, width, height, scale < target)
