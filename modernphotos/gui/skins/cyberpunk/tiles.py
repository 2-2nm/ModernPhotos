from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtCore import QPointF

from .palette import BG, FAMILY, primary


def paint_badge(painter: QPainter, area: QRectF, label: str) -> None:
    font = QFont(FAMILY)
    font.setPixelSize(11)
    font.setWeight(QFont.Weight.DemiBold)
    painter.fillRect(area, QColor(BG))
    painter.setFont(font)
    painter.setPen(QColor(primary()))
    painter.drawText(area, Qt.AlignmentFlag.AlignCenter, label)


def paint_check(painter: QPainter, rect: QRectF, selected: bool) -> None:
    box = rect.adjusted(2, 2, -2, -2)
    painter.save()
    painter.fillRect(box, QColor(primary()) if selected else QColor(7, 8, 12, 150))
    painter.setPen(QPen(QColor(BG if selected else primary()), 2))
    if selected:
        w, h = box.width(), box.height()
        painter.drawPolyline(QPolygonF([box.topLeft() + QPointF(w * x, h * y) for x, y in ((0.22, 0.52), (0.42, 0.72), (0.78, 0.28))]))
    else:
        painter.drawRect(box)
    painter.restore()
