from math import ceil

import pytest

from pdf_signer.core import area


def test_target_dpi_and_tiny_area() -> None:
    size = area.area_size(595, 842)
    assert (size.width, size.height) == (ceil(595 * 300 / 72), ceil(842 * 300 / 72))
    assert size.scale == 300 / 72
    assert not size.capped
    tiny = area.area_size(1e-300, 1e-300)
    assert (tiny.width, tiny.height) == (1, 1)


@pytest.mark.parametrize(
    ("width", "height"), [(14_400, 14_400), (14_400, 100), (1e300, 1e300)]
)
def test_caps(width: float, height: float) -> None:
    size = area.area_size(width, height)
    assert size.capped
    assert 0 < size.width * size.height <= area.MAX_PIXELS
    assert max(size.width, size.height) <= area.MAX_EDGE


@pytest.mark.parametrize("bad", [0, -1, float("nan"), float("inf")])
def test_invalid_dimensions(bad: float) -> None:
    with pytest.raises(ValueError, match="Invalid area dimensions"):
        area.area_size(bad, 10)
