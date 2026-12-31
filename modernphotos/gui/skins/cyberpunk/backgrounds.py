"""Window backgrounds that belong to the Cyberpunk skin, drawn at any size. Kept dim so photos and text stay readable."""

import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient

from .palette import BG, FAMILY, primary, secondary, tertiary


def _tone(color: str, alpha: int) -> QColor:
    result = QColor(color)
    result.setAlpha(alpha)
    return result


def _glow(painter: QPainter, x: float, y: float, radius: float, color: str, alpha: int) -> None:
    gradient = QRadialGradient(x, y, radius)
    gradient.setColorAt(0, _tone(color, alpha))
    gradient.setColorAt(1, _tone(color, 0))
    painter.fillRect(QRectF(x - radius, y - radius, 2 * radius, 2 * radius), gradient)


def neon_horizon(painter: QPainter, w: int, h: int) -> None:
    horizon = h * 0.70
    _glow(painter, w * 0.62, horizon, h * 0.55, tertiary(), 70)
    radius = h * 0.20
    sun = QPainterPath()
    sun.addEllipse(QPointF(w * 0.62, horizon), radius, radius)
    cut = QPainterPath()
    cut.addRect(QRectF(0, horizon, w, h))
    for step in range(5):
        cut.addRect(QRectF(0, horizon - radius * (0.5 - step * 0.11), w, 2 + step * 2))
    gradient = QLinearGradient(0, horizon - radius, 0, horizon)
    gradient.setColorAt(0, _tone(primary(), 110))
    gradient.setColorAt(1, _tone(tertiary(), 130))
    painter.fillPath(sun.subtracted(cut), gradient)
    painter.setPen(QPen(_tone(tertiary(), 120), 2))
    painter.drawLine(QPointF(0, horizon), QPointF(w, horizon))
    painter.setPen(QPen(_tone(tertiary(), 55), 1))
    for index in range(1, 11):
        y = horizon + (h - horizon) * (index / 10) ** 2
        painter.drawLine(QPointF(0, y), QPointF(w, y))
    for index in range(-14, 15):
        painter.drawLine(QPointF(w / 2 + index * w * 0.025, horizon), QPointF(w / 2 + index * w * 0.14, h))


