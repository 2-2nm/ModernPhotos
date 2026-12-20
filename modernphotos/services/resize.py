"""Resize image: the target size, the resampling and the encoding of the result. No Qt here."""
from __future__ import annotations

import io

from PIL import Image, ImageOps

FORMATS = (("JPG", "jpg"), ("PNG", "png"), ("TIF", "tif"), ("BMP", "bmp"))
MAX_SIDE = 20000
_PIL = {"jpg": "JPEG", "png": "PNG", "tif": "TIFF", "bmp": "BMP"}


def format_of(suffix: str) -> str:
    """The key in FORMATS for a file suffix (".jpeg" -> "jpg"); JPG when it is not one of them."""
    key = suffix.lower().lstrip(".")
    key = {"jpeg": "jpg", "tiff": "tif"}.get(key, key)
    return key if key in _PIL else "jpg"


def target_size(source: tuple[int, int], mode: str, width: float, height: float) -> tuple[int, int]:
    """`mode` is "px" (width and height are pixels) or "pct" (percent of the source)."""
    if mode == "pct":
        return max(1, round(source[0] * width / 100)), max(1, round(source[1] * height / 100))
    return round(width), round(height)


def is_valid(size: tuple[int, int]) -> bool:
    return 1 <= size[0] <= MAX_SIDE and 1 <= size[1] <= MAX_SIDE


def load(path) -> Image.Image:
    """The photo upright (its EXIF turn applied), fully read."""
    with Image.open(path) as opened:
        image = ImageOps.exif_transpose(opened)
        image.load()
    return image


def resized(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    if image.size == size:
        return image
    if image.mode in ("P", "1"):
        image = image.convert("RGBA" if "transparency" in image.info else "RGB")
    return image.resize(size, Image.Resampling.LANCZOS)


def encode(image: Image.Image, fmt: str, quality: int = 80) -> bytes:
    out = io.BytesIO()
    if fmt == "jpg":
        flat = image if image.mode in ("RGB", "L") else image.convert("RGB")
        flat.save(out, "JPEG", quality=quality, optimize=True, exif=image.info.get("exif", b""))
    elif fmt == "bmp":
        image.convert("RGBA" if "A" in image.mode else "RGB").save(out, "BMP")
    elif fmt == "tif":
        try:
            image.save(out, "TIFF", compression="tiff_lzw")
        except (OSError, ValueError):  # no libtiff: still a valid, bigger file
            out = io.BytesIO()
            image.save(out, "TIFF")
    else:
        image.save(out, "PNG")
    return out.getvalue()


def quality_label(quality: int) -> str:
    return "High" if quality >= 75 else "Medium" if quality >= 50 else "Low"
