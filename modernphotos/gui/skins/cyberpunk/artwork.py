from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient,
)

from .shapes import chamfered
from .palette import BG, CYAN, DIM, FAMILY, LIME, PINK, RAISED, TEXT, primary, secondary, tertiary
from .wordmark import paint_wordmark

WIDTH, HEIGHT = 446, 540
# The expanded panel: the archive counts beside a cat on a rooftop, drawn in a 314 x 170 box at the bottom
SCENE_WIDTH, SCENE_HEIGHT = 314, 170
MIN_CARD_HEIGHT = 496  # the sidebar (the card plus its margins) is at least 520 high: the footer exists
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


def _text(painter: QPainter, x: float, baseline: float, text: str, size: int, color: str,
          spacing: float = 0.0) -> None:
    font = QFont(FAMILY)
    font.setPixelSize(size)
    font.setBold(True)
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    painter.setFont(font)
    painter.setPen(QColor(color))
    painter.drawText(QPointF(x, baseline), text)


def _counts(painter: QPainter, photos: int, videos: int) -> None:
    """The big number is the photos; a view with only videos shows those there instead."""
    rows = [(count, label) for count, label in ((photos, "PHOTOS"), (videos, "VIDEOS")) if count]
    rows = rows or [(0, "PHOTOS")]
    _text(painter, 18, -123, "ARCHIVE", 10, primary(), 2.5)
    for (count, label), (baseline, size) in zip(rows, ((-88, 30), (-43, 18))):
        _text(painter, 17, baseline, f"{count:,}", size, TEXT)
        _text(painter, 19, baseline + (15 if size > 20 else 13), label, 9, DIM, 2.0)


def _rooftop(painter: QPainter, right: float) -> None:
    ledge = QPolygonF([QPointF(0, -17), QPointF(149, -17), QPointF(167, -43), QPointF(right, -43)])
    roof = QPolygonF(ledge)
    roof.append(QPointF(right, 0))
    roof.append(QPointF(0, 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#151a30"))
    painter.drawPolygon(roof)
    painter.setPen(QPen(QColor(primary()), 2))
    painter.drawPolyline(ledge)


def _halo(painter: QPainter) -> None:
    centre = QPointF(239, -105)
    glow = QRadialGradient(centre, 76)
    inner, outer = QColor(tertiary()), QColor(tertiary())
    inner.setAlpha(80)
    outer.setAlpha(0)
    glow.setColorAt(0, inner)
    glow.setColorAt(1, outer)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(glow)
    painter.drawEllipse(centre, 76, 76)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for color, radius, width, start, span in ((tertiary(), 52, 2.5, -21, 222), (secondary(), 61, 1.3, 60, 150)):
        painter.setPen(QPen(QColor(color), width))
        box = QRectF(centre.x() - radius, centre.y() - radius, radius * 2, radius * 2)
        painter.drawArc(box, start * 16, span * 16)


def _cat(painter: QPainter) -> None:
    body = QPainterPath(QPointF(215, -43))
    body.cubicTo(209, -64, 214, -80, 228.5, -91.5)
    body.lineTo(225.5, -117)
    body.lineTo(237.5, -106.5)
    body.quadTo(245, -109, 253, -106.5)
    body.lineTo(264.5, -118.5)
    body.lineTo(262, -91.5)
    body.cubicTo(265, -86, 263, -80, 255.5, -74)
    body.cubicTo(264, -68, 268, -55, 263, -43)
    body.closeSubpath()
    painter.setPen(QPen(QColor(tertiary()), 1.2))
    painter.setBrush(QColor(BG))
    painter.drawPath(body)

    tail = QPainterPath(QPointF(262, -47))
    tail.cubicTo(280, -44, 289, -34, 286, -26)
    tail.cubicTo(283, -16, 268, -18, 269, -9)
    tail.cubicTo(270, -4, 278, -5, 281, -8)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for color, width in ((tertiary(), 8.0), (BG, 6.0)):  # an outlined tail that hangs over the edge
        painter.setPen(QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(tail)

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(primary()))
    for x in (238.0, 253.5):
        painter.drawPolygon(QPolygonF([QPointF(x - 4, -95), QPointF(x, -98), QPointF(x + 4, -95), QPointF(x, -92)]))
    painter.fillRect(QRectF(231, -80, 26, 2.5), QColor(secondary()))
    painter.fillRect(QRectF(241.5, -77.5, 5, 6), QColor(primary()))


def _scene(painter: QPainter, rect: QRectF, counts: tuple[int, int]) -> None:
    scale = min(1.0, rect.width() / SCENE_WIDTH)
    painter.save()
    painter.setClipPath(chamfered(rect.adjusted(2, 2, -2, -2), 12), Qt.ClipOperation.IntersectClip)

    fade_top = rect.bottom() - (SCENE_HEIGHT + 60) * scale
    fade = QLinearGradient(0, fade_top, 0, rect.bottom() - SCENE_HEIGHT * scale * 0.8)
    clear, dark = QColor(BG), QColor(BG)
    clear.setAlpha(0)
    dark.setAlpha(225)  # keeps the counts readable over any sidebar picture
    fade.setColorAt(0, clear)
    fade.setColorAt(1, dark)
    painter.fillRect(QRectF(rect.left(), fade_top, rect.width(), rect.bottom() - fade_top), fade)

    # counts stay at the left edge, the cat at the right one; a wider panel only lengthens the rooftop
    width = rect.width() / scale
    painter.translate(rect.left(), rect.bottom() - 2)
    painter.scale(scale, scale)
    _counts(painter, *counts)
    _rooftop(painter, width)
    painter.translate(width - SCENE_WIDTH, 0)
    _halo(painter)
    _cat(painter)
    painter.restore()


def paint_artwork(painter: QPainter, rect: QRectF, compact: bool, counts: tuple[int, int] = (0, 0)) -> None:
    if not compact:
        if rect.height() >= MIN_CARD_HEIGHT:
            _scene(painter, rect, counts)
        return
    scale = 0.45
    top = rect.bottom() - 2 - HEIGHT * scale
    if rect.height() > 620:
        _wordmark(painter, rect, top - 8)
    painter.save()
    painter.setClipRect(rect.adjusted(2, 2, -2, -2))
    painter.translate(rect.left() + 2 - 110, top)
    painter.scale(scale, scale)
    _sun(painter)
    _city(painter)
    _details(painter)
    painter.restore()
