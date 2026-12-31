import os
import tempfile
import threading
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageOps

from ..filesystem import remove_file
from ..npi import is_image_path, is_npi_path, unpack_file
from ..npi.exiftext import exif_to_bytes, drop_orientation
from .batch import BatchResult, CancelCallback, ProgressCallback, StatsCallback, pack_folder
from .parallel import run_parallel
from .scanner import iter_media_paths

QUALITY_HIGH = 95
BYTES_PER_PIXEL = {"JPG": 5, "PNG": 9, "TIFF": 9, "BMP": 9, "WEBP": 21, "HEIC": 24, "AVIF": 29}
_FORMATS = (
    ("JPG", "JPEG", ".jpg"),
    ("PNG", "PNG", ".png"),
    ("WEBP", "WEBP", ".webp"),
    ("HEIC", "HEIF", ".heic"),
    ("AVIF", "AVIF", ".avif"),
    ("TIFF", "TIFF", ".tif"),
    ("BMP", "BMP", ".bmp"),
)
NPI = "NPI"
LOSSY = {"JPG", "WEBP", "HEIC", "AVIF"}
_SAME_SUFFIX = {"JPG": {".jpg", ".jpeg"}, "TIFF": {".tif", ".tiff"}, "HEIC": {".heic", ".heif"}}
_ORIENTATION = 0x0112


@lru_cache(maxsize=1)
def output_formats() -> tuple[str, ...]:
    Image.init()
    return tuple(label for label, codec, _ in _FORMATS if codec in Image.SAVE) + (NPI,)


_names_lock = threading.Lock()


def _free_path(directory: Path, stem: str, suffix: str, reserved: set[str] | None = None) -> Path:
    with _names_lock:
        target = directory / (stem + suffix)
        index = 1
        while target.exists() or (reserved is not None and os.path.normcase(target) in reserved):
            target = directory / f"{stem} ({index}){suffix}"
            index += 1
        if reserved is not None:
            reserved.add(os.path.normcase(target))
    return target


def _memory_cost(path: Path, label: str) -> int:
    try:
        if not is_npi_path(path):
            with Image.open(path) as image:
                return image.width * image.height * BYTES_PER_PIXEL[label]
        return path.stat().st_size * BYTES_PER_PIXEL[label] * 4
    except Exception:
        return 0


def _fit_mode(image: Image.Image, label: str) -> Image.Image:
    if image.mode.startswith(("I", "F")):
        if label in ("PNG", "TIFF"):
            return image
        return image.point(lambda value: value / 256).convert("RGB")
    alpha = image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info
    if label in ("JPG", "BMP"):
        if not alpha:
            return image if image.mode in ("RGB", "L") else image.convert("RGB")
        rgba = image.convert("RGBA")
        flat = Image.new("RGB", rgba.size, "white")
        flat.paste(rgba, mask=rgba.getchannel("A"))
        return flat
    if image.mode in ("RGB", "RGBA"):
        return image
    if image.mode == "CMYK" and label == "TIFF":
        return image
    return image.convert("RGBA" if alpha else "RGB")


