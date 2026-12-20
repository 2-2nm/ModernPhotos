"""The Markup bar (two pens, highlighter, eraser, clear all) and the flyout with size, colors and shapes."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

from ...theme.preferences import prefs
from ...viewer import style as vs
from . import icons

COLORS = ("#fdd231", "#fbac17", "#f26522", "#e3182d", "#5c2e91", "#8e4db8", "#d01378", "#c30052",
          "#3fccf9", "#0078d7", "#0050bb", "#7ec500", "#00b44b", "#ebebeb", "#b5b5b5", "#202020")
SHAPES = (("free", "Freehand"), ("free_arrow", "Freehand arrow"), ("free_double", "Freehand double arrow"),
          ("line", "Line"), ("line_arrow", "Arrow"), ("line_double", "Double arrow"))
PREF = "markup_pens"


@dataclass
class Pen:
    color: str
    highlight: bool = False
    size: int = 3
    shape: str = "free"


def load_pens() -> list[Pen]:
    """The two pens and the highlighter, as the person last left them."""
    pens = [Pen("#0078d7"), Pen("#e3182d"), Pen("#fdd231", highlight=True)]
    try:
        for pen, saved in zip(pens, json.loads(prefs().get(PREF))):
            if saved["color"] in COLORS:
                pen.color = saved["color"]
            pen.size = max(1, min(10, int(saved["size"])))
            if saved["shape"] in dict(SHAPES):
                pen.shape = saved["shape"]
    except (ValueError, TypeError, KeyError):
        pass  # nothing saved yet, or unreadable: the defaults
    return pens


class _Button(QPushButton):
    def __init__(self, kind: str, tip: str, pen: Pen | None = None):
        super().__init__()
        self._kind, self.pen = kind, pen
        self.setToolTip(tip)
        self.setFixedSize(44, 46)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        if self.isEnabled() and (self.isChecked() or self.underMouse()):
            painter.setBrush(vs.HOVER)
            painter.drawRoundedRect(QRectF(self.rect()), 6, 6)
        color = QColor("#f2f2f2") if self.isEnabled() else QColor(255, 255, 255, 75)
        center = QPointF(self.width() / 2, 23)
        if self.pen is not None:
            icons.stroke(painter, icons.HIGHLIGHTER if self.pen.highlight else icons.PEN, center, color)
            icons.underline(painter, center, self.pen.color)
            if self.isChecked():  # the chevron: click again for settings
                painter.setPen(QPen(color, 1.2))
                painter.drawPolyline(QPolygonF([QPointF(18, 7), QPointF(22, 3), QPointF(26, 7)]))
        elif self._kind == "erase":
            icons.stroke(painter, icons.ERASER, center, color)
        else:
            icons.clear_all(painter, center, color)


class _Wedge(QWidget):
    """The sample line above the size slider: thin to thick, in the pen's color."""

    def __init__(self, pen: Pen):
        super().__init__()
        self._pen = pen
        self.setFixedHeight(18)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(self._pen.color))
        thick = self._pen.size * (4.0 if self._pen.highlight else 2.2)
        thick, mid, right = min(thick, 18.0), self.height() / 2, self.width()
        painter.drawPolygon(QPolygonF([QPointF(0, mid - 0.5), QPointF(right, mid - thick / 2),
                                       QPointF(right, mid + thick / 2), QPointF(0, mid + 0.5)]))


class _Swatch(QPushButton):
    def __init__(self, color: str, pen: Pen):
        super().__init__()
        self._color, self._pen = color, pen
        self.setFixedSize(32, 32)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        chosen = self._pen.color == self._color
        painter.setPen(QPen(QColor(255, 255, 255, 60), 1))
        painter.setBrush(QColor(self._color))
        inset = 6 if chosen else 4
        painter.drawEllipse(QRectF(self.rect()).adjusted(inset, inset, -inset, -inset))
        if chosen:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#ffffff"), 2))
            painter.drawEllipse(QRectF(self.rect()).adjusted(2, 2, -2, -2))


class _ShapeButton(QPushButton):
    def __init__(self, key: str, tip: str):
        super().__init__()
        self._key = key
        self.setToolTip(tip)
        self.setFixedSize(34, 32)
        self.setCheckable(True)
        self.setAutoExclusive(True)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.isChecked() or self.underMouse():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(255, 255, 255, 30))
            painter.drawRoundedRect(QRectF(self.rect()), 4, 4)
        color = QColor("#ffffff" if self.isChecked() else "#a0a0a0")
        icons.stroke(painter, icons.SHAPES[self._key], QPointF(17, 16), color, 1.0)


