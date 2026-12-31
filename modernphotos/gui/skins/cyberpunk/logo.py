from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QPolygonF

from .palette import BG, primary, secondary, tertiary
from .shapes import chamfered


def paint_logo(painter: QPainter, target: QRectF) -> None:
    side = min(target.width(), target.height())
    unit = side / 480
    painter.save()
    painter.translate(target.center().x() - side / 2, target.center().y() - side / 2)
    painter.scale(unit, unit)
    painter.fillPath(chamfered(QRectF(0, 0, 480, 480), 96), QColor(primary()))
    painter.fillRect(QRectF(304, 64, 96, 96), QColor(BG))
    painter.setPen(QColor(BG))
    painter.setBrush(QColor(BG))
    painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in ((56, 384), (176, 200), (248, 296), (312, 216), (424, 384))]))
    painter.fillRect(QRectF(0, 312, 208, 32), QColor(tertiary()))
    painter.fillRect(QRectF(256, 256, 224, 24), QColor(secondary()))
    painter.restore()
