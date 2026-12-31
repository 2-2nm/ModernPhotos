from datetime import datetime

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont

from .palette import DIM, FAMILY, TEXT, primary, secondary, tertiary


def paint_date(painter, rect: QRectF, position: int, timestamp: float, count: int) -> None:
    day = datetime.fromtimestamp(timestamp)
    color = QColor((primary(), secondary(), tertiary())[position % 3])
    painter.save()
    painter.fillRect(QRectF(rect.right() - 2, rect.top(), 2, rect.height()), color)
    lines = [(f"{day.day:02d}", 34, color), (day.strftime("%b").upper(), 11, QColor(TEXT))]
    if day.year != datetime.now().year:
        lines.append((str(day.year), 10, QColor(TEXT)))
    lines.append((f"{count} FILES", 9, QColor(DIM)))
    y = rect.top()
    for text, size, tone in lines:
        font = QFont(FAMILY)
        font.setPixelSize(size + 2)
        font.setBold(size > 20)
        painter.setFont(font)
        painter.setPen(tone)
        painter.drawText(QRectF(rect.left(), y, rect.width() - 14, size + 10), Qt.AlignmentFlag.AlignRight, text)
        y += size + 12
    painter.restore()
