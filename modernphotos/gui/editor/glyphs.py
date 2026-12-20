"""The editor's top-row icons, after Windows Photos. Drawn around (0, 0), about 18 px wide."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QTransform


def _path(*lines) -> QPainterPath:
    path = QPainterPath()
    for line in lines:
        path.moveTo(*line[0])
        for point in line[1:]:
            path.lineTo(*point)
    return path


def _with(path: QPainterPath, *circles) -> QPainterPath:
    for x, y, r in circles:
        path.addEllipse(QPointF(x, y), r, r)
    return path


def _undo() -> QPainterPath:
    path = _path([(-7, -8), (-7, -1), (0, -1)])
    path.moveTo(-7, -1)
    path.cubicTo(-2, -8, 7, -8, 7, -0.5)
    path.cubicTo(7, 2.5, 4, 5, -1, 9)
    return path


def _lens(*extra) -> QPainterPath:
    return _with(_path([(2.5, 2.5), (8, 8)], *extra), (-2, -2, 6.5))


GLYPHS = {
    "crop": _path([(-5, -9), (-5, 5), (9, 5)], [(-9, -5), (5, -5), (5, 9)]),
    "adjust": _with(_path([(0, -9), (0, -7)], [(0, 7), (0, 9)], [(-9, 0), (-7, 0)], [(7, 0), (9, 0)],
                          [(-6.4, -6.4), (-5, -5)], [(5, 5), (6.4, 6.4)], [(-6.4, 6.4), (-5, 5)],
                          [(5, -5), (6.4, -6.4)], [(0, -4), (0, 4)]), (0, 0, 4)),
    "filters": _path([(-6, -1), (-6, -9), (6, -9), (6, -1), (-6, -1), (-6, 2), (-2, 2), (-2, 7), (0, 9), (2, 7),
                      (2, 2), (6, 2), (6, -1)], [(0, -9), (0, -5)], [(3, -9), (3, -6)]),
    "markup": _path([(4, -9), (8, -5), (-3, 6), (-8, 7), (-7, 2), (4, -9)], [(1, -6), (5, -2)],
                    [(0, 9), (3, 7), (5, 9), (8, 7)]),
    "erase": _path([(0, -6), (3, -8), (8, -3), (-1, 7), (-4, 7), (-8, 3), (-3, -2)], [(-2, -3), (4, 3)],
                   [(-6, -9), (-6, -3)], [(-9, -6), (-3, -6)]),
    "background": _path([(-8, -8), (8, -8), (8, 8), (-8, 8), (-8, -8)], [(-8, 0), (0, -8)], [(-8, 8), (8, -8)],
                        [(0, 8), (8, 0)]),
    "undo": _undo(),
    "redo": QPainterPath(),
    "zoom-in": _lens([(-5, -2), (1, -2)], [(-2, -5), (-2, 1)]),
    "zoom-out": _lens([(-5, -2), (1, -2)]),
    "actual": _path([(-4, -3), (-4, 3)], [(4, -3), (4, 3)], [(0, -2), (0, -1.5)], [(0, 1.5), (0, 2)]),
}
GLYPHS["fit"] = _path([(-5, -1), (-5, -3), (-3, -3)], [(3, -3), (5, -3), (5, -1)], [(5, 1), (5, 3), (3, 3)],
                      [(-3, 3), (-5, 3), (-5, 1)])
GLYPHS["fit"].addRoundedRect(QRectF(-9, -7, 18, 14), 2.5, 2.5)
GLYPHS["actual"].addRoundedRect(QRectF(-9, -7, 18, 14), 2.5, 2.5)
GLYPHS["redo"] = QTransform().scale(-1, 1).map(GLYPHS["undo"])  # undo in a mirror


def draw(painter: QPainter, name: str, center: QPointF, color: QColor) -> None:
    painter.save()
    painter.translate(center)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(color, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.drawPath(GLYPHS[name])
    painter.restore()