def night_city(painter: QPainter, w: int, h: int) -> None:
    rng = random.Random(7)  # fixed seed: the same city every time
    _glow(painter, w * 0.82, h * 0.18, h * 0.5, secondary(), 38)
    _glow(painter, w * 0.12, h * 0.95, h * 0.7, tertiary(), 48)
    for color, base, scale, lit in (("#121527", 0.42, 1.0, 40), ("#181c33", 0.24, 0.7, 75)):
        x = 0.0
        while x < w:
            width = rng.uniform(50, 130)
            height = h * base * rng.uniform(0.45, 1.0) * scale + h * 0.08
            painter.fillRect(QRectF(x, h - height, width - 4, height), QColor(color))
            window = rng.choice((secondary(), primary(), tertiary()))
            for wx in range(int(x) + 10, int(x + width) - 14, 16):
                for wy in range(int(h - height) + 14, h - 8, 22):
                    if rng.random() < 0.14:
                        painter.fillRect(QRectF(wx, wy, 6, 10), _tone(window, lit))
            x += width
    painter.setPen(QPen(_tone(secondary(), 38), 1.5))
    for _ in range(w * h // 9000):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        painter.drawLine(QPointF(x, y), QPointF(x - 6, y + 18))


def circuit(painter: QPainter, w: int, h: int) -> None:
    rng = random.Random(21)
    _glow(painter, w, 0, h * 0.8, primary(), 30)
    _glow(painter, 0, h, h * 0.8, secondary(), 34)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for index in range(max(12, w * h // 38000)):
        color = (secondary(), secondary(), secondary(), primary(), tertiary())[index % 5]
        x, y = rng.randrange(0, w, 24), rng.randrange(0, h, 24)
        path = QPainterPath(QPointF(x, y))
        for _ in range(3):
            run = rng.randrange(2, 8) * 24 * rng.choice((-1, 1))
            bend = 24 * rng.choice((-1, 1))
            path.lineTo(x + run, y)
            x, y = x + run + abs(bend) * (1 if run > 0 else -1), y + bend
            path.lineTo(x, y)
        painter.setPen(QPen(_tone(color, 48), 1.5))
        painter.drawPath(path)
        painter.setPen(QPen(_tone(color, 110), 1.5))
        painter.drawEllipse(QPointF(x, y), 3.5, 3.5)


def hud(painter: QPainter, w: int, h: int) -> None:
    painter.setPen(QPen(_tone(secondary(), 16), 1))
    for x in range(0, w, 48):
        painter.drawLine(x, 0, x, h)
    for y in range(0, h, 48):
        painter.drawLine(0, y, w, y)
    cx, cy = w * 0.78, h * 0.36
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for radius, color, alpha, span in ((0.30, secondary(), 60, 250), (0.25, secondary(), 35, 360), (0.19, primary(), 80, 110), (0.12, tertiary(), 80, 200)):
        r = h * radius
        painter.setPen(QPen(_tone(color, alpha), 2))
        painter.drawArc(QRectF(cx - r, cy - r, 2 * r, 2 * r), int(radius * 3600) * 16, span * 16)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(_tone(primary(), 34))
    for index in range(14):  # hazard stripes, bottom left
        x = index * 30
        painter.drawPolygon([QPointF(x, h), QPointF(x + 14, h), QPointF(x + 44, h - 30), QPointF(x + 30, h - 30)])
    font = QFont(FAMILY)
    font.setPixelSize(max(60, h // 5))
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(_tone(tertiary(), 26))
    painter.drawText(QRectF(0, 0, w - 24, h - 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom, "NC//27")


_CITY_RED, _CITY_CYAN, _CITY_YELLOW = "#ff3b4e", "#3ee7e0", "#fcee21"  # fixed: the scene keeps its colors


def _shape(p: QPainter, points, color: str) -> None:
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(color))
    p.drawPolygon([QPointF(*point) for point in points])


def _line(p: QPainter, start, end, color, width: float) -> None:
    p.setPen(QPen(QColor(color), width))
    p.drawLine(QPointF(*start), QPointF(*end))


def megatower(p: QPainter, w: int, h: int) -> None:
    u, rng = h/1000, random.Random(11)
    sky = QLinearGradient(0, 0, 0, h)
    sky.setColorAt(0, QColor(BG)); sky.setColorAt(1, QColor("#3a0d1c"))
    p.fillRect(0, 0, w, h, sky)
    _glow(p, w * 0.7, h * 0.62, 430 * u, _CITY_RED, 90)
    p.setPen(Qt.PenStyle.NoPen); p.setBrush(_tone(_CITY_RED, 150))
    p.drawEllipse(QPointF(w*.7, h*.56), 190*u, 190*u)
    for color, lo, hi, lit in (("#1c0f1d", 180, 500, 70), ("#0b0a12", 90, 330, 130)):
        x = 0
        while x < w:
            bw, bh = rng.uniform(60, 150)*u, rng.uniform(lo, hi)*u
            top = h-bh
            _shape(p, [(x, h), (x, top+18*u), (x+18*u, top), (x+bw-6*u, top), (x+bw-6*u, h)], color)
            tint = rng.choice((_CITY_CYAN, _CITY_YELLOW, _CITY_RED))
            for i in range(int(bh/(26*u))-1):
                if rng.random() < .3:
                    p.fillRect(QRectF(x+12*u, top+(30+i*26)*u, rng.uniform(.2, .7)*bw, 3*u), _tone(tint, lit))
            if rng.random() < .3:
                _line(p, (x+bw/2, top), (x+bw/2, top-70*u), color, 3*u)
                p.fillRect(QRectF(x+bw/2-3*u, top-76*u, 6*u, 6*u), _tone(_CITY_RED, 230))
            x += bw
    for y in (300, 345):
        _line(p, (0, y*u), (w, (y-90)*u), _tone(_CITY_CYAN, 50), 1.5*u)


DESIGNS = {
    "horizon": ("Neon horizon", neon_horizon),
    "city": ("Night city", night_city),
    "circuit": ("Circuit", circuit),
    "hud": ("HUD", hud),
    "tower": ("Megatower", megatower),
}


def paint_background(design: str, painter: QPainter, width: int, height: int) -> None:
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.fillRect(0, 0, width, height, QColor(BG))
    DESIGNS[design][1](painter, width, height)
    painter.restore()