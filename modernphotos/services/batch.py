from collections.abc import Callable
import secrets
from dataclasses import dataclass, field
from pathlib import Path

from ..filesystem import remove_file
from ..npi import (
    NPI_EXTENSION,
    NpiError,
    is_already_restored,
    is_image_path,
    is_npi_path,
    pack_file,
    read_meta,
    restore_target,
    unpack_file,
    verify_npi,
)
from .scanner import iter_media_paths

ProgressCallback = Callable[[int, int], None]
CancelCallback = Callable[[], bool]
StatsCallback = Callable[["BatchResult"], None]

RANDOM_NAME_DIGITS = 8
MAX_RANDOM_NAME_DIGITS = RANDOM_NAME_DIGITS + 4


@dataclass
class BatchResult:
    processed: int = 0
    skipped: int = 0
    failures: list[tuple[Path, str]] = field(default_factory=list)
    cancelled: bool = False


@dataclass
class _Directory:
    """What is already packed in one target folder, read once per run (names on disk can be random)."""

    packed: dict[tuple[str, int, int], Path] = field(default_factory=dict)  # (original name, size, mtime_ns) -> .npi
    stems: set[str] = field(default_factory=set)  # file names without extension, case-folded
    numbered: dict[int, int] = field(default_factory=dict)  # digits -> how many all-digit names have that length


def _load_directory(directory: Path) -> _Directory:
    state = _Directory()
    if not directory.is_dir():
        return state
    for entry in directory.iterdir():
        if not is_npi_path(entry) or not entry.is_file():
            continue
        _register_stem(state, entry)
        try:
            meta = read_meta(entry)
        except (NpiError, OSError):
            continue
        state.packed[(meta.original_name, meta.size, meta.mtime_ns)] = entry
    return state


def _register_stem(state: _Directory, path: Path) -> None:
    stem = path.stem.casefold()
    state.stems.add(stem)
    if stem.isdigit():
        state.numbered[len(stem)] = state.numbered.get(len(stem), 0) + 1


def _target_directory(source: Path, root: Path, destination: Path | None) -> Path:
    if destination is None:
        return source.parent
    return destination / source.parent.relative_to(root)


def _find_packed(state: _Directory, source: Path) -> Path | None:
    stat = source.stat()
    found = state.packed.get((source.name, stat.st_size, stat.st_mtime_ns))
    return found if found is not None and found.is_file() else None


def _original_target(state: _Directory, directory: Path, source: Path) -> Path:
    """photo.npi, else photo.jpg.npi, else photo.jpg (1).npi ..."""
    for stem in (source.stem, source.name):
        if stem.casefold() not in state.stems:
            return directory / (stem + NPI_EXTENSION)
    for index in range(1, 10000):
        stem = f"{source.name} ({index})"
        if stem.casefold() not in state.stems:
            return directory / (stem + NPI_EXTENSION)
    raise FileExistsError(str(directory / (source.name + NPI_EXTENSION)))


def _random_target(state: _Directory, directory: Path) -> Path:
    """A free name of RANDOM_NAME_DIGITS digits (00000000-99999999); a folder that has used them all moves on to one more digit."""
    for digits in range(RANDOM_NAME_DIGITS, MAX_RANDOM_NAME_DIGITS + 1):
        space = 10**digits
        if state.numbered.get(digits, 0) >= space:
            continue
        while True:
            stem = f"{secrets.randbelow(space):0{digits}d}"
            if stem not in state.stems:
                return directory / (stem + NPI_EXTENSION)
    raise FileExistsError(str(directory))


def _pack_one(source: Path, directory: Path, delete_original: bool, random_names: bool, state: _Directory) -> bool:
    directory.mkdir(parents=True, exist_ok=True)
    existing = _find_packed(state, source)
    if existing is not None:
        if delete_original:
            verify_npi(existing)
            remove_file(source)
        return False
    target = _random_target(state, directory) if random_names else _original_target(state, directory, source)
    try:
        meta = pack_file(source, target)
        verify_npi(target)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    _register_stem(state, target)
    state.packed[(meta.original_name, meta.size, meta.mtime_ns)] = target
    if delete_original:
        remove_file(source)
    return True


def _unpack_one(source: Path, directory: Path, delete_npi: bool) -> bool:
    meta = read_meta(source)
    if is_already_restored(meta, restore_target(meta, directory)):
        if delete_npi:
            remove_file(source)
        return False
    unpack_file(source, directory)
    if delete_npi:
        remove_file(source)
    return True


def pack_folder(
    source_dir: Path,
    destination_dir: Path | None = None,
    recursive: bool = True,
    delete_originals: bool = False,
    on_progress: ProgressCallback | None = None,
    should_cancel: CancelCallback | None = None,
    on_stats: StatsCallback | None = None,
    random_names: bool = False,
) -> BatchResult:
    """Pack every image of a folder into .npi files.

    With `random_names` the files on disk are named 00417382.npi, 48213906.npi ...; the original name is kept inside each
    file (and is what the app shows), so unpacking brings it back.
    """
    files = [path for path in iter_media_paths(source_dir, recursive) if is_image_path(path)]
    result = BatchResult()
    directories: dict[Path, _Directory] = {}
    for index, source in enumerate(files, 1):
        if should_cancel is not None and should_cancel():
            result.cancelled = True
            break
        try:
            directory = _target_directory(source, source_dir, destination_dir)
            state = directories.get(directory)
            if state is None:
                state = directories[directory] = _load_directory(directory)
            if _pack_one(source, directory, delete_originals, random_names, state):
                result.processed += 1
            else:
                result.skipped += 1
        except Exception as error:
            result.failures.append((source, str(error)))
        if on_progress is not None:
            on_progress(index, len(files))
        if on_stats is not None:
            on_stats(result)
    return result


def unpack_folder(
    source_dir: Path,
    destination_dir: Path | None = None,
    recursive: bool = True,
    delete_npi: bool = False,
    on_progress: ProgressCallback | None = None,
    should_cancel: CancelCallback | None = None,
    on_stats: StatsCallback | None = None,
) -> BatchResult:
    files = [path for path in iter_media_paths(source_dir, recursive) if is_npi_path(path)]
    result = BatchResult()
    for index, source in enumerate(files, 1):
        if should_cancel is not None and should_cancel():
            result.cancelled = True
            break
        try:
            directory = _target_directory(source, source_dir, destination_dir)
            if _unpack_one(source, directory, delete_npi):
                result.processed += 1
            else:
                result.skipped += 1
        except Exception as error:
            result.failures.append((source, str(error)))
        if on_progress is not None:
            on_progress(index, len(files))
        if on_stats is not None:
            on_stats(result)
    return result


dump_folder = pack_folder  # the old names
restore_folder = unpack_folder
