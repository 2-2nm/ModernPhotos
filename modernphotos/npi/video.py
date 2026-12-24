"""Video support: metadata for the scanner and a poster frame for the thumbnail.

Both come from the Windows shell (the same source Explorer uses), so no extra codec library is
bundled. Without a shell handler for a format, the video is still listed, just without a thumbnail.
"""

import io
import time
from pathlib import Path

from PIL import Image

from ..config import THUMBNAIL_QUALITY, THUMBNAIL_SIZE
from . import winshell
from .errors import UnsupportedImageError

MIN_PLAUSIBLE_YEAR = 1990  # containers without a real date often say 1904 or 1970
FALLBACK_SIZE = (1920, 1080)  # used when Windows cannot tell the dimensions


def read_video_facts(path) -> tuple[int, int, float | None, float, str]:
    """Return (width, height, taken_at, duration seconds, format label) for a video on disk.

    Zero width and height mean "unreadable" (missing or empty file).
    """
    try:
        if Path(path).stat().st_size == 0:
            return 0, 0, None, 0.0, ""
    except OSError:
        return 0, 0, None, 0.0, ""
    width, height, duration, taken_at = winshell.video_properties(path)
    if width <= 0 or height <= 0:
        width, height = FALLBACK_SIZE
    else:
        # The shell thumbnail is already upright: use it to spot sideways-stored portrait clips
        poster = winshell.thumbnail(path, 96)
        if poster is not None and (poster.height > poster.width) != (height > width):
            width, height = height, width
    if taken_at is not None:
        year = time.gmtime(max(taken_at, 0)).tm_year
        if year < MIN_PLAUSIBLE_YEAR or taken_at > time.time() + 86400:
            taken_at = None
    return width, height, taken_at, duration, Path(path).suffix.lstrip(".").upper()


def is_av1(path) -> bool:
    """True when the start or end of the file names the AV1 codec (MP4 "av01", MKV / WebM "V_AV1")."""
    chunk = 4 * 1024 * 1024
    try:
        with open(path, "rb") as file:
            data = file.read(chunk)
            size = file.seek(0, 2)
            if size > chunk:  # an MP4 may keep its track list at the end
                file.seek(max(chunk, size - chunk))
                data += file.read(chunk)
    except OSError:
        return False
    return b"av01" in data or b"V_AV1" in data


def build_video_thumbnail(source, size: int = THUMBNAIL_SIZE) -> bytes:
    """A WEBP poster frame no larger than `size`, as a gallery thumbnail."""
    image = winshell.thumbnail(source, size)
    if image is None:
        raise UnsupportedImageError("Windows has no thumbnail for this video")
    image.thumbnail((size, size), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, "WEBP", quality=THUMBNAIL_QUALITY, method=4)
    return buffer.getvalue()
