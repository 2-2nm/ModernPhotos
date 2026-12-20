import hashlib
import os
import secrets
import struct
from pathlib import Path
from typing import BinaryIO

from ..filesystem import write_atomic
from .errors import NpiFormatError
from .records import NpiMeta, NpiRecord

# NPI1 (legacy): header, then JSON metadata and the image bytes stored as they are.
# NPI2: magic + a random per-file nonce, then everything else (lengths, metadata, EXIF, ICC,
#       thumbnail, image) XOR-ed with a keystream, so no name, size or image header is readable.
MAGIC_V1 = b"NPI1"
MAGIC_V2 = b"NPI2"
MAGIC = MAGIC_V2
VERSION = 2

HEADER_V1 = struct.Struct("<4sHHIIIIQ")
LENGTHS = struct.Struct("<IIIIQ")  # meta, exif, icc, thumbnail, payload
NONCE_SIZE = 16

# This is obfuscation, not protection: the key ships with the source, so anyone with the app (or this
# file) can unscramble a .npi. It only keeps the contents from being readable in an editor or by a scan.
_KEY = b"modernphotos/npi/v2"
_BLOCK = 1 << 20

_S_LENGTHS, _S_META, _S_EXIF, _S_ICC, _S_THUMB, _S_PAYLOAD = range(6)


def _xor(data: bytes, nonce: bytes, section: int) -> bytes:
    """XOR `data` with a SHAKE-256 keystream; applying it twice gives the data back."""
    if not data:
        return data
    out = bytearray()
    for index, start in enumerate(range(0, len(data), _BLOCK)):
        chunk = data[start:start + _BLOCK]
        seed = _KEY + nonce + struct.pack("<BQ", section, index)
        stream = hashlib.shake_256(seed).digest(len(chunk))
        mixed = int.from_bytes(chunk, "little") ^ int.from_bytes(stream, "little")
        out += mixed.to_bytes(len(chunk), "little")
    return bytes(out)


def _read_exact(stream: BinaryIO, length: int) -> bytes:
    data = stream.read(length)
    if len(data) != length:
        raise NpiFormatError("Unexpected end of file")
    return data


def _read_head(stream: BinaryIO) -> tuple[int, bytes, tuple[int, int, int, int, int]]:
    """Return (version, nonce, (meta, exif, icc, thumbnail, payload) lengths), leaving the stream at the metadata."""
    magic = _read_exact(stream, 4)
    if magic == MAGIC_V2:
        nonce = _read_exact(stream, NONCE_SIZE)
        lengths = LENGTHS.unpack(_xor(_read_exact(stream, LENGTHS.size), nonce, _S_LENGTHS))
        return 2, nonce, lengths
    if magic == MAGIC_V1:
        rest = _read_exact(stream, HEADER_V1.size - 4)
        _magic, version, _flags, meta, exif, icc, thumbnail, payload = HEADER_V1.unpack(magic + rest)
        if version > 1:
            raise NpiFormatError(f"Unsupported NPI version {version}")
        return 1, b"", (meta, exif, icc, thumbnail, payload)
    if magic.startswith(b"NPI"):
        raise NpiFormatError(f"Unsupported NPI version {magic[3:].decode('ascii', 'replace')}")
    raise NpiFormatError("Not an NPI file")


def _section(stream: BinaryIO, length: int, nonce: bytes, section: int) -> bytes:
    data = _read_exact(stream, length)
    return _xor(data, nonce, section) if nonce else data


def _parse_meta(raw: bytes) -> NpiMeta:
    try:
        return NpiMeta.from_json(raw)
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        raise NpiFormatError("Invalid metadata") from error


def write_npi(
    path: Path,
    meta: NpiMeta,
    exif: bytes,
    icc: bytes,
    thumbnail: bytes,
    payload: bytes,
) -> None:
    """Always writes NPI2; the nonce is fresh on every write, so rewriting a file changes all of its bytes."""
    nonce = secrets.token_bytes(NONCE_SIZE)
    meta_raw = meta.to_json()
    lengths = LENGTHS.pack(len(meta_raw), len(exif), len(icc), len(thumbnail), len(payload))
    write_atomic(
        path,
        MAGIC_V2,
        nonce,
        _xor(lengths, nonce, _S_LENGTHS),
        _xor(meta_raw, nonce, _S_META),
        _xor(exif, nonce, _S_EXIF),
        _xor(icc, nonce, _S_ICC),
        _xor(thumbnail, nonce, _S_THUMB),
        _xor(payload, nonce, _S_PAYLOAD),
    )


def read_meta(path: Path) -> NpiMeta:
    with open(path, "rb") as stream:
        _version, nonce, (meta_length, *_rest) = _read_head(stream)
        return _parse_meta(_section(stream, meta_length, nonce, _S_META))


def read_record(path: Path) -> NpiRecord:
    with open(path, "rb") as stream:
        version, nonce, (meta_length, exif_length, icc_length, thumbnail_length, payload_length) = _read_head(stream)
        meta = _parse_meta(_section(stream, meta_length, nonce, _S_META))
        exif = _section(stream, exif_length, nonce, _S_EXIF)
        icc = _section(stream, icc_length, nonce, _S_ICC)
        thumbnail = _section(stream, thumbnail_length, nonce, _S_THUMB)
        offset = stream.tell()
        stream.seek(0, os.SEEK_END)
        if stream.tell() - offset != payload_length:
            raise NpiFormatError("Payload length mismatch")
    return NpiRecord(meta, exif, icc, thumbnail, offset, payload_length, version, nonce)


def read_payload(path: Path, record: NpiRecord) -> bytes:
    with open(path, "rb") as stream:
        stream.seek(record.payload_offset)
        return _section(stream, record.payload_length, record.nonce, _S_PAYLOAD)
