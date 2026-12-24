"""Thumbnails and video properties from the Windows shell, through ctypes.

Every function returns "nothing" on other systems or when Windows cannot read the file.
"""

import ctypes
import os
import sys
import uuid
from contextlib import contextmanager
from ctypes import wintypes

from PIL import Image

IS_WINDOWS = sys.platform == "win32"


class GUID(ctypes.Structure):
    _fields_ = [("data", ctypes.c_ubyte * 16)]

    def __init__(self, text: str):
        super().__init__()
        self.data[:] = uuid.UUID(text).bytes_le


class PROPERTYKEY(ctypes.Structure):
    _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]


class PROPVARIANT(ctypes.Structure):
    _fields_ = [("vt", ctypes.c_ushort), ("reserved", ctypes.c_ushort * 3),
                ("value", ctypes.c_ulonglong), ("extra", ctypes.c_void_p)]


class SIZE(ctypes.Structure):
    _fields_ = [("cx", wintypes.LONG), ("cy", wintypes.LONG)]


class BITMAP(ctypes.Structure):
    _fields_ = [("type", wintypes.LONG), ("width", wintypes.LONG), ("height", wintypes.LONG),
                ("width_bytes", wintypes.LONG), ("planes", wintypes.WORD), ("bits_pixel", wintypes.WORD),
                ("bits", ctypes.c_void_p)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("width", wintypes.LONG), ("height", wintypes.LONG),
                ("planes", wintypes.WORD), ("bit_count", wintypes.WORD), ("compression", wintypes.DWORD),
                ("size_image", wintypes.DWORD), ("x_ppm", wintypes.LONG), ("y_ppm", wintypes.LONG),
                ("clr_used", wintypes.DWORD), ("clr_important", wintypes.DWORD)]


MEDIA = "64440490-4C8B-11D1-8B70-080036B11A03"
VIDEO = "64440491-4C8B-11D1-8B70-080036B11A03"
ENCODED = "2E4B640D-5019-46D8-8881-55414CC5CAA0"
FILETIME_EPOCH = 116444736000000000  # 1970-01-01 in FILETIME ticks

if IS_WINDOWS:
    _ole32 = ctypes.WinDLL("ole32")
    _shell32 = ctypes.WinDLL("shell32")
    _gdi32 = ctypes.WinDLL("gdi32")
    _user32 = ctypes.WinDLL("user32")
    _ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    _ole32.CoInitializeEx.restype = ctypes.c_long
    _ole32.PropVariantClear.argtypes = [ctypes.c_void_p]
    _shell32.SHCreateItemFromParsingName.argtypes = [
        wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    _shell32.SHCreateItemFromParsingName.restype = ctypes.c_long
    _shell32.SHGetPropertyStoreFromParsingName.argtypes = [
        wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    _shell32.SHGetPropertyStoreFromParsingName.restype = ctypes.c_long
    _gdi32.GetObjectW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p]
    _gdi32.GetDIBits.argtypes = [wintypes.HDC, wintypes.HANDLE, wintypes.UINT, wintypes.UINT,
                                 ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
    _gdi32.DeleteObject.argtypes = [wintypes.HANDLE]
    _user32.GetDC.argtypes = [wintypes.HWND]
    _user32.GetDC.restype = wintypes.HDC
    _user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]


@contextmanager
def _com():
    """COM must be initialised on every thread that uses the shell (thumbnail workers, scanner)."""
    result = _ole32.CoInitializeEx(None, 0x2)
    try:
        yield
    finally:
        if result >= 0:  # a negative result means someone else set up this thread
            _ole32.CoUninitialize()


def _method(obj, index, *argtypes):
    """Method number `index` of a COM object's virtual table."""
    table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    function = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(table[index])
    return lambda *args: function(obj, *args)


def _release(obj) -> None:
    _method(obj, 2)()


def _bitmap_to_image(handle) -> Image.Image | None:
    bitmap = BITMAP()
    if not _gdi32.GetObjectW(handle, ctypes.sizeof(bitmap), ctypes.byref(bitmap)):
        return None
    width, height = bitmap.width, abs(bitmap.height)
    header = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), width, -height, 1, 32)  # top-down BGRA
    pixels = ctypes.create_string_buffer(width * height * 4)
    screen = _user32.GetDC(None)
    try:
        lines = _gdi32.GetDIBits(screen, handle, 0, height, pixels, ctypes.byref(header), 0)
    finally:
        _user32.ReleaseDC(None, screen)
    if lines != height:
        return None
    return Image.frombuffer("RGB", (width, height), pixels.raw, "raw", "BGRX", 0, 1)


