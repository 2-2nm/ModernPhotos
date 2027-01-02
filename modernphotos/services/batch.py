from collections.abc import Callable
import secrets
import string
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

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
from .parallel import run_parallel
from .scanner import iter_media_paths

ProgressCallback = Callable[[int, int], None]
CancelCallback = Callable[[], bool]
StatsCallback = Callable[["BatchResult"], None]

RANDOM_NAME_LENGTH = 12
RANDOM_NAME_ALPHABET = string.ascii_lowercase + string.digits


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
    state.stems.add(path.stem.casefold())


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
    """A free name of RANDOM_NAME_LENGTH lowercase letters and digits, always with at least one of each."""
    while True:
        stem = "".join(secrets.choice(RANDOM_NAME_ALPHABET) for _ in range(RANDOM_NAME_LENGTH))
        mixed = not stem.isdigit() and not stem.isalpha()
        if mixed and stem not in state.stems:
            return directory / (stem + NPI_EXTENSION)


@dataclass
class _PackJob:
    source: Path
    state: _Directory | None = None
    target: Path | None = None
    existing: Path | None = None
    error: Exception | None = None


def _pack_one(job: _PackJob, delete_original: bool) -> bool:
    if job.error is not None:
        raise job.error
    if job.existing is not None:
        if delete_original:
            verify_npi(job.existing)
            remove_file(job.source)
        return False
    try:
        pack_file(job.source, job.target)
        verify_npi(job.target)
    except Exception:
        job.target.unlink(missing_ok=True)
        raise
    if delete_original:
        remove_file(job.source)
    return True


def _pack_cost(job: _PackJob) -> int:
    """Rough peak memory: the file's bytes a few times over, plus the decoded picture for the thumbnail."""
    try:
        size = job.source.stat().st_size
        with Image.open(job.source) as image:
            width, height = image.size
    except Exception:
        return 64 * 1024**2
    return size * 4 + width * height * 4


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

    def plan():
        # Runs on the calling thread, so target names are reserved one at a time.
        for source in files:
            job = _PackJob(source)
            try:
                directory = _target_directory(source, source_dir, destination_dir)
                state = directories.get(directory)
                if state is None:
                    state = directories[directory] = _load_directory(directory)
                directory.mkdir(parents=True, exist_ok=True)
                job.state = state
                job.existing = _find_packed(state, source)
                if job.existing is None:
                    job.target = (
                        _random_target(state, directory) if random_names else _original_target(state, directory, source)
                    )
                    _register_stem(state, job.target)
            except Exception as error:
                job.error = error
            yield job

    def pack(job: _PackJob) -> bool:
        return _pack_one(job, delete_originals)

    for index, (job, future) in enumerate(run_parallel(plan(), pack, _pack_cost, should_cancel), 1):
        try:
            if future.result():
                result.processed += 1
            else:
                result.skipped += 1
        except Exception as error:
            if job.target is not None:
                job.state.stems.discard(job.target.stem.casefold())
            result.failures.append((job.source, str(error)))
        if on_progress is not None:
            on_progress(index, len(files))
        if on_stats is not None:
            on_stats(result)
    handled = result.processed + result.skipped + len(result.failures)
    result.cancelled = should_cancel is not None and should_cancel() and handled < len(files)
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
    # Files that restore to the same name stay in one job and run in order, so duplicates are still skipped.
    groups: dict[object, list[Path]] = {}
    for source in files:
        try:
            directory = _target_directory(source, source_dir, destination_dir)
            key: object = (directory, read_meta(source).original_name.casefold())
        except Exception:
            key = source
        groups.setdefault(key, []).append(source)

    def unpack(group: list[Path]) -> list[tuple[Path, bool, str | None]]:
        outcomes = []
        for source in group:
            if should_cancel is not None and should_cancel():
                break
            try:
                directory = _target_directory(source, source_dir, destination_dir)
                outcomes.append((source, _unpack_one(source, directory, delete_npi), None))
            except Exception as error:
                outcomes.append((source, False, str(error)))
        return outcomes

    def cost(group: list[Path]) -> int:
        try:
            return max(source.stat().st_size for source in group) * 4
        except OSError:
            return 64 * 1024**2

    done = 0
    for _group, future in run_parallel(groups.values(), unpack, cost, should_cancel):
        for source, unpacked, error in future.result():
            done += 1
            if error is not None:
                result.failures.append((source, error))
            elif unpacked:
                result.processed += 1
            else:
                result.skipped += 1
            if on_progress is not None:
                on_progress(done, len(files))
            if on_stats is not None:
                on_stats(result)
    result.cancelled = should_cancel is not None and should_cancel() and done < len(files)
    return result


dump_folder = pack_folder  # the old names
restore_folder = unpack_folder