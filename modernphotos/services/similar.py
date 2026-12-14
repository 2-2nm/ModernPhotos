"""Find photos that look alike (resized, re-saved, edited), not only byte-for-byte copies.

Every photo gets a 64-bit difference hash (dHash) of its cached thumbnail: the picture is shrunk to 9x8 grey pixels
and each pixel is compared with its right neighbour. Two photos are "similar" when their hashes differ in at most
`threshold` bits. Hashes live in the same SQLite file as the media index, keyed by path + mtime + size, so a second
scan (or a change of sensitivity) reads no picture again.

A group is built around its best photo (`duplicates.keep_order`): every photo within the threshold of that photo joins
it. Two kinds of "not similar" are remembered: a whole group (by the hashes of its members) and one single photo
(by its own hash).
"""

import hashlib
import io
import os
import sqlite3
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from .duplicates import DuplicateGroup, DuplicateResult, keep_order
from .scanner import MediaItem

HASH_SIDE = 8
MIN_CONTRAST = 8
BATCH = 48
SAVE_EVERY = 64
COMPARE_REPORT_EVERY = 256
LEVELS = (("Strict", 4), ("Balanced", 8), ("Loose", 12))
DEFAULT_LEVEL = 1


@dataclass(frozen=True)
class SimilarOutcome:
    result: DuplicateResult
    items: tuple[MediaItem, ...]
    hashes: dict[str, int]


def threshold_for(level: int) -> int:
    return LEVELS[max(0, min(len(LEVELS) - 1, level))][1]


def dhash(data: bytes) -> int | None:
    """The 64-bit difference hash of an encoded picture; None when it cannot be read or is almost one flat colour."""
    try:
        with Image.open(io.BytesIO(data)) as image:
            grey = image.convert("L").resize((HASH_SIDE + 1, HASH_SIDE), Image.Resampling.BOX)
            pixels = grey.tobytes()
    except (OSError, ValueError, Image.DecompressionBombError):
        return None
    if max(pixels) - min(pixels) < MIN_CONTRAST:
        return None
    bits = 0
    for row in range(HASH_SIDE):
        base = row * (HASH_SIDE + 1)
        for column in range(HASH_SIDE):
            bits = (bits << 1) | (1 if pixels[base + column] > pixels[base + column + 1] else 0)
    return bits


def distance(first: int, second: int) -> int:
    return (first ^ second).bit_count()


def group_signature(values: Iterable[int]) -> str:
    joined = "".join(sorted(f"{value:016x}" for value in values))
    return hashlib.sha1(joined.encode("ascii")).hexdigest()


def _candidates(items: Iterable[MediaItem]) -> list[MediaItem]:
    return [item for item in items if not item.is_video and item.file_size > 0]


class SimilarStore:
    def __init__(self, database: Path):
        self._database = database
        with self._session() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS photo_hash (path TEXT PRIMARY KEY, mtime_ns INTEGER NOT NULL, "
                "file_size INTEGER NOT NULL, hash TEXT NOT NULL)"
            )
            connection.execute("CREATE TABLE IF NOT EXISTS ignored_similar_groups (signature TEXT PRIMARY KEY)")
            connection.execute(
                "CREATE TABLE IF NOT EXISTS ignored_similar_files (path TEXT PRIMARY KEY, hash TEXT NOT NULL)"
            )

    @contextmanager
    def _session(self):
        connection = sqlite3.connect(self._database, timeout=30)
        try:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("PRAGMA synchronous=NORMAL")
            with connection:
                yield connection
        finally:
            connection.close()

    def cached_hashes(self, items: Iterable[MediaItem]) -> dict[str, int]:
        wanted = {str(item.path): (item.mtime_ns, item.file_size) for item in items}
        found: dict[str, int] = {}
        try:
            with self._session() as connection:
                for path, mtime_ns, file_size, value in connection.execute(
                    "SELECT path, mtime_ns, file_size, hash FROM photo_hash"
                ):
                    if wanted.get(path) == (mtime_ns, file_size):
                        found[path] = int(value, 16)
        except (sqlite3.Error, ValueError):
            return {}
        return found

    def save_hashes(self, rows: list[tuple[str, int, int, str]]) -> None:
        if not rows:
            return
        try:
            with self._session() as connection:
                connection.executemany("INSERT OR REPLACE INTO photo_hash VALUES (?,?,?,?)", rows)
        except sqlite3.Error:
            pass

    def forget_missing(self) -> None:
        """Drop the hashes of photos that are no longer on disk."""
        try:
            with self._session() as connection:
                stale = [(path,) for (path,) in connection.execute("SELECT path FROM photo_hash") if not os.path.exists(path)]
                if stale:
                    connection.executemany("DELETE FROM photo_hash WHERE path = ?", stale)
        except sqlite3.Error:
            pass

    def ignored(self) -> tuple[set[str], dict[str, str]]:
        """(signatures of ignored groups, {path: hash} of ignored single photos)."""
        try:
            with self._session() as connection:
                groups = {row[0] for row in connection.execute("SELECT signature FROM ignored_similar_groups")}
                files = dict(connection.execute("SELECT path, hash FROM ignored_similar_files").fetchall())
        except sqlite3.Error:
            return set(), {}
        return groups, files

    def ignored_count(self) -> int:
        groups, files = self.ignored()
        return len(groups) + len(files)

    def ignore_group(self, signature: str) -> None:
        self._write("INSERT OR IGNORE INTO ignored_similar_groups VALUES (?)", (signature,))

    def unignore_group(self, signature: str) -> None:
        self._write("DELETE FROM ignored_similar_groups WHERE signature = ?", (signature,))

    def ignore_file(self, path: str, value: str) -> None:
        self._write("INSERT OR REPLACE INTO ignored_similar_files VALUES (?,?)", (path, value))

    def unignore_file(self, path: str) -> None:
        self._write("DELETE FROM ignored_similar_files WHERE path = ?", (path,))

    def reset_ignored(self) -> None:
        self._write("DELETE FROM ignored_similar_groups")
        self._write("DELETE FROM ignored_similar_files")

    def _write(self, sql: str, parameters: tuple = ()) -> None:
        try:
            with self._session() as connection:
                connection.execute(sql, parameters)
        except sqlite3.Error:
            pass


