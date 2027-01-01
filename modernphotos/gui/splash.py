"""The card shown while the library loads. It does not move: the UI thread is busy then."""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QSplashScreen

from ..config import APP_TITLE
from . import skins
from .theme import theme

WIDTH, HEIGHT = 360, 232
CARD = QRectF(0.0, 10.0, 360.0, 222.0)  # the space above is for what sits on top of the card
LOGO = QRectF(144.0, 44.0, 72.0, 72.0)
TITLE = QRectF(0.0, 132.0, 360.0, 30.0)
STATUS = QRectF(0.0, 168.0, 360.0, 20.0)


def splash_pixmap(ratio: float) -> QPixmap:
    """The splash in the current skin and theme."""
    skin, palette = skins.current(), theme.palette()
    card = QPixmap(round(WIDTH * ratio), round(HEIGHT * ratio))
    card.setDevicePixelRatio(ratio)
    card.fill(Qt.GlobalColor.transparent)  # rounded and cut corners show the desktop
    painter = QPainter(card)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.setFont(QFont(skin.font_family) if skin.font_family else QApplication.font())
    painter.save()
    skin.paint_splash_card(painter, CARD, palette)
    painter.restore()
    painter.save()
    skin.paint_splash_logo(painter, LOGO)
    painter.restore()
    painter.save()
    skin.paint_splash_title(painter, TITLE, APP_TITLE, palette)
    painter.restore()
    font = painter.font()
    font.setPixelSize(12)
    font.setBold(False)
    painter.setFont(font)
    painter.setPen(QColor(palette.text_dim))
    painter.drawText(STATUS, Qt.AlignmentFlag.AlignCenter, "Loading your library...")
    painter.end()
    return card


def create_splash() -> QSplashScreen:
    splash = QSplashScreen(splash_pixmap(QApplication.primaryScreen().devicePixelRatio()))
    splash.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    return splash
