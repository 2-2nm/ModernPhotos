from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QFrame, QToolButton

from .chamfer import Chamfer
from .outline import FocusOutline
from .palette import FAMILY, HEADER_CENTRE, primary
from .wordmark import wordmark

CAPTION_HEIGHT = 2 * HEADER_CENTRE


def prompt_icon() -> QIcon:
    picture = QPixmap(32, 32)
    picture.fill(Qt.GlobalColor.transparent)
    painter = QPainter(picture)
    font = QFont(FAMILY)
    font.setPixelSize(24)
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(QColor(primary()))
    painter.drawText(picture.rect(), Qt.AlignmentFlag.AlignCenter, ">_")
    painter.end()
    return QIcon(picture)


class Shell:
    def __init__(self, window) -> None:
        sidebar = window._sidebar
        self._window = window
        self._sidebar = sidebar
        cards = [frame for frame in sidebar.findChildren(QFrame) if type(frame).__name__ == "SidebarCard"]
        self._chamfer = Chamfer([window._search, *cards])
        self._outline = FocusOutline(window._search)
        self._search_icon = window._search_action.icon()
        window._search_action.setIcon(prompt_icon())
        sidebar.title_label.setPixmap(wordmark(window.devicePixelRatioF()))
        self._menu = sidebar.menu_button
        self._menu.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        sidebar.width_animation_started.connect(self._sync_menu)  # every collapse / expand
        self._sync_menu()
        self._controls_height = window._top_bar._controls.height()
        window._top_bar._controls.setFixedHeight(CAPTION_HEIGHT)
        window._top_bar.layout().setAlignment(window._top_bar._controls, Qt.AlignmentFlag.AlignTop)

    def _sync_menu(self, *_) -> None:
        self._menu.setText("»" if self._sidebar._compact else "«")

    def remove(self) -> None:
        self._chamfer.remove()
        self._outline.remove()
        self._window._top_bar._controls.setFixedHeight(self._controls_height)
        self._window._search_action.setIcon(self._search_icon)
        self._sidebar.title_label.setText(self._window.windowTitle() or "Modern Photos")
        self._sidebar.width_animation_started.disconnect(self._sync_menu)
        self._menu.setText("")
        self._menu.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self._window._top_bar.layout().setAlignment(self._window._top_bar._controls, Qt.Alignment())
