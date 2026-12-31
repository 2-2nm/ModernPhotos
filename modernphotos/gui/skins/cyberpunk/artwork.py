from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF

from .palette import BG, CYAN, LIME, PINK, RAISED
from .wordmark import paint_wordmark

WIDTH, HEIGHT = 446, 540
NAV_BOTTOM = 420
TOWER = "#1c2040"
BUILDINGS = ((0, 240, 112, 300), (50, 185, 36, 60), (138, 285, 100, 250), (154, 190, 52, 100),
             (250, 225, 60, 310), (346, 178, 52, 130), (346, 258, 88, 60))
BLOCKS = ((0, 330, 130, 210), (94, 295, 44, 245), (330, 292, 116, 248))


def _sun(painter: QPainter) -> None:
    gradient = QLinearGradient(0, 22, 0, 228)
    gradient.setColorAt(0, QColor(LIME))
    gradient.setColorAt(1, QColor(PINK))
    stripes = QPainterPath()
    for top, height in ((133, 5), (156, 6), (180, 8), (205, 10)):
        stripes.addRect(QRectF(150, top, 214, height))
    whole = QPainterPath()
    whole.addRect(QRectF(0, 0, WIDTH, HEIGHT))
    painter.save()
    painter.setClipPath(whole.subtracted(stripes), Qt.ClipOperation.IntersectClip)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(gradient)
    painter.drawEllipse(QRectF(153, 22, 208, 206))
    painter.restore()


def _city(painter: QPainter) -> None:
    for box in BUILDINGS:
        painter.fillRect(QRectF(*box), QColor(TOWER))
    for box in BLOCKS:
        painter.fillRect(QRectF(*box), QColor(BG))
    for left, top, color in ((14, 352, CYAN), (344, 316, LIME), (218, 384, PINK)):
        for column in range(4):
            for row in range(5):
                tone = QColor(color)
                tone.setAlpha(255 if (column * 3 + row) % 4 else 60)
                painter.fillRect(QRectF(left + column * 18, top + row * 26, 8, 12), tone)


def _details(painter: QPainter) -> None:
    painter.setPen(QPen(QColor("#2b6d72"), 3))
    for x, y in ((140, 20), (372, 10), (82, 160), (412, 140), (24, 262), (218, 245)):
        painter.drawLine(QPointF(x, y), QPointF(x - 9, y + 26))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(PINK), 4))
    painter.drawRect(QRectF(100, 305, 30, 100))
    for y in (320, 352, 384):
        painter.fillRect(QRectF(108, y, 14, 7), QColor(PINK))
    painter.setPen(QPen(QColor(CYAN), 10))
    painter.drawPolygon(QPolygonF([QPointF(52, 110), QPointF(78, 96), QPointF(112, 96), QPointF(132, 110)]))
    painter.fillRect(QRectF(10, 108, 32, 6), QColor(PINK))
    painter.fillRect(QRectF(22, 118, 32, 6), QColor(PINK))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(RAISED))
    painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in (
        (296, 306), (316, 320), (332, 320), (352, 306), (348, 362), (300, 362))]))
    for left in (308, 332):
        painter.fillRect(QRectF(left, 332, 12, 8), QColor(LIME))
    painter.setPen(QPen(QColor(PINK), 2))
    for y in (478, 502, 530):
        painter.drawLine(QPointF(0, y), QPointF(WIDTH, y))
    for x in (40, 140, 220, 300, 400):
        painter.drawLine(QPointF(220, 466), QPointF(x, HEIGHT))


def _wordmark(painter: QPainter, rect: QRectF, bottom: float) -> None:
    painter.save()
    painter.translate(rect.center().x(), bottom)
    painter.rotate(-90)
    paint_wordmark(painter, QRectF(0, -20, 168, 40), pad=0.0)
    painter.fillRect(QRectF(12, 22, 48, 2), QColor(PINK))
    painter.fillRect(QRectF(124, 22, 30, 2), QColor(CYAN))
    painter.restore()


def paint_artwork(painter: QPainter, rect: QRectF, compact: bool) -> None:
    scale = (rect.width() - 4) / WIDTH if not compact else 0.45
    top = rect.bottom() - 2 - HEIGHT * scale
    if compact:
        if rect.height() > 620:
            _wordmark(painter, rect, top - 8)
    elif top < NAV_BOTTOM:
        scale = (rect.bottom() - 2 - NAV_BOTTOM) / HEIGHT
        if scale < 0.2:
            return
        top = NAV_BOTTOM
    painter.save()
    painter.setClipRect(rect.adjusted(2, 2, -2, -2))
    painter.translate(rect.left() + 2 - 110 if compact else rect.center().x() - WIDTH * scale / 2, top)
    painter.scale(scale, scale)
    _sun(painter)
    _city(painter)
    _details(painter)
    painter.restore()