def thumbnail(path, size: int) -> Image.Image | None:
    """The shell's thumbnail (a real picture only, never the file type icon)."""
    if not IS_WINDOWS:
        return None
    with _com():
        factory = ctypes.c_void_p()
        iid = GUID("BCC18B79-BA16-442F-80C4-8A59C30C463B")  # IShellItemImageFactory
        if _shell32.SHCreateItemFromParsingName(
                os.path.abspath(path), None, ctypes.byref(iid), ctypes.byref(factory)) < 0:
            return None
        try:
            handle = wintypes.HANDLE()
            get_image = _method(factory, 3, SIZE, ctypes.c_int, ctypes.POINTER(wintypes.HANDLE))
            # SIIGBF_THUMBNAILONLY | SIIGBF_BIGGERSIZEOK
            if get_image(SIZE(size, size), 0x8 | 0x1, ctypes.byref(handle)) < 0:
                return None
            try:
                return _bitmap_to_image(handle)
            finally:
                _gdi32.DeleteObject(handle)
        finally:
            _release(factory)


def _value(store, fmtid: str, pid: int) -> int:
    key = PROPERTYKEY(GUID(fmtid), pid)
    variant = PROPVARIANT()
    get_value = _method(store, 5, ctypes.POINTER(PROPERTYKEY), ctypes.POINTER(PROPVARIANT))
    if get_value(ctypes.byref(key), ctypes.byref(variant)) < 0:
        return 0
    try:
        if variant.vt == 19:  # VT_UI4
            return variant.value & 0xFFFFFFFF
        if variant.vt in (21, 64):  # VT_UI8, VT_FILETIME
            return variant.value
        return 0
    finally:
        _ole32.PropVariantClear(ctypes.byref(variant))


def video_properties(path) -> tuple[int, int, float, float | None]:
    """(width, height, duration seconds, recording time as a Unix timestamp or None)."""
    nothing = (0, 0, 0.0, None)
    if not IS_WINDOWS:
        return nothing
    with _com():
        store = ctypes.c_void_p()
        iid = GUID("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")  # IPropertyStore
        if _shell32.SHGetPropertyStoreFromParsingName(
                os.path.abspath(path), None, 0, ctypes.byref(iid), ctypes.byref(store)) < 0:
            return nothing
        try:
            width = _value(store, VIDEO, 3)
            height = _value(store, VIDEO, 4)
            duration = _value(store, MEDIA, 3) / 10_000_000  # 100 ns units
            encoded = _value(store, ENCODED, 100)
        finally:
            _release(store)
    taken_at = (encoded - FILETIME_EPOCH) / 10_000_000 if encoded > FILETIME_EPOCH else None
    return width, height, duration, taken_at


def video_frame_rate(path) -> float:
    """Frames per second, or 0 when Windows cannot tell."""
    if not IS_WINDOWS:
        return 0.0
    with _com():
        store = ctypes.c_void_p()
        iid = GUID("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")  # IPropertyStore
        if _shell32.SHGetPropertyStoreFromParsingName(
                os.path.abspath(path), None, 0, ctypes.byref(iid), ctypes.byref(store)) < 0:
            return 0.0
        try:
            return _value(store, VIDEO, 6) / 1000  # stored as frames per 1000 seconds
        finally:
            _release(store)