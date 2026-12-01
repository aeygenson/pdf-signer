"""Extract checked image resources on the GUI thread."""

from collections.abc import Iterator
from io import BytesIO
from math import atan2, degrees, isfinite
from typing import Final, TypedDict, cast

import pymupdf
from PIL import Image

from .limits import MAX_IMAGE_BYTES, MAX_IMAGES, Guard
from .model import ImageBlock

_IMAGE_ERRORS: Final = (pymupdf.mupdf.FzErrorBase, OSError, RuntimeError, ValueError)


class _ImageInfo(TypedDict):
    number: int
    bbox: tuple[float, float, float, float]
    transform: tuple[float, float, float, float, float, float]
    width: int
    height: int
    digest: bytes


class _MaskedImage(TypedDict):
    type: int
    number: int
    image: bytes
    mask: bytes | None


def _resource_image(pdf: pymupdf.Document, xref: int) -> tuple[bytes, str] | None:
    image = pdf.extract_image(xref)
    if not image:
        return None
    ext = image["ext"]
    if ext in ("png", "jpeg") and image.get("colorspace", 0) in (1, 3):
        return image["image"], ext
    pixmap = pymupdf.Pixmap(pdf, xref)
    if pixmap.colorspace is None:
        return None
    if pixmap.colorspace.n not in (1, 3):
        pixmap = pymupdf.Pixmap(pymupdf.csRGB, pixmap)
    return pixmap.tobytes("png"), "png"


def _picture(
    encoded: tuple[bytes, str] | None, box: pymupdf.Rect, transform: pymupdf.Matrix
) -> ImageBlock | None:
    if (
        encoded is None
        or box.is_empty
        or not all(isfinite(value) for value in (box.x0, box.y0, box.x1, box.y1))
    ):
        return None
    data, ext = encoded
    angle = round(degrees(atan2(transform.b, transform.a)) / 90) % 4
    flipped = transform.a * transform.d < transform.b * transform.c
    if angle or flipped:
        data, ext = _orient(data, angle, flipped=flipped), "png"
    return ImageBlock(data, ext, box.width, box.height)


def _orient(data: bytes, angle: int, *, flipped: bool) -> bytes:
    turns = (
        None,
        Image.Transpose.ROTATE_270,
        Image.Transpose.ROTATE_180,
        Image.Transpose.ROTATE_90,
    )
    with Image.open(BytesIO(data)) as encoded, BytesIO() as output:
        image = (
            encoded.transpose(Image.Transpose.FLIP_TOP_BOTTOM) if flipped else encoded
        )
        turn = turns[angle]
        if turn is not None:
            image = image.transpose(turn)
        image.save(output, format="PNG")
        return output.getvalue()


def _resource_xrefs(page: pymupdf.Page, guard: Guard) -> dict[bytes, int]:
    xrefs: dict[bytes, int] = {}
    for xref, mask, *_ in page.get_images():
        guard.check()
        if mask:
            continue
        try:
            digest = pymupdf.Pixmap(page.parent, xref).digest
        except _IMAGE_ERRORS:
            continue  # An occurrence with no recoverable resource is counted as skipped.
        xrefs[digest] = xref
    return xrefs


def _rendered_masks(
    page: pymupdf.Page, infos: list[_ImageInfo]
) -> dict[int, _MaskedImage]:
    if not any(info.get("has-mask") for info in infos):
        return {}
    # The text dictionary materializes every image placement, including repeats.
    if (
        len(infos) > MAX_IMAGES
        or sum(info["width"] * info["height"] * 8 for info in infos) > MAX_IMAGE_BYTES
    ):
        return {}
    blocks = cast(
        list[_MaskedImage],
        page.get_text("dict", flags=pymupdf.TEXT_PRESERVE_IMAGES)["blocks"],
    )
    return {
        block["number"]: block
        for block in blocks
        if block["type"] == 1 and block.get("mask")
    }


def _apply_mask(block: _MaskedImage | None) -> tuple[bytes, str] | None:
    if block is None or (mask_data := block["mask"]) is None:
        return None
    with (
        Image.open(BytesIO(block["image"])) as source,
        Image.open(BytesIO(mask_data)) as mask,
        BytesIO() as output,
    ):
        image = source.convert("RGB")
        alpha = mask.convert("L")
        if alpha.size != image.size:
            alpha = alpha.resize(image.size, Image.Resampling.BILINEAR)
        image.putalpha(alpha)
        image.save(output, format="PNG")
        return output.getvalue(), "png"


def pictures(
    page: pymupdf.Page, guard: Guard
) -> Iterator[tuple[pymupdf.Rect, ImageBlock | None]]:
    """Yield image boxes in displayed points and the optional encoded image."""
    infos = cast(list[_ImageInfo], page.get_image_info(hashes=True))
    guard.check()
    xrefs = _resource_xrefs(page, guard)
    masks = _rendered_masks(page, infos)
    for info in infos:
        guard.check()
        box = pymupdf.Rect(info["bbox"]) * page.rotation_matrix
        transform = pymupdf.Matrix(*info["transform"]) * page.rotation_matrix
        try:
            xref = xrefs.get(info["digest"])
            if info.get("has-mask"):
                # Base-pixel hashes cannot identify the correct alpha for each placement.
                encoded = _apply_mask(masks.get(info["number"]))
            else:
                encoded = (
                    _resource_image(page.parent, xref) if xref is not None else None
                )
            image = _picture(encoded, box, transform)
        except _IMAGE_ERRORS:
            image = None  # Undecodable images are counted in the completion message.
        yield box, image