class _Flyout(QFrame):
    changed = Signal()

    def __init__(self, pen: Pen, parent: QWidget):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._pen = pen
        self.anchor: QWidget | None = None  # the pen button this flyout belongs to
        self.setFixedWidth(352)
        self.setStyleSheet(
            "QLabel { color: #f2f2f2; font-weight: 600; background: transparent; }"
            "QSlider::groove:horizontal { height: 3px; background: #4a4a4a; border-radius: 1px; }"
            "QSlider::sub-page:horizontal { background: #e0e0e0; border-radius: 1px; }"
            "QSlider::handle:horizontal { width: 8px; height: 8px; margin: -6px 0; border-radius: 7px;"
            " background: #dddddd; border: 3px solid #3c3c3c; }")
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 12, 16, 10)
        box.setSpacing(12)
        wedge = _Wedge(pen)
        box.addWidget(wedge)
        row = QHBoxLayout()
        row.setSpacing(14)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(1, 10)
        slider.setValue(pen.size)
        number = QLabel(str(pen.size))
        number.setFixedWidth(18)
        row.addWidget(slider, 1)
        row.addWidget(number)
        box.addLayout(row)
        grid = QGridLayout()
        grid.setSpacing(8)
        swatches = []
        for i, color in enumerate(COLORS):
            swatch = _Swatch(color, pen)
            swatch.clicked.connect(lambda _=False, c=color: (setattr(pen, "color", c), refresh()))
            swatches.append(swatch)
            grid.addWidget(swatch, i // 8, i % 8)
        box.addLayout(grid)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background: #454545;")
        box.addWidget(line)
        shapes = QHBoxLayout()
        shapes.addStretch(1)
        for key, tip in SHAPES:
            if pen.highlight and key not in ("free", "line"):
                continue
            button = _ShapeButton(key, tip)
            button.setChecked(key == pen.shape)
            button.clicked.connect(lambda _=False, k=key: (setattr(pen, "shape", k), refresh()))
            shapes.addWidget(button)
        shapes.addStretch(1)
        box.addLayout(shapes)

        def refresh() -> None:
            wedge.update()
            for swatch in swatches:
                swatch.update()
            self.changed.emit()

        slider.valueChanged.connect(lambda v: (setattr(pen, "size", v), number.setText(str(v)), refresh()))

    def mousePressEvent(self, event) -> None:
        # A press outside closes a popup, and Qt then hands the same press to what is under it. On our own
        # pen that would open the flyout again at once, so there the press must stop here.
        point = event.globalPosition().toPoint()
        on_anchor = self.anchor is not None and self.anchor.rect().contains(self.anchor.mapFromGlobal(point))
        self.setAttribute(Qt.WidgetAttribute.WA_NoMouseReplay, on_anchor)
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(255, 255, 255, 25), 1))
        painter.setBrush(QColor("#202020"))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)


class MarkupBar(QWidget):
    tool_changed = Signal(object)  # Pen, or None for the eraser
    clear_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        panel = QFrame()
        panel.setObjectName("MarkupPanel")
        panel.setStyleSheet("#MarkupPanel { background: #262626; border-radius: 8px; }")
        outer.addStretch(1)
        outer.addWidget(panel)
        outer.addStretch(1)
        row = QHBoxLayout(panel)
        row.setContentsMargins(6, 4, 6, 4)
        row.setSpacing(4)
        self._pens = load_pens()
        self._tools = [_Button("pen", "Pen", self._pens[0]), _Button("pen", "Pen", self._pens[1]),
                       _Button("pen", "Highlighter", self._pens[2]), _Button("erase", "Remove markup")]
        for button in self._tools:
            button.setCheckable(True)
            button.clicked.connect(lambda _=False, b=button: self._choose(b))
            row.addWidget(button)
        self._clear = _Button("clear", "Clear all markup")
        self._clear.clicked.connect(self.clear_requested)
        row.addWidget(self._clear)
        self._active = None
        self._last_pen = self._tools[0]
        self.set_has_marks(False)

    def current(self):
        return (self._active or self._tools[0]).pen

    def start(self) -> None:
        if self._active is None:
            self._choose(self._tools[0])

    def set_has_marks(self, on: bool) -> None:
        eraser = self._tools[-1]
        eraser.setEnabled(on)
        self._clear.setEnabled(on)
        if not on and self._active is eraser:
            self._choose(self._last_pen)  # nothing left to erase

    def _remember(self) -> None:
        prefs().set(PREF, json.dumps([asdict(pen) for pen in self._pens]))

    def _choose(self, button: _Button) -> None:
        again = button is self._active
        self._active = button
        if button.pen is not None:
            self._last_pen = button
        for other in self._tools:
            other.setChecked(other is button)
        self.tool_changed.emit(button.pen)
        if again and button.pen is not None:  # a second click opens its settings
            flyout = _Flyout(button.pen, self)
            flyout.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            flyout.anchor = button
            flyout.changed.connect(button.update)
            flyout.changed.connect(self._remember)
            flyout.adjustSize()
            corner = button.mapToGlobal(QPoint(button.width() // 2, 0))
            flyout.move(corner - QPoint(flyout.width() // 2, flyout.height() + 8))
            flyout.show()