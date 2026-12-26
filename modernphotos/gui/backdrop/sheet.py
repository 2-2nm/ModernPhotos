from PySide6.QtCore import QRect
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QWidget

from .. import skins
from ..theme import theme
from .layer import backdrop


def paint_sheet(painter: QPainter, widget: QWidget, rect: QRect) -> bool:
    """For pages inside the content panel: the window background plus the skin's sheet tint over it."""
    if not backdrop().paint(painter, widget, rect):
        return False
    tint = skins.current().layer_color(theme.palette())
    if tint is not None:
        painter.fillRect(rect, tint)
    return True