def _encode(source: Path, target: Path, label: str, quality: int) -> None:
    codec = next(codec for name, codec, _ in _FORMATS if name == label)
    with Image.open(source) as image:
        if getattr(image, "is_animated", False):
            raise ValueError("animated image, left as it is")
        exif = image.getexif()
        turned = exif.get(_ORIENTATION, 1) != 1
        oriented = ImageOps.exif_transpose(image) if turned else image
        if turned:
            image.close()
        exif.pop(_ORIENTATION, None)
        result = _fit_mode(oriented, label)
        options = {}
        if label in LOSSY:
            options["quality"] = quality
        raw = image.info.get("exif")
        if label == "TIFF" and len(exif):
            exif_to_bytes(exif)
            options["exif"] = exif
        elif label != "BMP" and raw:
            options["exif"] = drop_orientation(raw)
        elif label != "BMP" and len(exif):
            options["exif"] = exif_to_bytes(exif)
        profile = image.info.get("icc_profile")
        if profile and result.mode == image.mode:
            options["icc_profile"] = profile
        result.save(target, codec, **options)
        del oriented, result
    with Image.open(target) as written:
        if label == "JPG":
            written.draft(written.mode, (written.width // 8, written.height // 8))
        written.load()


def _convert_one(
    source: Path, directory: Path, label: str, quality: int, reserved: set[str] | None = None
) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    suffix = next(suffix for name, _, suffix in _FORMATS if name == label)
    with tempfile.TemporaryDirectory() as scratch:
        original = unpack_file(source, Path(scratch)) if is_npi_path(source) else source
        stat = original.stat()
        target = _free_path(directory, original.stem, suffix, reserved)
        partial = target.with_name(target.name + ".part")
        try:
            _encode(original, partial, label, quality)
            os.utime(partial, ns=(stat.st_atime_ns, stat.st_mtime_ns))
            partial.rename(target)
        finally:
            partial.unlink(missing_ok=True)
    return target


def _same_format(path: Path, label: str) -> bool:
    if is_npi_path(path):
        return False
    suffix = next(suffix for fmt, _, suffix in _FORMATS if fmt == label)
    return path.suffix.lower() in _SAME_SUFFIX.get(label, {suffix})


def convert_folder(
    source_dir: Path,
    target: str,
    quality: int = QUALITY_HIGH,
    destination_dir: Path | None = None,
    recursive: bool = True,
    delete_originals: bool = False,
    on_progress: ProgressCallback | None = None,
    should_cancel: CancelCallback | None = None,
    on_stats: StatsCallback | None = None,
) -> BatchResult:
    if target == NPI:
        return pack_folder(
            source_dir, destination_dir, recursive, delete_originals, on_progress, should_cancel, on_stats
        )
    files = [p for p in iter_media_paths(source_dir, recursive) if is_image_path(p) or is_npi_path(p)]
    result = BatchResult()
    reserved = {os.path.normcase(path) for path in files}

    def directory_of(source: Path) -> Path:
        if destination_dir is None:
            return source.parent
        return destination_dir / source.parent.relative_to(source_dir)

    def convert(source: Path) -> Path:
        return _convert_one(source, directory_of(source), target, quality, reserved)

    def cost(source: Path) -> int:
        return _memory_cost(source, target)

    for index, (source, future) in enumerate(run_parallel(files, convert, cost, should_cancel), 1):
        try:
            written = future.result()
            result.processed += 1
            if delete_originals:
                remove_file(source)
                if directory_of(source) == source.parent and _same_format(source, target):
                    written.rename(source)
        except Exception as error:
            result.failures.append((source, str(error)))
        if on_progress is not None:
            on_progress(index, len(files))
        if on_stats is not None:
            on_stats(result)
    result.cancelled = should_cancel is not None and should_cancel() and result.processed < len(files)
    return result


SAMPLES = 8


def estimate_folder(
    source_dir: Path,
    target: str,
    quality: int,
    recursive: bool,
    should_cancel: CancelCallback,
) -> tuple[int, int, int | None] | None:
    files = []
    for path in iter_media_paths(source_dir, recursive):
        if should_cancel():
            return None
        if is_image_path(path) or (target != NPI and is_npi_path(path)):
            try:
                files.append((path.stat().st_size, path))
            except OSError:
                continue
    total = sum(size for size, _ in files)
    if not files or target == NPI:
        return len(files), total, None
    files.sort(key=lambda entry: entry[0])
    count = min(SAMPLES, len(files))
    before = after = 0
    with tempfile.TemporaryDirectory() as scratch:
        for index in range(count):
            if should_cancel():
                return None
            size, path = files[(2 * index + 1) * len(files) // (2 * count)]
            try:
                written = _convert_one(path, Path(scratch), target, quality)
            except Exception:
                continue
            before += size
            after += written.stat().st_size
    if not before:
        return None
    return len(files), total, round(total * after / before)
