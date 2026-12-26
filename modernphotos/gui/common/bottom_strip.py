import ctypes
import sys
from ctypes import wintypes

from PySide6.QtCore import QEvent, QObject, QRect, QTimer
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QWidget

IS_WINDOWS = sys.platform == "win32"
NC_REPAINT_MESSAGES = (0x0085, 0x0086)
MONITOR_DEFAULTTONEAREST = 2
SRCCOPY = 0x00CC0020
DIB_RGB_COLORS = 0
REPAINT_DELAY = 30
SETTLE_DELAY = 350


class _MonitorInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


class _BitmapHeader(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD),
    ]


def _load_api():
    user32, gdi32 = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
    user32.IsZoomed.argtypes = user32.IsIconic.argtypes = [wintypes.HWND]
    user32.GetWindowRect.argtypes = user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    user32.MonitorFromWindow.restype = ctypes.c_void_p
    user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_MonitorInfo)]
    user32.GetWindowDC.argtypes = [wintypes.HWND]
    user32.GetWindowDC.restype = ctypes.c_void_p
    user32.ReleaseDC.argtypes = [wintypes.HWND, ctypes.c_void_p]
    gdi32.StretchDIBits.argtypes = [ctypes.c_void_p] + [ctypes.c_int] * 8 + [
        ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT, wintypes.DWORD,
    ]
    return user32, gdi32


class BottomStrip(QObject):
    """Paints the 1 px row left below a maximized client area with a copy of the row above it."""

    _EVENTS = (
        QEvent.Type.UpdateRequest, QEvent.Type.Resize, QEvent.Type.Show,
        QEvent.Type.WindowStateChange, QEvent.Type.WindowActivate, QEvent.Type.WindowDeactivate,
    )

    def __init__(self, window: QWidget):
        super().__init__(window)
        self._window = window
        self._user32, self._gdi32 = _load_api()
        self._timer = self._make_timer(REPAINT_DELAY)
        self._settle_timer = self._make_timer(SETTLE_DELAY)
        window.installEventFilter(self)

    def _make_timer(self, interval: int) -> QTimer:
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.setInterval(interval)
        timer.timeout.connect(self._paint)
        return timer

    def schedule(self) -> None:
        if not self._timer.isActive():
            self._timer.start()

    def eventFilter(self, watched, event) -> bool:
        kind = event.type()
        if kind in self._EVENTS:
            self.schedule()
            if kind != QEvent.Type.UpdateRequest:
                self._settle_timer.start()
        return False

    def _strip(self, hwnd: int) -> tuple[int, int, int] | None:
        user32 = self._user32
        if not user32.IsZoomed(hwnd) or user32.IsIconic(hwnd):
            return None
        window_rect, client = wintypes.RECT(), wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(window_rect))
        user32.GetClientRect(hwnd, ctypes.byref(client))
        origin = wintypes.POINT(0, 0)
        user32.ClientToScreen(hwnd, ctypes.byref(origin))
        info = _MonitorInfo(cbSize=ctypes.sizeof(_MonitorInfo))
        if not user32.GetMonitorInfoW(user32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST), ctypes.byref(info)):
            return None
        bottom = origin.y + client.bottom
        if bottom != info.rcMonitor.bottom - 1:
            return None
        return origin.x - window_rect.left, bottom - window_rect.top, client.right

    def _paint(self) -> None:
        window = self._window
        if not window.isVisible():
            return
        hwnd = int(window.winId())
        strip = self._strip(hwnd)
        if strip is None:
            return
        x, y, width = strip
        grabbed = window.grab(QRect(0, window.height() - 1, window.width(), 1)).toImage()
        if grabbed.isNull():
            return
        row = grabbed.copy(0, grabbed.height() - 1, grabbed.width(), 1).convertToFormat(QImage.Format.Format_RGB32)
        pixels = bytes(row.constBits())
        header = _BitmapHeader(ctypes.sizeof(_BitmapHeader), row.width(), -1, 1, 32)
        dc = self._user32.GetWindowDC(hwnd)
        if not dc:
            return
        try:
            self._gdi32.StretchDIBits(
                dc, x, y, width, 1, 0, 0, row.width(), 1, pixels, ctypes.byref(header), DIB_RGB_COLORS, SRCCOPY
            )
        finally:
            self._user32.ReleaseDC(hwnd, dc)


def attach_bottom_strip(window: QWidget) -> None:
    if IS_WINDOWS and getattr(window, "_bottom_strip", None) is None:
        window._bottom_strip = BottomStrip(window)


def repaint_bottom_strip(window: QWidget, message: int) -> None:
    strip = getattr(window, "_bottom_strip", None)
    if strip is not None and message in NC_REPAINT_MESSAGES:
        strip.schedule()