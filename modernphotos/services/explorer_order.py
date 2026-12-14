import os
import sys
import uuid
from pathlib import Path

from .scanner import MediaItem

CLSCTX_ALL = 23
COINIT_APARTMENTTHREADED = 2
VT_I4 = 3
SWC_DESKTOP = 8
SWFO_NEEDDISPATCH = 1
SVGIO_ALLVIEW_IN_VIEW_ORDER = 0x80000002
SIGDN_FILESYSPATH = 0x80058000

CLSID_SHELL_WINDOWS = "9BA05972-F6A8-11CF-A442-00A0C90A8F39"
IID_SHELL_WINDOWS = "85CB6900-4D95-11CF-960C-0080C7F4EE85"
IID_SERVICE_PROVIDER = "6D5140C1-7436-11CE-8034-00AA006009FA"
SID_TOP_LEVEL_BROWSER = "4C96BE40-915C-11CF-99D3-00AA004AE837"
IID_SHELL_BROWSER = "000214E2-0000-0000-C000-000000000046"
IID_FOLDER_VIEW = "CDE725B0-CCC9-4519-917E-325D72FAB4CE"
IID_SHELL_ITEM_ARRAY = "B63EA76D-1F85-456F-A19C-48159EFA858B"


def is_supported() -> bool:
    return sys.platform == "win32"


def path_key(path: Path | str) -> str:
    return os.path.normcase(str(path))


def apply_order(items: list[MediaItem], paths: list[str]) -> list[MediaItem]:
    rank = {path_key(path): index for index, path in enumerate(paths)}
    return sorted(items, key=lambda item: rank.get(path_key(item.path), len(rank)))


def view_order(clicked: Path) -> list[str] | None:
    if not is_supported():
        return None
    try:
        return _read_view(path_key(clicked))
    except (OSError, AttributeError, ValueError):
        return None


def _read_view(target: str) -> list[str] | None:
    import ctypes
    from ctypes import wintypes

    ole = ctypes.OleDLL("ole32")
    free = ctypes.WinDLL("ole32").CoTaskMemFree
    free.argtypes = [ctypes.c_void_p]

    class Guid(ctypes.Structure):
        _fields_ = [("data", ctypes.c_ubyte * 16)]

    class Variant(ctypes.Structure):
        _fields_ = [
            ("vt", ctypes.c_ushort), ("reserved", ctypes.c_ushort * 3),
            ("value", ctypes.c_void_p), ("extra", ctypes.c_void_p),
        ]

    def guid(text: str) -> Guid:
        return Guid((ctypes.c_ubyte * 16)(*uuid.UUID(text).bytes_le))

    def call(pointer, index: int, types: list, *values) -> None:
        table = ctypes.cast(pointer, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        method = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *types)(table[index])
        method(pointer, *values)

    owned: list = []

    def keep(pointer):
        if not pointer:
            raise ValueError("empty interface")
        owned.append(pointer)
        return pointer

    def query(pointer, iid: str):
        result = ctypes.c_void_p()
        call(pointer, 0, [ctypes.c_void_p, ctypes.c_void_p], ctypes.byref(guid(iid)), ctypes.byref(result))
        return keep(result)

    def release(pointer) -> None:
        table = ctypes.cast(pointer, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[2])(pointer)

    def item_path(array, index: int) -> str:
        item = ctypes.c_void_p()
        call(array, 8, [wintypes.DWORD, ctypes.c_void_p], index, ctypes.byref(item))
        try:
            text = ctypes.c_void_p()
            try:
                call(item, 5, [wintypes.DWORD, ctypes.c_void_p], SIGDN_FILESYSPATH, ctypes.byref(text))
            except OSError:
                return ""
            try:
                return ctypes.wstring_at(text.value)
            finally:
                free(text)
        finally:
            release(item)

    def inspect(dispatch) -> tuple[list[str], bool] | None:
        provider = query(dispatch, IID_SERVICE_PROVIDER)
        browser = ctypes.c_void_p()
        call(
            provider, 3, [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p],
            ctypes.byref(guid(SID_TOP_LEVEL_BROWSER)), ctypes.byref(guid(IID_SHELL_BROWSER)), ctypes.byref(browser),
        )
        keep(browser)
        view = ctypes.c_void_p()
        call(browser, 15, [ctypes.c_void_p], ctypes.byref(view))
        folder = query(keep(view), IID_FOLDER_VIEW)
        array = ctypes.c_void_p()
        call(
            folder, 8, [wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p],
            SVGIO_ALLVIEW_IN_VIEW_ORDER, ctypes.byref(guid(IID_SHELL_ITEM_ARRAY)), ctypes.byref(array),
        )
        keep(array)
        count = wintypes.DWORD()
        call(array, 7, [ctypes.c_void_p], ctypes.byref(count))
        paths = [item_path(array, index) for index in range(count.value)]
        keys = [path_key(path) for path in paths]
        if target not in keys:
            return None
        focused = ctypes.c_int(-1)
        try:
            call(folder, 10, [ctypes.c_void_p], ctypes.byref(focused))
        except OSError:
            pass
        is_focused = 0 <= focused.value < len(keys) and keys[focused.value] == target
        return [path for path in paths if path], is_focused

    def windows(shell):
        count = ctypes.c_long()
        call(shell, 7, [ctypes.c_void_p], ctypes.byref(count))
        for index in range(count.value):
            dispatch = ctypes.c_void_p()
            try:
                call(shell, 8, [Variant, ctypes.c_void_p], Variant(VT_I4, value=index), ctypes.byref(dispatch))
            except OSError:
                continue
            if dispatch:
                yield keep(dispatch)
        desktop, empty = Variant(VT_I4, value=0), Variant()
        handle = ctypes.c_long()
        dispatch = ctypes.c_void_p()
        try:
            call(
                shell, 15,
                [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p],
                ctypes.byref(desktop), ctypes.byref(empty), SWC_DESKTOP, ctypes.byref(handle),
                SWFO_NEEDDISPATCH, ctypes.byref(dispatch),
            )
        except OSError:
            return
        if dispatch:
            yield keep(dispatch)

    ole.CoInitializeEx(None, COINIT_APARTMENTTHREADED)
    try:
        shell = ctypes.c_void_p()
        ole.CoCreateInstance(
            ctypes.byref(guid(CLSID_SHELL_WINDOWS)), None, CLSCTX_ALL,
            ctypes.byref(guid(IID_SHELL_WINDOWS)), ctypes.byref(shell),
        )
        keep(shell)
        fallback = None
        for window in windows(shell):
            try:
                found = inspect(window)
            except (OSError, ValueError):
                continue
            if found is None:
                continue
            paths, is_focused = found
            if is_focused:
                return paths
            fallback = fallback or paths
        return fallback
    finally:
        for pointer in reversed(owned):
            release(pointer)
        ole.CoUninitialize()
