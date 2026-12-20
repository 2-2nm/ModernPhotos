"""Line icons of the Markup tool, traced after Windows Photos. All are drawn around (0, 0), about 18 px wide."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen


def _path(*lines) -> QPainterPath:
    path = QPainterPath()
    for line in lines:
        path.moveTo(*line[0])
        for point in line[1:]:
            path.lineTo(*point)
    return path


def _squiggle() -> QPainterPath:
    path = QPainterPath(QPointF(-6, -7))
    path.cubicTo(8, -7, 8, -4, -1, -2)
    path.cubicTo(-9, 0, 8, -1, 6, 2)
    path.cubicTo(4, 4, -7, 3, 1, 8)
    return path


PEN = _path([(-7.5, 6), (-7.5, 4), (-1.2, -10), (1.2, -10), (7.5, 4), (7.5, 6)], [(-3, -5.5), (3, -5.5)],
            [(-6.8, 3), (6.8, 3)])
HIGHLIGHTER = _path([(-3, -5), (-3, -7.5), (3, -10), (3, -5)], [(-3, -5), (3, -5), (4.5, 2), (-4.5, 2), (-3, -5)],
                    [(-8, 6), (-8, 3.5), (-4.5, 2)], [(8, 6), (8, 3.5), (4.5, 2)])
ERASER = _path([(-4, -7), (3, -7), (8, -2), (-1, 7), (-8, 0), (-1, -7)], [(-2, -6), (5, 1)])
CLEAR_ERASER = _path([(-5, -8), (0, -8), (3, -5), (-4, 2), (-8, -2), (-2, -8)], [(-3, -7), (2, -2)])
SHAPES = {
    "free": _squiggle(),
    "free_arrow": _squiggle(),
    "free_double": _squiggle(),
    "line": _path([(-7, 7), (7, -7)]),
    "line_arrow": _path([(-7, 7), (7, -7)], [(0, -7), (7, -7), (7, 0)]),
    "line_double": _path([(-7, 7), (7, -7)], [(0, -7), (7, -7), (7, 0)], [(-7, 0), (-7, 7), (0, 7)]),
}
SHAPES["free_arrow"].addPath(_path([(8, 1), (8, 8)], [(5.5, 5.5), (8, 8), (10.5, 5.5)]))
SHAPES["free_double"].addPath(_path([(8, -1), (8, 8)], [(5.5, 1.5), (8, -1), (10.5, 1.5)], [(5.5, 5.5), (8, 8), (10.5, 5.5)]))


def stroke(painter: QPainter, path: QPainterPath, center: QPointF, color: QColor, scale: float = 1.15) -> None:
    painter.save()
    painter.translate(center)
    painter.scale(scale, scale)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(color, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.drawPath(path)
    painter.restore()


def clear_all(painter: QPainter, center: QPointF, color: QColor) -> None:
    stroke(painter, CLEAR_ERASER, center, color)
    painter.save()
    painter.translate(center)
    painter.scale(1.15, 1.15)
    pen = QPen(color, 1.3)
    pen.setDashPattern([2.5, 2])
    painter.setPen(pen)
    # the dashed selection, open where the eraser sits
    painter.drawPolyline([QPointF(8, -3), QPointF(8, 8), QPointF(-4, 8), QPointF(-4, 4)])
    painter.restore()


def underline(painter: QPainter, center: QPointF, color: str) -> None:
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))
    painter.drawRect(QRectF(center.x() - 9, center.y() + 9, 18, 2.5))
