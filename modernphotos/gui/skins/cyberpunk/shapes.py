from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QPainterPath, QPolygonF

CUT = 16.0


def chamfered(rect: QRectF, size: float = CUT) -> QPainterPath:
    cut = min(size, rect.width() / 4, rect.height() / 4)
    left, top, right, bottom = rect.left(), rect.top(), rect.right(), rect.bottom()
    path = QPainterPath()
    path.addPolygon(QPolygonF([
        QPointF(left + cut, top), QPointF(right, top), QPointF(right, bottom - cut),
        QPointF(right - cut, bottom), QPointF(left, bottom), QPointF(left, top + cut),
    ]))
    path.closeSubpath()
    return path
