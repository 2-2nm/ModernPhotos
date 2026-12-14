import re
from pathlib import Path

from PIL import Image

from modernphotos.npi import is_npi_path, read_meta, read_record, rename_original, verify_npi
from modernphotos.services.batch import (
    RANDOM_NAME_DIGITS,
    _Directory,
    _random_target,
    pack_folder,
    unpack_folder,
)


def _make(folder: Path, name: str, color=(200, 10, 10)) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    Image.new("RGB", (64, 48), color).save(path, "JPEG" if name.endswith(".jpg") else "PNG")
    return path


def _npi_files(folder: Path) -> list[Path]:
    return sorted(path for path in folder.rglob("*") if path.is_file() and is_npi_path(path))


def test_random_names_keep_the_original_name_inside(tmp_path):
    _make(tmp_path, "one.jpg")
    _make(tmp_path / "sub", "two.jpg", (10, 200, 10))
    _make(tmp_path / "sub", "three.png")
    result = pack_folder(tmp_path, random_names=True)
    assert (result.processed, result.skipped, len(result.failures)) == (3, 0, 0)
    files = _npi_files(tmp_path)
    assert len(files) == 3
    assert all(re.fullmatch(rf"\d{{{RANDOM_NAME_DIGITS}}}", path.stem) for path in files)
    assert {read_meta(path).original_name for path in files} == {"one.jpg", "two.jpg", "three.png"}


def test_packing_again_skips_what_is_already_packed(tmp_path):
    _make(tmp_path, "one.jpg")
    _make(tmp_path, "two.jpg", (10, 200, 10))
    assert pack_folder(tmp_path, random_names=True).processed == 2
    again = pack_folder(tmp_path, random_names=True)
    assert (again.processed, again.skipped) == (0, 2)
    assert len(_npi_files(tmp_path)) == 2
    plain = pack_folder(tmp_path)
    assert (plain.processed, plain.skipped) == (0, 2)


def test_unpack_brings_back_names_and_bytes(tmp_path):
    source = tmp_path / "source"
    original = _make(source, "holiday.jpg")
    before = original.read_bytes()
    packed = tmp_path / "packed"
    restored = tmp_path / "restored"
    assert not pack_folder(source, packed, random_names=True).failures
    assert unpack_folder(packed, restored).processed == 1
    assert (restored / "holiday.jpg").read_bytes() == before


def test_names_without_random_option_are_unchanged(tmp_path):
    _make(tmp_path, "one.jpg")
    pack_folder(tmp_path)
    assert [path.name for path in _npi_files(tmp_path)] == ["one.npi"]


def test_a_full_folder_moves_on_to_more_digits(tmp_path):
    state = _Directory()
    state.numbered[RANDOM_NAME_DIGITS] = 10**RANDOM_NAME_DIGITS  # every name of that length is taken
    target = _random_target(state, tmp_path)
    assert re.fullmatch(rf"\d{{{RANDOM_NAME_DIGITS + 1}}}", target.stem)


def test_rename_changes_only_the_remembered_name(tmp_path):
    source = tmp_path / "source"
    _make(source, "old.jpg")
    packed = tmp_path / "packed"
    pack_folder(source, packed, random_names=True)
    path = _npi_files(packed)[0]
    before = read_record(path)
    meta = rename_original(path, "holiday.jpg")
    assert meta.original_name == "holiday.jpg"
    assert path.exists() and _npi_files(packed) == [path]
    after = read_record(path)
    assert after.meta.original_name == "holiday.jpg"
    assert (after.meta.sha256, after.meta.size) == (before.meta.sha256, before.meta.size)
    assert after.thumbnail == before.thumbnail
    verify_npi(path)
    restored = tmp_path / "restored"
    unpack_folder(packed, restored)
    assert (restored / "holiday.jpg").is_file()
