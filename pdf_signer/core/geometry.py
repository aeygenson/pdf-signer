"""Convert between canonical PDF points and rotated display coordinates."""

from dataclasses import dataclass

Point = tuple[float, float]
Rect = tuple[float, float, float, float]


@dataclass(frozen=True)
class PageGeometry:
    """Describe a page's unrotated size in PDF points and rotation in degrees."""

    width: float
    height: float
    rotation: int

    def __post_init__(self) -> None:
        """Validate and normalize the rotation to a clockwise quarter turn."""
        if self.rotation % 90:
            raise ValueError("Rotation must be a multiple of 90 degrees")
        object.__setattr__(self, "rotation", self.rotation % 360)

    @property
    def display_size(self) -> Point:
        """Return the width and height in points after rotation."""
        if self.rotation in (90, 270):
            return self.height, self.width
        return self.width, self.height

    def to_display(self, x: float, y: float) -> Point:
        """Rotate a canonical point into display space."""
        match self.rotation:
            case 90:
                return self.height - y, x
            case 180:
                return self.width - x, self.height - y
            case 270:
                return y, self.width - x
        return x, y

    def to_canonical(self, x: float, y: float) -> Point:
        """Map a display point back to unrotated page space."""
        return PageGeometry(*self.display_size, -self.rotation).to_display(x, y)

    def rect_to_display(self, rect: Rect) -> Rect:
        """Rotate a canonical rectangle and reorder its corners."""
        return _rect(self.to_display(*rect[:2]), self.to_display(*rect[2:]))

    def rect_to_canonical(self, rect: Rect) -> Rect:
        """Unrotate a display rectangle and reorder its corners."""
        return _rect(self.to_canonical(*rect[:2]), self.to_canonical(*rect[2:]))


def _rect(first: Point, second: Point) -> Rect:
    x, y = first
    other_x, other_y = second
    return min(x, other_x), min(y, other_y), max(x, other_x), max(y, other_y)


def scale_for(zoom: float, dpr: float) -> float:
    """Convert logical zoom into device pixels per PDF point."""
    return zoom * dpr
