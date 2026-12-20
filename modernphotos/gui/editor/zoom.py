"""Zooming and panning the picture while editing: the behaviour every picture view shares, and the toolbar part."""
from __future__ import annotations

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from .panel import GlyphButton

STEP = 1.25
MAX_SCALE = 8.0  # screen pixels per photo pixel


class Zoomable:
    """Mixin for a picture widget. `zoom` is relative to "fit" (1.0), `pan` is in widget pixels.

    The view provides `base_scale()` (widget px per photo px at fit, 0 before there is a picture) and
    `content_size()` (size of the picture at fit)."""

    zoom = 1.0
    pan = QPointF()
    on_view_changed = None
    _grab: QPointF | None = None

    def percent(self) -> float:
        return self.base_scale() * self.zoom * self.devicePixelRatioF()

    def limits(self) -> tuple[float, float]:
        actual = 1.0 / max(self.base_scale() * self.devicePixelRatioF(), 1e-6)
        return min(1.0, actual), max(1.0, actual * MAX_SCALE)

    def set_zoom(self, value: float, anchor: QPointF | None = None) -> None:
        if self.base_scale() <= 0:
            return
        low, high = self.limits()
        value = max(low, min(high, value))
        center = QPointF(self.width() / 2, self.height() / 2)
        offset = (anchor or center) - center
        self.pan = offset - (offset - self.pan) * (value / self.zoom)
        self.zoom = value
        self._clamp_pan()
        self.update()

    def zoom_by(self, factor: float, anchor: QPointF | None = None) -> None:
        self.set_zoom(self.zoom * factor, anchor)

    def at_actual(self) -> bool:
        return abs(self.percent() - 1.0) < 0.005

    def _actual_zoom(self) -> float:
        return 1.0 / max(self.base_scale() * self.devicePixelRatioF(), 1e-6)

    def actual_size(self) -> None:
        """The 1:1 button: to 100 %, and from 100 % back to fit."""
        if self.at_actual():
            self.reset_zoom()
        else:
            self.set_zoom(self._actual_zoom())

    def double_tap(self, anchor: QPointF) -> None:
        if abs(self.zoom - 1.0) > 1e-3:
            self.reset_zoom()
        else:
            self.set_zoom(self._actual_zoom(), anchor)

    def reset_zoom(self) -> None:
        self.zoom, self.pan, self._grab = 1.0, QPointF(), None
        self.update()

    def _clamp_pan(self) -> None:
        width, height = self.content_size()
        x = max(0.0, (width * self.zoom - self.width()) / 2 + 28) if self.zoom > 1.0 else 0.0
        y = max(0.0, (height * self.zoom - self.height()) / 2 + 28) if self.zoom > 1.0 else 0.0
        self.pan = QPointF(max(-x, min(x, self.pan.x())), max(-y, min(y, self.pan.y())))

    def pan_press(self, event, left: bool = False) -> bool:
        wanted = event.button() == Qt.MouseButton.MiddleButton or (
            left and event.button() == Qt.MouseButton.LeftButton and self.zoom > 1.0)
        if wanted:
            self._grab = event.position()
        return wanted

    def pan_move(self, event) -> bool:
        if self._grab is None:
            return False
        self.pan += event.position() - self._grab
        self._grab = event.position()
        self._clamp_pan()
        self.update()
        return True

    def pan_release(self) -> bool:
        grabbed, self._grab = self._grab is not None, None
        return grabbed

    def notify_view(self) -> None:
        if self.on_view_changed:
            self.on_view_changed()


class ZoomBar(QWidget):
    zoom_in = Signal()
    zoom_out = Signal()
    actual = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(2)
        self._buttons = []
        for kind, tip, signal in (("zoom-in", "Zoom in", self.zoom_in), ("zoom-out", "Zoom out", self.zoom_out),
                                  ("actual", "Actual size", self.actual)):
            button = GlyphButton(kind, tip)
            button.clicked.connect(lambda _=False, s=signal: s.emit())
            self._buttons.append(button)
            row.addWidget(button)
        self._label = QLabel()
        self._label.setFixedWidth(46)
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._label.setStyleSheet("color: #f2f2f2; font-size: 13px; background: transparent;")
        row.addWidget(self._label)

    def show_view(self, view) -> None:
        if view.base_scale() <= 0:
            return
        low, high = view.limits()
        percent = view.percent()
        self._label.setText(f"{round(percent * 100)}%")
        for button, on in zip(self._buttons, (view.zoom < high - 1e-6, view.zoom > min(1.0, low) + 1e-6,
                                              not (view.at_actual() and abs(view.zoom - 1.0) < 1e-3))):
            button.setEnabled(on)
        fit = view.at_actual() and abs(view.zoom - 1.0) >= 1e-3
        button._kind = "fit" if fit else "actual"  # the last one is the 1:1 button
        button.setToolTip("Zoom to fit" if fit else "Actual size")
        button.update()
