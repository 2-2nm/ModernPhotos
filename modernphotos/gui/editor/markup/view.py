"""The photo in the Markup tool: draws new strokes and erases old ones."""
from __future__ import annotations

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF

from ....services import markup as mk
from ..adjust_view import AdjustView

ERASE_PX = 8


class MarkupView(AdjustView):
    marks_changed = Signal(object)  # the new tuple of strokes
    committed = Signal()  # a gesture ended: one undo step

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._tool = None  # toolbar.Pen, or None for the eraser
        self._live: list = []  # widget points of the stroke being drawn
        self._down = False

    def set_tool(self, tool) -> None:
        self._tool = tool
        self._down, self._live = False, []

    def _source(self, point: QPointF):
        target = self.target_rect()
        scale = mk.output_size(self._state, self._full)[0] / target.width()
        local = (point - target.topLeft()) * scale
        return mk.to_source((local.x(), local.y()), self._state, self._full)

    def _width(self) -> float:
        return max(self._full) * self._tool.size / 600 * (4 if self._tool.highlight else 1)

    def _erase(self, point: QPointF) -> None:
        at = self._source(point)
        slack = ERASE_PX * mk.output_size(self._state, self._full)[0] / self.target_rect().width()
        kept = tuple(s for s in self._state.marks if not mk.hit(s, at, slack))
        if len(kept) != len(self._state.marks):
            self.marks_changed.emit(kept)
            self.flush()
            if not kept:  # the eraser switches off now, so end the gesture here
                self._down = False
                self.committed.emit()

    def mousePressEvent(self, event) -> None:
        if self.pan_press(event):
            return
        point = event.position()
        if event.button() != Qt.MouseButton.LeftButton or self._pixmap is None or not self.target_rect().contains(point):
            return
        self._down = True
        if self._tool is None:
            self._erase(point)
        else:
            self._live = [point]

    def mouseDoubleClickEvent(self, event) -> None:
        self.mousePressEvent(event)  # here a quick second click draws, it does not zoom

    def mouseMoveEvent(self, event) -> None:
        if self.pan_move(event) or not self._down:
            return
        point = event.position()
        if self._tool is None:
            self._erase(point)
        elif self._tool.shape.startswith("line"):
            self._live = [self._live[0], point]
        else:
            self._live.append(point)
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        if self.pan_release() or not self._down or event.button() != Qt.MouseButton.LeftButton:
            return
        self._down = False
        if self._tool is not None and self._live:
            stroke = mk.Stroke(tuple(self._source(p) for p in self._live), self._tool.color, self._width(),
                               self._tool.highlight, self._tool.shape)
            self.marks_changed.emit(self._state.marks + (stroke,))
            self.flush()  # the photo has the stroke before the live one goes: no blink
            self._live = []
            self.update()
        self.committed.emit()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if not self._live or self._tool is None:
            return
        width = self._width() * self.target_rect().width() / mk.output_size(self._state, self._full)[0]
        color = QColor(self._tool.color)
        if self._tool.highlight:
            color.setAlphaF(mk.HIGHLIGHT_ALPHA)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setClipRect(self.target_rect())
        painter.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        points = [(p.x(), p.y()) for p in self._live]
        for line in mk.polylines(points, width, self._tool.shape):
            painter.drawPolyline(QPolygonF([QPointF(*p) for p in line]))
