"""The two labels on the crop frame, after Windows Photos: the shape ("4 : 5") at the top and the size in pixels
at the bottom. They show when the crop tool opens and on a mouse-wheel zoom, then fade away."""
from __future__ import annotations

from math import gcd

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter

HOLD_MS = 5000
GRID_HOLD_MS = 3000
FADE_MS = 400
COMMON = ((1, 1), (5, 4), (4, 5), (4, 3), (3, 4), (3, 2), (2, 3), (7, 5), (5, 7), (16, 10), (10, 16),
          (16, 9), (9, 16), (2, 1), (1, 2), (21, 9), (9, 21))


def shape_name(width: int, height: int) -> str:
    aspect = width / height
    for a, b in COMMON:
        if abs(aspect / (a / b) - 1.0) < 0.004:  # a pixel or two of rounding is still 16 : 9
            return f"{a} : {b}"
    common = gcd(width, height)
    a, b = width // common, height // common
    if max(a, b) <= 30:
        return f"{a} : {b}"
    return f"{aspect:.2f} : 1" if aspect >= 1 else f"1 : {1 / aspect:.2f}"


class Fade(QObject):
    """Something on the crop frame that shows when `poke()` is called and fades away `hold_ms` later."""

    def __init__(self, view, hold_ms: int):
        super().__init__(view)
        self._view, self.opacity = view, 0.0
        self._fade = QVariantAnimation(self)
        self._fade.setDuration(FADE_MS)
        self._fade.setStartValue(1.0)
        self._fade.setEndValue(0.0)
        self._fade.valueChanged.connect(self._set)
        self._hold = QTimer(self, singleShot=True, interval=hold_ms)
        self._hold.timeout.connect(self._fade.start)

    def _set(self, value) -> None:
        self.opacity = float(value)
        self._view.update()

    def poke(self, *_ignored) -> None:
        """Something happened: show it and start the countdown again."""
        self._fade.stop()
        self._hold.start()
        if self.opacity < 1.0:
            self._set(1.0)


class GridFade(Fade):
    """The rule-of-thirds guides: there while the frame or the photo is being moved, gone after a short rest."""

    def __init__(self, view):
        super().__init__(view, GRID_HOLD_MS)


class CropBadges(Fade):
    def __init__(self, view):
        super().__init__(view, HOLD_MS)

    def paint(self, painter: QPainter, frame: QRectF, width: int, height: int) -> None:
        if self.opacity <= 0.0 or width <= 0 or height <= 0:
            return
        painter.save()
        painter.setOpacity(self.opacity)
        font = QFont(painter.font())
        font.setPixelSize(13)
        painter.setFont(font)
        inside = frame.intersected(QRectF(self._view.rect()))  # zoomed in: stay on screen
        for text, y in ((shape_name(width, height), inside.top() + 10), (f"{width} x {height}", inside.bottom() - 38)):
            w = QFontMetricsF(font).horizontalAdvance(text) + 18
            box = QRectF(QPointF(inside.center().x() - w / 2, y), QPointF(inside.center().x() + w / 2, y + 28))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(32, 32, 32, 185))
            painter.drawRoundedRect(box, 3, 3)
            painter.setPen(QColor("#f2f2f2"))
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()
