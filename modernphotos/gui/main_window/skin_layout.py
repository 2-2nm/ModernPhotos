from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QWidget

from .. import skins
from ..backdrop import backdrop
from ..theme import theme


class ContentPanel(QWidget):
    """Everything beside the sidebar. The skin draws it."""

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        skins.current().paint_content(painter, self.rect(), theme.palette(), backdrop().active() or backdrop().translucent())
        painter.end()
