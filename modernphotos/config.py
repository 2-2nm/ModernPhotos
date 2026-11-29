import os
from pathlib import Path

APP_NAME = "ModernPhotos"
LEGACY_APP_NAME = "NpiGallery"  # the name before the rename; only used to carry old data over
APP_TITLE = "Modern Photos"

THUMBNAIL_SIZE = 320
THUMBNAIL_QUALITY = 82

MIN_ROW_HEIGHT = 80
MAX_ROW_HEIGHT = 320
DEFAULT_ROW_HEIGHT = 160
ROW_PRESETS = (("Small", 110), ("Medium", 160), ("Large", 240))
TILE_GAP = 6


def cache_directory() -> Path:
    base = (
        os.environ.get("LOCALAPPDATA")
        or os.environ.get("XDG_CACHE_HOME")
        or str(Path.home() / ".cache")
    )
    directory = Path(base) / APP_NAME
    if not directory.exists():
        _adopt_legacy_directory(Path(base) / LEGACY_APP_NAME, directory)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _adopt_legacy_directory(legacy: Path, target: Path) -> None:
    """Keep the thumbnails and media index of the old cache folder instead of starting over."""
    if not legacy.is_dir():
        return
    try:
        legacy.rename(target)
    except OSError:
        pass  # in use by an old copy of the app: start fresh, the folders are simply scanned again


def thumbnail_database_path() -> Path:
    return cache_directory() / "thumbnails.db"


def media_index_path() -> Path:
    return cache_directory() / "media-index.db"