def build_result(
    items: Iterable[MediaItem],
    hashes: dict[str, int],
    threshold: int,
    ignored_groups: set[str] = frozenset(),
    ignored_files: dict[str, str] | None = None,
    should_stop: Callable[[], bool] = lambda: False,
    progress: Callable[[str, int, int], None] | None = None,
) -> DuplicateResult | None:
    """Group the photos whose hashes are within `threshold` bits; None when stopped part-way."""
    ignored_files = ignored_files or {}
    entries: list[tuple[MediaItem, int]] = []
    for item in _candidates(items):
        key = str(item.path)
        value = hashes.get(key)
        if value is None or ignored_files.get(key) == f"{value:016x}":
            continue
        entries.append((item, value))
    entries.sort(key=lambda entry: keep_order(entry[0]))
    values = [value for _item, value in entries]
    count = len(entries)
    alive = [True] * count
    groups: list[DuplicateGroup] = []
    for index in range(count):
        if not alive[index]:
            continue
        if index % COMPARE_REPORT_EVERY == 0:
            if should_stop():
                return None
            if progress is not None:
                progress("compare", index, count)
        alive[index] = False
        anchor = values[index]
        joined = [
            other
            for other in range(index + 1, count)
            if alive[other] and (anchor ^ values[other]).bit_count() <= threshold
        ]
        if not joined:
            continue
        for other in joined:
            alive[other] = False
        members = [index, *joined]
        signature = group_signature(values[member] for member in members)
        if signature in ignored_groups:
            continue
        groups.append(DuplicateGroup(signature, tuple(entries[member][0] for member in members)))
    groups.sort(key=lambda group: (-len(group.items), group.sha256))
    return DuplicateResult(tuple(groups))


def scan(
    items: list[MediaItem],
    store: SimilarStore,
    thumbnail_bytes: Callable[[MediaItem], bytes | None],
    threshold: int,
    should_stop: Callable[[], bool] = lambda: False,
    progress: Callable[[str, int, int], None] | None = None,
) -> SimilarOutcome | None:
    """Hash the photos that have no valid saved hash, then group them; None when stopped part-way."""
    candidates = _candidates(items)
    hashes = store.cached_hashes(candidates)
    todo = [item for item in candidates if str(item.path) not in hashes]
    total = len(todo)

    def work(item: MediaItem) -> tuple[MediaItem, int | None]:
        try:
            data = thumbnail_bytes(item)
        except Exception:
            return item, None
        return item, dhash(data) if data else None

    pending: list[tuple[str, int, int, str]] = []
    done = 0
    workers = max(2, min(4, (os.cpu_count() or 4) // 2))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for start in range(0, total, BATCH):
            if should_stop():
                store.save_hashes(pending)
                return None
            for item, value in pool.map(work, todo[start : start + BATCH]):
                done += 1
                if value is None:
                    continue
                key = str(item.path)
                hashes[key] = value
                pending.append((key, item.mtime_ns, item.file_size, f"{value:016x}"))
            if len(pending) >= SAVE_EVERY:
                store.save_hashes(pending)
                pending = []
            if progress is not None:
                progress("hash", done, total)
    store.save_hashes(pending)
    store.forget_missing()
    groups, files = store.ignored()
    result = build_result(candidates, hashes, threshold, groups, files, should_stop, progress)
    if result is None:
        return None
    return SimilarOutcome(result, tuple(items), hashes)
