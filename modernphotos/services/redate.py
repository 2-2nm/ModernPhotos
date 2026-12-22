import hashlib
import io
import json
import os
import random
import sqlite3
import struct
import zlib
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

from ..config import media_index_path
from ..filesystem import write_atomic
from ..npi.container import read_payload, read_record, write_npi
from ..npi.formats import is_npi_path
from ..npi.imaging import inspect_image
from ..npi.video import read_video_facts

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
EXIF_DATE_TAGS = (36867, 36868, 306)
EXIF_IFD = 0x8769


class RedateSkipped(Exception):
    pass


class RedateKept(Exception):
    pass


def random_times(count: int, first: datetime, last: datetime, hours: tuple[int, int] | None) -> list[float]:
    low, high = hours if hours else (0, 24 * 60 - 1)
    days = (last.date() - first.date()).days
    stamps = []
    for _ in range(count):
        day = datetime.combine(first.date(), datetime.min.time()) + timedelta(days=random.randint(0, days))
        seconds = random.randint(low * 60, high * 60 + 59)
        stamps.append((day + timedelta(seconds=seconds)).timestamp())
    return stamps


def plan(items: list, first: datetime, last: datetime, hours, keep_order: bool) -> list[tuple]:
    stamps = random_times(len(items), first, last, hours)
    if keep_order:
        items = sorted(items, key=lambda item: (item.sort_time, item.name.lower()))
        stamps.sort()
    return list(zip(items, stamps))


def _date_slots(data: bytes) -> list[tuple[int, str]]:
    try:
        from PIL import Image

        with Image.open(io.BytesIO(data)) as image:
            exif = image.getexif()
            values = [exif.get_ifd(EXIF_IFD).get(tag) for tag in EXIF_DATE_TAGS] + [exif.get(306)]
    except (OSError, ValueError, SyntaxError):
        return []
    return _find(data, values)


def _find(data: bytes, values: list) -> list[tuple[int, str]]:
    slots = []
    for text in {str(value).strip("\x00 ")[:19] for value in values if value}:
        needle = text.encode("ascii", "ignore")
        start = data.find(needle) if len(needle) == 19 else -1
        while start >= 0:
            slots.append((start, text))
            start = data.find(needle, start + 19)
    return slots


def _fix_png_checksums(data: bytearray) -> None:
    if not data.startswith(PNG_SIGNATURE):
        return
    position = len(PNG_SIGNATURE)
    while position + 12 <= len(data):
        length = struct.unpack_from(">I", data, position)[0]
        end = position + 8 + length
        if data[position + 4:position + 8] == b"eXIf" and end + 4 <= len(data):
            struct.pack_into(">I", data, end, zlib.crc32(data[position + 4:end]))
        position = end + 4


def _patch(data: bytes, changes: list) -> bytes:
    out = bytearray(data)
    for offset, text in changes:
        current = bytes(out[offset:offset + 19])
        if len(current) == 19 and current[4:5] == b":" and current[13:14] == b":":
            out[offset:offset + 19] = text.encode("ascii")
    _fix_png_checksums(out)
    return bytes(out)


class UndoStore:
    def __init__(self):
        self._path = media_index_path().with_name("date-undo.db")
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._run("CREATE TABLE IF NOT EXISTS original (path TEXT PRIMARY KEY, data TEXT NOT NULL)")

    def _run(self, sql: str, values: tuple = ()) -> list:
        with closing(sqlite3.connect(self._path)) as connection, connection:
            return connection.execute(sql, values).fetchall()

    def remember(self, path: Path, data: dict) -> None:
        self._run("INSERT OR IGNORE INTO original VALUES (?, ?)", (str(path), json.dumps(data)))

    def load(self, path: Path) -> dict | None:
        rows = self._run("SELECT data FROM original WHERE path = ?", (str(path),))
        return json.loads(rows[0][0]) if rows else None

    def forget(self, path: Path) -> None:
        self._run("DELETE FROM original WHERE path = ?", (str(path),))

    def paths(self) -> set[str]:
        return {row[0] for row in self._run("SELECT path FROM original")}


def _rewrite_npi(path: Path, record, payload: bytes, exif: bytes, mtime_ns: int, taken_at) -> None:
    meta = replace(record.meta, mtime_ns=mtime_ns, taken_at=taken_at, sha256=hashlib.sha256(payload).hexdigest())
    write_npi(path, meta, exif, record.icc, record.thumbnail, payload)


def apply_date(item, stamp: float, store: UndoStore, skip_exif: bool = False) -> None:
    path = item.path
    text = datetime.fromtimestamp(stamp).strftime("%Y:%m:%d %H:%M:%S")
    file_times = path.stat()
    origin = {"mtime_ns": file_times.st_mtime_ns}

    if is_npi_path(path):
        record = read_record(path)
        if skip_exif and record.meta.taken_at is not None:
            raise RedateKept
        payload = read_payload(path, record)
        slots = _date_slots(payload)
        exif_slots = _find(record.exif, [value for _, value in slots])
        origin.update(meta_mtime_ns=record.meta.mtime_ns, taken_at=record.meta.taken_at,
                      slots=slots, exif_slots=exif_slots)
        store.remember(path, origin)
        _rewrite_npi(path, record, _patch(payload, [(at, text) for at, _ in slots]),
                     _patch(record.exif, [(at, text) for at, _ in exif_slots]), int(stamp * 1e9), stamp)
    elif item.is_video:
        if read_video_facts(path)[2] is not None:
            raise RedateSkipped("video with an internal date")
        store.remember(path, origin)
    else:
        data = path.read_bytes()
        if skip_exif and inspect_image(data).taken_at is not None:
            raise RedateKept
        slots = _date_slots(data)
        origin["slots"] = slots
        if slots:
            patched = _patch(data, [(at, text) for at, _ in slots])
            if inspect_image(patched).taken_at is None:
                raise RedateSkipped("unreadable EXIF date")
            store.remember(path, origin)
            write_atomic(path, patched)
        else:
            if inspect_image(data).taken_at is not None:
                raise RedateSkipped("unsupported EXIF date")
            store.remember(path, origin)
    os.utime(path, (stamp, stamp))


def restore_date(item, store: UndoStore) -> None:
    path = item.path
    origin = store.load(path)
    if origin is None:
        raise RedateSkipped("nothing to undo")
    if is_npi_path(path):
        record = read_record(path)
        _rewrite_npi(path, record, _patch(read_payload(path, record), origin["slots"]),
                     _patch(record.exif, origin["exif_slots"]), origin["meta_mtime_ns"], origin["taken_at"])
    elif origin.get("slots"):
        write_atomic(path, _patch(path.read_bytes(), origin["slots"]))
    os.utime(path, ns=(path.stat().st_atime_ns, origin["mtime_ns"]))
    store.forget(path)
