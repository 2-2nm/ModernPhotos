import getpass
import json
import os
import re
import sys

from .config import APP_NAME

GENERIC_WRITE = 0x40000000
OPEN_EXISTING = 3
ERROR_PIPE_BUSY = 231
BUSY_WAIT_MS = 400
ASFW_ANY = 0xFFFFFFFF


def server_name() -> str:
    user = re.sub(r"[^A-Za-z0-9_]", "_", getpass.getuser())
    return f"{APP_NAME}-{user}-open"


def send(arguments: list[str]) -> bool:
    if sys.platform != "win32" or not arguments:
        return False
    if not all(os.path.isfile(value) for value in arguments):
        return False
    payload = json.dumps([os.path.abspath(value) for value in arguments]).encode("utf-8")
    return _write_pipe(rf"\\.\pipe\{server_name()}", payload)


def _write_pipe(name: str, payload: bytes) -> bool:
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    kernel.WriteFile.argtypes = [
        wintypes.HANDLE, ctypes.c_char_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p,
    ]
    kernel.FlushFileBuffers.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.WaitNamedPipeW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD]
    invalid = wintypes.HANDLE(-1).value

    user32 = ctypes.WinDLL("user32")
    user32.AllowSetForegroundWindow.argtypes = [wintypes.DWORD]
    user32.AllowSetForegroundWindow(ASFW_ANY)

    handle = kernel.CreateFileW(name, GENERIC_WRITE, 0, None, OPEN_EXISTING, 0, None)
    if handle == invalid and ctypes.get_last_error() == ERROR_PIPE_BUSY:
        kernel.WaitNamedPipeW(name, BUSY_WAIT_MS)
        handle = kernel.CreateFileW(name, GENERIC_WRITE, 0, None, OPEN_EXISTING, 0, None)
    if handle == invalid:
        return False
    try:
        written = wintypes.DWORD()
        sent = kernel.WriteFile(handle, payload, len(payload), ctypes.byref(written), None)
        if not sent or written.value != len(payload):
            return False
        kernel.FlushFileBuffers(handle)
        return True
    finally:
        kernel.CloseHandle(handle)
