import pytest

from pdf_signer.core.geometry import PageGeometry, Point

# Page 100 wide, 200 tall (PDF points, canonical = unrotated, y down from top-left).
# Expected values worked out by hand: a rotation by R degrees clockwise.
CASES = [
    (0, (100, 200), (10, 20), (10, 20)),
    (90, (200, 100), (10, 20), (180, 10)),
    (180, (100, 200), (10, 20), (90, 180)),
    (270, (200, 100), (10, 20), (20, 90)),
    (360, (100, 200), (10, 20), (10, 20)),
    (-90, (200, 100), (10, 20), (20, 90)),
]


@pytest.mark.parametrize(("rotation", "size", "point", "expected"), CASES)
def test_literal_mapping(
    rotation: int, size: Point, point: Point, expected: Point
) -> None:
    geometry = PageGeometry(100, 200, rotation)
    assert geometry.display_size == size
    assert geometry.to_display(*point) == expected
    assert geometry.to_canonical(*expected) == point


def test_rect_orientation_normalised() -> None:
    geometry = PageGeometry(100, 200, 90)
    assert geometry.rect_to_display((10, 20, 30, 60)) == (140, 10, 180, 30)


def test_bad_rotation() -> None:
    with pytest.raises(ValueError, match="Rotation must be a multiple of 90 degrees"):
        PageGeometry(100, 200, 45)
