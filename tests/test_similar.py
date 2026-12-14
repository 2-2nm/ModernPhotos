import io
import random
import sqlite3
from pathlib import Path

from PIL import Image, ImageDraw

from modernphotos.services import similar
from modernphotos.services.scanner import MediaItem
from modernphotos.services.similar import SimilarStore


def _picture(seed: int, size: int = 320) -> Image.Image:
    rng = random.Random(seed)
    image = Image.new("RGB", (size, size), (rng.randrange(256), rng.randrange(256), rng.randrange(256)))
    draw = ImageDraw.Draw(image)
    for _ in range(40):
        x, y = rng.randrange(size), rng.randrange(size)
        w, h = rng.randrange(20, 120), rng.randrange(20, 120)
        draw.rectangle((x, y, x + w, y + h), fill=(rng.randrange(256), rng.randrange(256), rng.randrange(256)))
    return image


def _encode(image: Image.Image, format_name: str = "WEBP", **options) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format_name, **options)
    return buffer.getvalue()


def _item(path: Path, width: int = 320, height: int = 320) -> MediaItem:
    stat = path.stat()
    return MediaItem(path, path.name, False, stat.st_size, 0.0, "JPEG", width, height, stat.st_mtime_ns, stat.st_size)


def test_resized_and_resaved_copy_is_close_but_other_picture_is_far():
    original = _picture(1)
    resaved = original.resize((160, 160), Image.Resampling.LANCZOS)
    first = similar.dhash(_encode(original))
    second = similar.dhash(_encode(resaved, "JPEG", quality=60))
    other = similar.dhash(_encode(_picture(2)))
    assert first is not None and second is not None and other is not None
    assert similar.distance(first, second) <= similar.threshold_for(1)
    assert similar.distance(first, other) > similar.threshold_for(2)


def test_flat_picture_has_no_hash():
    assert similar.dhash(_encode(Image.new("RGB", (64, 64), (10, 10, 10)))) is None
    assert similar.dhash(b"not a picture") is None


def test_scan_groups_similar_photos_and_caches_hashes(tmp_path):
    pictures = {"a.jpg": _picture(1), "b.jpg": _picture(1).resize((200, 200)), "c.jpg": _picture(3)}
    items = []
    for name in pictures:
        path = tmp_path / name
        path.write_bytes(name.encode() * 10)
        items.append(_item(path))
    data = {str(tmp_path / name): _encode(picture) for name, picture in pictures.items()}
    calls = []

    def thumbnail_bytes(item):
        calls.append(item.name)
        return data[str(item.path)]

    store = SimilarStore(tmp_path / "index.db")
    outcome = similar.scan(items, store, thumbnail_bytes, similar.threshold_for(1))
    assert outcome is not None
    assert [sorted(i.name for i in g.items) for g in outcome.result.groups] == [["a.jpg", "b.jpg"]]
    assert len(calls) == 3

    calls.clear()
    again = similar.scan(items, store, thumbnail_bytes, similar.threshold_for(1))
    assert not calls
    assert [g.sha256 for g in again.result.groups] == [g.sha256 for g in outcome.result.groups]


def test_ignored_group_and_ignored_file(tmp_path):
    items, data = [], {}
    for name, seed in (("a.jpg", 1), ("b.jpg", 1), ("c.jpg", 1)):
        path = tmp_path / name
        path.write_bytes(name.encode() * 10)
        items.append(_item(path))
        data[str(path)] = _encode(_picture(seed))
    store = SimilarStore(tmp_path / "index.db")
    first = similar.scan(items, store, lambda item: data[str(item.path)], 8)
    group = first.result.groups[0]
    store.ignore_group(group.sha256)
    assert not similar.scan(items, store, lambda item: data[str(item.path)], 8).result.groups
    store.unignore_group(group.sha256)
    victim = items[0]
    store.ignore_file(str(victim.path), f"{first.hashes[str(victim.path)]:016x}")
    rest = similar.scan(items, store, lambda item: data[str(item.path)], 8).result.groups
    assert [len(g.items) for g in rest] == [2]
    assert victim.path not in [i.path for i in rest[0].items]
    store.reset_ignored()
    assert store.ignored_count() == 0


def test_stop_returns_none(tmp_path):
    path = tmp_path / "a.jpg"
    path.write_bytes(b"x" * 10)
    store = SimilarStore(tmp_path / "index.db")
    assert similar.scan([_item(path)], store, lambda item: None, 8, should_stop=lambda: True) is None


def test_missing_files_are_forgotten(tmp_path):
    path = tmp_path / "a.jpg"
    path.write_bytes(b"x" * 10)
    store = SimilarStore(tmp_path / "index.db")
    item = _item(path)
    store.save_hashes([(str(path), item.mtime_ns, item.file_size, "00000000000000ff")])
    path.unlink()
    store.forget_missing()
    with sqlite3.connect(tmp_path / "index.db") as connection:
        assert connection.execute("SELECT COUNT(*) FROM photo_hash").fetchone()[0] == 0
