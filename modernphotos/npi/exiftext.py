from PIL import Image

_SUB_IFDS = (0x8769, 0x8825)


def decode_text(value: str) -> str:
    try:
        return value.encode("latin-1").decode("utf-8")
    except UnicodeError:
        return value


def _keep_text(ifd) -> None:
    for tag in list(ifd):
        value = ifd[tag]
        if isinstance(value, str) and not value.isascii():
            try:
                ifd[tag] = value.encode("latin-1")
            except UnicodeEncodeError:
                ifd[tag] = value.encode("utf-8")


def exif_to_bytes(exif: Image.Exif) -> bytes:
    for pointer in _SUB_IFDS:
        if pointer in exif:
            _keep_text(exif.get_ifd(pointer))
    _keep_text(exif)
    return exif.tobytes()


def drop_orientation(raw: bytes) -> bytes:
    data = bytearray(raw)
    base = 6 if data.startswith(b"Exif\x00\x00") else 0
    order = "little" if data[base : base + 2] == b"II" else "big"

    def number(offset: int, size: int) -> int:
        return int.from_bytes(data[offset : offset + size], order)

    start = base + number(base + 4, 4)
    count = number(start, 2)
    for index in range(count):
        entry = start + 2 + 12 * index
        if number(entry, 2) == 0x0112:
            end = start + 2 + 12 * count + 4
            data[entry:end] = data[entry + 12 : end] + bytes(12)
            data[start : start + 2] = (count - 1).to_bytes(2, order)
            break
    return bytes(data) if base else b"Exif\x00\x00" + bytes(data)
