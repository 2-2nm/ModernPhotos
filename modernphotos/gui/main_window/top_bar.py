from PySide6.QtCore import QEvent, QPoint, QRect, QRectF, QSize, QTimer, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QPushButton, QToolButton, QWidget

from ...config import APP_TITLE
from ..common.branding import logo_pixmap
from ..common.icons import draw_icon, icon
from .. import skins
from ..theme import theme


PILL_HEIGHT = 46
TOP_BAR_HEIGHT = 66


class CaptionButton(QToolButton):
    def __init__(self, name: str, close: bool = False, parent=None):
        super().__init__(parent)
        self.setObjectName("CaptionClose" if close else "Caption")
        self.setFixedSize(34, 32)
        self.setIconSize(QSize(14, 14))
        self.set_glyph(name)

    def set_glyph(self, name: str) -> None:
        self.setIcon(icon(name, "#f2f2f2", 14))


class CornerCloseButton(CaptionButton):
    """Close button whose hit area stretches to the window's top-right corner.

    The visible button keeps its 34x32 size, but the widget itself extends up and to the right
    edge of the window, so flinging the mouse into the corner still hits it (like native Windows).
    """

    VISUAL = QSize(34, 32)

    def __init__(self, parent=None):
        super().__init__("close", close=True, parent=parent)
        self.setObjectName("CaptionCornerClose")
        # CaptionButton pins itself to 34x32; this one must be free to stretch to the window corner.
        self.setMinimumSize(0, 0)
        self.setMaximumSize(16777215, 16777215)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self._visual_top = 0

    def place(self, visual_left: int, visual_top: int, right_edge: int) -> None:
        """Position so the visible part sits at (visual_left, visual_top) and the hit area reaches the corner."""
        self._visual_top = visual_top
        self.setGeometry(
            visual_left, 0, max(self.VISUAL.width(), right_edge - visual_left), visual_top + self.VISUAL.height()
        )
        self.raise_()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        visual = QRectF(0, self._visual_top, self.VISUAL.width(), self.VISUAL.height())
        radius = getattr(skins.current(), "caption_radius", 16)
        if self.isDown():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#a52315"))
            painter.drawRoundedRect(visual, radius, radius)
        elif self.underMouse():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#c42b1c"))
            painter.drawRoundedRect(visual, radius, radius)
        size = self.iconSize()
        icon_rect = QRect(
            round(visual.center().x() - size.width() / 2),
            round(visual.center().y() - size.height() / 2),
            size.width(),
            size.height(),
        )
        self.icon().paint(painter, icon_rect)
        painter.end()


class DropdownToolButton(QToolButton):
    def __init__(self, icon_name: str, text: str, tooltip: str, parent=None):
        super().__init__(parent)
        self.setObjectName("Tool")
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.setIcon(icon(icon_name))
        self.setIconSize(QSize(18, 18))
        self.setText(text)
        self.setToolTip(tooltip)

    def sizeHint(self) -> QSize:
        hint = super().sizeHint()
        return QSize(hint.width() + 16, hint.height())

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        draw_icon(
            painter,
            "chevron-down",
            QRectF(self.width() - 18, (self.height() - 10) / 2, 10, 10),
            (self.underMouse() and getattr(skins.current(), "hover_icon_color", None)) or theme.palette().icon,
            stroke=2.2,
        )
        painter.end()


class _TopBarOverlay(QWidget):
    """Transparent decoration layer painted above top-bar pills (e.g. Winter snow caps)."""

    def __init__(self, bar: "TopBar"):
        super().__init__(bar)
        self._bar = bar
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        skins.current().paint_top_bar_decorations(painter, self._bar, theme.palette())
        painter.end()


