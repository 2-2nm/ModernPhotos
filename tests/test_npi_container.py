import hashlib
import struct
from pathlib import Path

import pytest
from PIL import Image

from modernphotos.cli import main
from modernphotos.npi import (
    NpiFormatError,
    NpiMeta,
    pack_file,
    read_image_bytes,
    read_meta,
    read_record,
    unpack_file,
    upgrade_npi,
    verify_npi,
    write_npi,
)
from modernphotos.npi import container


def _jpeg(path: Path) -> bytes:
    Image.effect_noise((120, 90), 60).convert("RGB").save(path, "JPEG")
    return path.read_bytes()


def _write_legacy(path: Path, meta: NpiMeta, exif: bytes, icc: bytes, thumbnail: bytes, payload: bytes) -> None:
    """What the app wrote before NPI2: readable JSON and the image bytes, untouched."""
    raw = meta.to_json()
    header = container.HEADER_V1.pack(b"NPI1", 1, 0, len(raw), len(exif), len(icc), len(thumbnail), len(payload))
    path.write_bytes(header + raw + exif + icc + thumbnail + payload)


def test_new_files_hide_name_metadata_and_image_header(tmp_path):
    source = tmp_path / "eb_ody.av_secret_name.jpg"
    original = _jpeg(source)
    packed = tmp_path / "1.npi"
    meta = pack_file(source, packed)
    raw = packed.read_bytes()
    assert raw[:4] == b"NPI2"
    for needle in (b"original_name", b"eb_ody", b"sha256", b"format_code", b"width", b"height", b"mtime_ns", meta.sha256.encode()):
        assert needle not in raw
    assert b"\xff\xd8\xff" not in raw[:64] and b"JFIF" not in raw[:64]
    assert original[:64] not in raw
    assert read_meta(packed) == meta
    assert read_image_bytes(packed) == original
    verify_npi(packed)


def test_every_write_uses_a_fresh_nonce(tmp_path):
    source = tmp_path / "a.jpg"
    _jpeg(source)
    first, second = tmp_path / "1.npi", tmp_path / "2.npi"
    pack_file(source, first)
    pack_file(source, second)
    assert first.read_bytes()[4:20] != second.read_bytes()[4:20]
    assert first.read_bytes()[20:] != second.read_bytes()[20:]


def test_unpack_restores_the_original(tmp_path):
    source = tmp_path / "pic.jpg"
    original = _jpeg(source)
    packed = tmp_path / "x.npi"
    pack_file(source, packed)
    restored = unpack_file(packed, tmp_path / "out")
    assert restored.name == "pic.jpg"
    assert restored.read_bytes() == original


def test_multi_block_payload_round_trips(tmp_path):
    payload = bytes(range(256)) * (3 * container._BLOCK // 256 + 7)
    meta = NpiMeta(1, "big.jpg", 1, len(payload), 1, 1, hashlib.sha256(payload).hexdigest())
    path = tmp_path / "big.npi"
    write_npi(path, meta, b"exif", b"", b"thumb", payload)
    record = read_record(path)
    assert (record.exif, record.icc, record.thumbnail) == (b"exif", b"", b"thumb")
    assert container.read_payload(path, record) == payload
    verify_npi(path)


def test_legacy_npi1_still_reads_and_upgrades(tmp_path):
    source = tmp_path / "old.jpg"
    original = _jpeg(source)
    meta = NpiMeta(1, "old.jpg", 5, len(original), 120, 90, hashlib.sha256(original).hexdigest())
    legacy = tmp_path / "old.npi"
    _write_legacy(legacy, meta, b"E", b"", b"T", original)
    assert b"original_name" in legacy.read_bytes()
    record = read_record(legacy)
    assert record.version == 1 and record.meta == meta and record.thumbnail == b"T"
    assert read_image_bytes(legacy) == original
    verify_npi(legacy)

    assert upgrade_npi(legacy) is True
    raw = legacy.read_bytes()
    assert raw[:4] == b"NPI2" and b"original_name" not in raw and original[:32] not in raw
    upgraded = read_record(legacy)
    assert upgraded.version == 2 and upgraded.meta == meta
    assert (upgraded.exif, upgraded.icc, upgraded.thumbnail) == (b"E", b"", b"T")
    assert read_image_bytes(legacy) == original
    assert upgrade_npi(legacy) is False


def test_cli_upgrade_folder(tmp_path, capsys):
    source = tmp_path / "a.jpg"
    original = _jpeg(source)
    meta = NpiMeta(1, "a.jpg", 5, len(original), 120, 90, hashlib.sha256(original).hexdigest())
    legacy = tmp_path / "files" / "1.npi"
    legacy.parent.mkdir()
    _write_legacy(legacy, meta, b"", b"", b"T", original)
    assert main(["upgrade", str(legacy.parent)]) == 0
    assert "upgraded: 1" in capsys.readouterr().out
    assert legacy.read_bytes()[:4] == b"NPI2"


def test_garbage_and_future_versions_are_rejected(tmp_path):
    path = tmp_path / "bad.npi"
    path.write_bytes(b"NOPE" + bytes(64))
    with pytest.raises(NpiFormatError, match="Not an NPI file"):
        read_record(path)
    path.write_bytes(b"NPI9" + bytes(64))
    with pytest.raises(NpiFormatError, match="Unsupported"):
        read_record(path)


def test_tampering_with_scrambled_metadata_is_detected(tmp_path):
    source = tmp_path / "a.jpg"
    _jpeg(source)
    packed = tmp_path / "a.npi"
    pack_file(source, packed)
    raw = bytearray(packed.read_bytes())
    raw[20 + container.LENGTHS.size + 5] ^= 0xFF  # inside the scrambled JSON
    packed.write_bytes(bytes(raw))
    with pytest.raises(NpiFormatError):
        read_record(packed)
