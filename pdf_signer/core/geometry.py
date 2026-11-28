from dataclasses import dataclass

Point = tuple[float, float]
Rect = tuple[float, float, float, float]


@dataclass(frozen=True)
class PageGeometry:
    width: float
    height: float
    rotation: int

    def __post_init__(self) -> None:
        if self.rotation % 90:
            raise ValueError("Rotation must be a multiple of 90 degrees")
        object.__setattr__(self, "rotation", self.rotation % 360)

    @property
    def display_size(self) -> Point:
        if self.rotation in (90, 270):
            return self.height, self.width
        return self.width, self.height

    def to_display(self, x: float, y: float) -> Point:
        match self.rotation:
            case 90:
                return self.height - y, x
            case 180:
                return self.width - x, self.height - y
            case 270:
                return y, self.width - x
        return x, y

    def to_canonical(self, x: float, y: float) -> Point:
        return PageGeometry(*self.display_size, -self.rotation).to_display(x, y)

    def rect_to_display(self, rect: Rect) -> Rect:
        return _rect(self.to_display(*rect[:2]), self.to_display(*rect[2:]))

    def rect_to_canonical(self, rect: Rect) -> Rect:
        return _rect(self.to_canonical(*rect[:2]), self.to_canonical(*rect[2:]))


def _rect(first: Point, second: Point) -> Rect:
    x, y = first
    a, b = second
    return min(x, a), min(y, b), max(x, a), max(y, b)


def scale_for(zoom: float, dpr: float) -> float:
    return zoom * dpr