class TopBar(QWidget):
    """Row of floating pills above the photos: title, search, toolbar and window buttons."""

    def __init__(self, search: QLineEdit, window: QMainWindow, title_pill: QWidget, toolbar_pill: QWidget):
        super().__init__(window)
        self.setObjectName("TopBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(TOP_BAR_HEIGHT)
        self._window = window
        self.title_pill = title_pill
        self.toolbar_pill = toolbar_pill

        # The search box is not part of the layout: it is centred on the bar by _place_search, so it
        # stays in the middle on the gallery page and on the settings page (where the toolbar is hidden).
        self._search = search
        search.setParent(self)
        search.setFixedHeight(PILL_HEIGHT)

        self.minimize_button = CaptionButton("min", parent=self)
        self.maximize_button = CaptionButton("max", parent=self)
        self.close_button = CornerCloseButton(parent=self)
        self.minimize_button.setToolTip("Minimize")
        self.close_button.setToolTip("Close")
        self.minimize_button.clicked.connect(window.showMinimized)
        self.maximize_button.clicked.connect(self.toggle_maximized)
        self.close_button.clicked.connect(window.close)
        self.sync_maximized()

        controls = QFrame(self)
        controls.setObjectName("Pill")
        controls.setProperty("dragRegion", True)
        controls.setFixedHeight(PILL_HEIGHT)
        controls_layout = QHBoxLayout(controls)
        controls_layout.setContentsMargins(4, 0, 4, 0)
        controls_layout.setSpacing(0)
        controls_layout.addWidget(self.minimize_button)
        controls_layout.addWidget(self.maximize_button)
        # Placeholder: the real close button floats above it and extends to the window corner.
        self._close_slot = QWidget(controls)
        self._close_slot.setFixedSize(CornerCloseButton.VISUAL)
        controls_layout.addWidget(self._close_slot)
        self._controls = controls
        controls.installEventFilter(self)  # the floating close button follows this box

        # Shown by skins with a title bar: brand on the left, "Add folder" and Settings beside the window buttons.
        self.logo = QLabel(self)
        self.logo.setPixmap(logo_pixmap(20))
        self.app_name = QLabel(APP_TITLE, self)
        self.app_name.setObjectName("AppName")
        self.add_folder_button = QPushButton(" Add folder", self)
        self.add_folder_button.setObjectName("TitleButton")
        self.add_folder_button.setIcon(icon("add-folder"))
        self.settings_button = QToolButton(self)
        self.settings_button.setObjectName("Tool")
        self.settings_button.setIcon(icon("settings"))
        self.settings_button.setIconSize(QSize(18, 18))
        self.settings_button.setToolTip("Settings")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 12, 12, 8)
        layout.setSpacing(10)
        layout.addWidget(title_pill)
        layout.addStretch(1)
        layout.addWidget(toolbar_pill)
        layout.addWidget(controls)
        self._overlay = _TopBarOverlay(self)
        self._overlay.setGeometry(self.rect())
        self._overlay.raise_()
        self.apply_skin()

    def apply_skin(self) -> None:
        skin = skins.current()
        metrics = skin.metrics
        layout = self.layout()
        while layout.count():
            layout.takeAt(0)
        for widget in (self.logo, self.app_name, self.add_folder_button, self.settings_button):
            widget.hide()
        skin.arrange_top_bar(self, layout)
        layout.addWidget(self._controls)
        self.setFixedHeight(metrics.top_bar_height)
        self._controls.setFixedHeight(min(PILL_HEIGHT, metrics.top_bar_height))
        self._search.setFixedHeight(metrics.search_height)
        if hasattr(self, "_overlay"):
            self._overlay.setGeometry(self.rect())
            self._overlay.raise_()
            self._overlay.update()

    def _place_close_button(self) -> None:
        box = self._controls.geometry()
        left = box.right() + 1 - 4 - CornerCloseButton.VISUAL.width()
        top = box.top() + (box.height() - CornerCloseButton.VISUAL.height()) // 2
        self.close_button.place(left, top, self.width())

    def eventFilter(self, watched, event) -> bool:
        # A skin change moves the box only when the layout runs, after TopBar's own resize.
        if watched is self._controls and event.type() in (QEvent.Type.Move, QEvent.Type.Resize):
            self._place_close_button()
        return super().eventFilter(watched, event)

    SEARCH_MIN_WIDTH = 140
    SEARCH_GAP = 10

    def _place_search(self) -> None:
        """Centre the search box on the *window* (not on the strip beside the sidebar), as wide as
        fits between its neighbours."""
        controls = self._controls.geometry()
        if controls.width() <= 0:
            return
        metrics = skins.metrics()
        left, right = skins.current().search_bounds(self)
        left += self.SEARCH_GAP
        right -= self.SEARCH_GAP
        fits = right - left >= self.SEARCH_MIN_WIDTH
        self._search.setVisible(fits)
        if not fits:
            return
        centre = self.mapFrom(self._window, QPoint(self._window.width() // 2, 0)).x()
        x, width = skins.current().search_span(left, right, centre, metrics.search_max_width)
        width = max(self.SEARCH_MIN_WIDTH, width)
        x = max(left, min(x, right - width))
        top = skins.current().search_top(controls, metrics.search_height)
        self._search.setGeometry(x, top, width, metrics.search_height)
        self._search.raise_()
        if hasattr(self, "_overlay"):
            self._overlay.raise_()  # the search box must stay under the decorations (snow cap)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        skins.current().paint_top_bar_background(painter, self, theme.palette())
        painter.end()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._place_close_button()
        self._place_search()
        if hasattr(self, "_overlay"):
            self._overlay.setGeometry(self.rect())
            self._overlay.raise_()
            self._overlay.update()

    def event(self, event) -> bool:
        handled = super().event(event)
        if event.type() == QEvent.Type.LayoutRequest:
            self._place_search()  # a pill appeared, disappeared or changed size
            if hasattr(self, "_overlay"):
                self._overlay.update()
        return handled

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._place_close_button()
        self._place_search()
        QTimer.singleShot(0, self._place_close_button)
        QTimer.singleShot(0, self._place_search)

    def toggle_maximized(self) -> None:
        if self._window.isMaximized():
            self._window.showNormal()
        else:
            self._window.showMaximized()

    def sync_maximized(self) -> None:
        maximized = self._window.isMaximized()
        self.maximize_button.set_glyph("restore" if maximized else "max")
        self.maximize_button.setToolTip("Restore" if maximized else "Maximize")

    # Dragging and snapping are delegated to the OS so Aero snap / maximize-by-drag work.
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self._window.windowHandle()
            if handle is not None and handle.startSystemMove():
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle_maximized()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)