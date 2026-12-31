from math import pi, sin

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QImage, QLinearGradient, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget

from ...config import APP_TITLE
from ..common.branding import logo_pixmap
from ..common.icons import icon, themed_pixmap
from ..common.motion import FrameAnimation, decelerate, make_animation
from .. import skins
from ..theme import theme
from ..theme.preferences import prefs
from .background import DEFAULT_CROP, BackgroundRenderer, background_pixmap, cached_image, crop_region, parse_crop
from .metrics import (
    COMPACT_INNER_WIDTH,
    DEFAULT_EXPANDED_WIDTH,
    HANDLE_GAP,
    HANDLE_WIDTH,
    MAX_EXPANDED_WIDTH,
    MIN_EXPANDED_WIDTH,
    SIDEBAR_DURATION,
    TITLE_MIN_WIDTH,
    TREE_PADDING,
)
from .resize_handle import SidebarResizeHandle
from .tree import NavTree


MENU_SQUEEZE_MS = 800
MENU_SQUEEZE_DEPTH = 0.80


class _BrandLogoLabel(QLabel):
    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        skins.current().paint_sidebar_logo(painter, QRectF(self.rect()))
        painter.end()


class SidebarCard(QFrame):
    """The floating sidebar panel; optionally shows a dimmed picture behind its contents."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._picture: QPixmap | None = None
        self._dim = 0.6
        self._crop = DEFAULT_CROP
        self._framed: QPixmap | None = None
        self._framed_key: tuple | None = None

    def set_picture(self, picture: QPixmap | None, dim: float, crop=DEFAULT_CROP) -> None:
        self._picture = picture
        self._dim = max(0.0, min(1.0, dim))
        self._crop = crop
        self._framed = None
        self._framed_key = None
        self.update()

    def set_dim(self, dim: float) -> None:
        dim = max(0.0, min(1.0, dim))
        if dim == self._dim:
            return
        self._dim = dim
        self.update()

    def _framed_picture(self, picture: QPixmap, inner: QRectF) -> QPixmap:
        ratio = self.devicePixelRatioF()
        size = (max(1, round(inner.width() * ratio)), max(1, round(inner.height() * ratio)))
        key = (picture.cacheKey(), self._crop, size, ratio)
        if self._framed is not None and self._framed_key == key:
            return self._framed
        x, y, width, height = crop_region(picture.width(), picture.height(), size[0] / size[1], *self._crop)
        framed = QPixmap(size[0], size[1])
        painter = QPainter(framed)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(QRectF(0, 0, size[0], size[1]), picture, QRectF(x, y, width, height))
        painter.end()
        framed.setDevicePixelRatio(ratio)
        self._framed, self._framed_key = framed, key
        return framed

    def paintEvent(self, event) -> None:
        super().paintEvent(event)  # the themed fill and border
        picture = self._picture
        compact = getattr(self.parentWidget(), "_compact_visuals", False)
        if picture is None or picture.isNull():
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            skins.current().paint_sidebar_card(painter, QRectF(self.rect()), theme.palette(), compact)
            painter.end()
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        inner = QRectF(self.rect()).adjusted(1, 1, -1, -1)  # inside the 1 px border
        clip = QPainterPath()
        radius = max(0, skins.metrics().sidebar_card_radius - 1)
        clip.addRoundedRect(inner, radius, radius)
        painter.setClipPath(clip)
        # Show the chosen part of the picture, stretched over the whole panel. The part is stored as
        # centre + zoom, so it follows the panel when the sidebar is dragged to another width.
        painter.drawPixmap(inner.topLeft(), self._framed_picture(picture, inner))
        # The sidebar's own color over it keeps text readable in both themes; a bit denser at the top,
        # where the logo and navigation sit, so the picture shows more towards the bottom.
        tone = QColor(theme.palette().float_bg)
        gradient = QLinearGradient(inner.topLeft(), inner.bottomLeft())
        for position, alpha in ((0.0, min(1.0, self._dim + 0.2)), (1.0, self._dim)):
            color = QColor(tone)
            color.setAlphaF(alpha)
            gradient.setColorAt(position, color)
        painter.fillRect(inner, gradient)
        painter.setClipping(False)
        skins.current().paint_sidebar_card(painter, QRectF(self.rect()), theme.palette(), compact)
        painter.end()


def compact_width() -> int:
    left, _, right, _ = skins.metrics().sidebar_margins
    return left + (skins.current().compact_inner_width or COMPACT_INNER_WIDTH) + right


class Sidebar(QWidget):
    width_changed = Signal(int)
    width_animation_started = Signal(int, int)  # start width, end width
    compact_chosen = Signal(bool)  # collapsed / expanded with the menu button (not by a narrow window)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._expanded_width = DEFAULT_EXPANDED_WIDTH
        self._compact = False
        self._compact_visuals = False
        self._narrow_window = False
        self._auto_collapsed = False
        self._width_animation: FrameAnimation | None = None
        self.setFixedWidth(self._expanded_width)

        self.card = SidebarCard(self)
        self.card.setObjectName("SidebarCard")
        self.card.setProperty("dragRegion", True)

        # The hamburger button (as in Windows Photos) sits on its own row under the logo, in line with
        # the navigation icons below it, and is what collapses / expands the navigation.
        # The logo and title are branding only; clicking them does nothing.
        self.menu_button = QToolButton()
        self.menu_button.setObjectName("SidebarMenu")
        self.menu_button.setIcon(icon("menu"))
        self.menu_button.setIconSize(QSize(18, 18))
        self.menu_button.setFixedSize(QSize(34, 34))
        self.menu_button.setToolTip("Navigation")
        self.menu_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.menu_button.clicked.connect(self._toggle_by_user)
        self._menu_squeeze = make_animation(self, MENU_SQUEEZE_MS, decelerate())
        self._menu_squeeze.valueChanged.connect(self._on_menu_squeeze)
        self._menu_squeeze.finished.connect(lambda: self.menu_button.setIcon(icon("menu")))
        self.logo_label = _BrandLogoLabel()
        self.logo_label.setObjectName("SidebarLogo")
        self.logo_label.setPixmap(logo_pixmap(26, skins.current().logo_file))
        self.logo_label.setFixedSize(QSize(34, 34))
        self.logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_label = QLabel(APP_TITLE)
        self.title_label.setObjectName("SidebarTitle")

        self.tree = NavTree(self)

        self._header = QHBoxLayout()
        self._header.setSpacing(8)
        self._header.addWidget(self.logo_label)
        self._header.addWidget(self.title_label)
        self._header.addStretch(1)

        self._menu_row = QHBoxLayout()
        self._menu_row.addWidget(self.menu_button)
        self._menu_row.addStretch(1)

        tree_row = QHBoxLayout()
        tree_row.setContentsMargins(TREE_PADDING, 0, TREE_PADDING, 12)
        tree_row.addWidget(self.tree)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)
        card_layout.addLayout(self._header)
        card_layout.addLayout(self._menu_row)
        self._menu_gap = QWidget()
        self._footer = QWidget()
        card_layout.addWidget(self._menu_gap)
        card_layout.addLayout(tree_row, 1)
        card_layout.addWidget(self._footer)
        self._apply_skin_spacing()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(*skins.metrics().sidebar_margins)
        layout.setSpacing(0)
        layout.addWidget(self.card)
        self._set_compact_visuals(False)

        self._handle = SidebarResizeHandle(self)
        self._position_handle()
        self._renderer = BackgroundRenderer(self)
        self._renderer.rendered.connect(self._on_rendered, Qt.ConnectionType.QueuedConnection)
        self.refresh_background()
        prefs().changed.connect(self._on_preference_changed)

    def _on_preference_changed(self, key: str) -> None:
        if key == "sidebar_bg_dim":
            self.card.set_dim(prefs().get(key) / 100)
        elif key == "sidebar_bg_blur":
            self._refresh_blur()
        elif key.startswith("sidebar_bg_"):
            self.refresh_background()

    def _refresh_blur(self) -> None:
        store = prefs()
        if store.get("sidebar_bg_mode") != "picture":
            return
        path, blur = store.get("sidebar_bg_path"), store.get("sidebar_bg_blur")
        image = cached_image(path, blur)
        if image is not None:
            self._show_image(image)
        else:
            self._renderer.request(path, blur)

    def _on_rendered(self, path: str, blur: int, image: QImage) -> None:
        store = prefs()
        if store.get("sidebar_bg_mode") == "picture" and (path, blur) == (
            store.get("sidebar_bg_path"),
            store.get("sidebar_bg_blur"),
        ):
            self._show_image(image)

    def _show_image(self, image: QImage) -> None:
        store = prefs()
        self.card.set_picture(
            QPixmap.fromImage(image), store.get("sidebar_bg_dim") / 100, parse_crop(store.get("sidebar_bg_crop"))
        )

    def refresh_background(self) -> None:
        store = prefs()
        picture = None
        if store.get("sidebar_bg_mode") == "picture":
            picture = background_pixmap(store.get("sidebar_bg_path"), store.get("sidebar_bg_blur"))
        self.card.set_picture(picture, store.get("sidebar_bg_dim") / 100, parse_crop(store.get("sidebar_bg_crop")))
        self._sync_float_tint()

    def _sync_float_tint(self) -> None:
        """Without a sidebar picture the panel is a plain floating plate and follows the opacity setting."""
        tint = prefs().get("sidebar_bg_mode") != "picture"
        if self.card.property("floatTint") != tint:
            self.card.setProperty("floatTint", tint)
            self.card.style().unpolish(self.card)
            self.card.style().polish(self.card)

    def background_size(self) -> QSize:
        """Size of the panel the picture is shown in; the collapsed rail counts as the expanded panel."""
        left, _, right, _ = skins.metrics().sidebar_margins
        width = self._expanded_width - left - right if self._compact else self.card.width()
        return QSize(max(1, width), max(1, self.card.height()))

    def _sync_brand(self) -> None:
        """The title is hidden in the compact rail, and also gives way when the panel is too narrow
        to hold it next to the logo."""
        self.logo_label.setVisible(skins.current().show_sidebar_brand)
        self.title_label.setVisible(skins.current().show_sidebar_brand and not self._compact_visuals and self.width() >= TITLE_MIN_WIDTH)

    def _set_compact_visuals(self, compact: bool) -> None:
        self._compact_visuals = compact
        self._apply_skin_spacing()
        # a skin paints differently when collapsed: repaint the whole card, not only the parts that moved
        self.card.update()
        self._sync_brand()
        right = 0 if compact else 12
        self._header.setContentsMargins(12, 14, right, 2)
        self._menu_row.setContentsMargins(12, 0, right, 0)

    def _apply_skin_spacing(self) -> None:
        skin = skins.current()
        self.logo_label.setPixmap(logo_pixmap(26, skin.logo_file))
        self._menu_gap.setFixedHeight(skin.sidebar_menu_gap)
        # no footer in the collapsed sidebar (no artwork there) or in a low window
        roomy = not getattr(self, "_compact_visuals", False) and self.height() >= 520
        self._footer.setFixedHeight(skin.sidebar_footer if roomy else 0)

    def apply_skin(self) -> None:
        self.layout().setContentsMargins(*skins.metrics().sidebar_margins)
        self._apply_skin_spacing()
        self._set_compact_visuals(self._compact_visuals)
        if self._compact:
            self.setFixedWidth(compact_width())
        self.card.update()
        self.logo_label.update()
        self.tree.viewport().update()
        self._position_handle()

    def expanded_width(self) -> int:
        return self._expanded_width

    def set_expanded_width(self, width: int, persist: bool = False) -> None:
        clamped = max(MIN_EXPANDED_WIDTH, min(MAX_EXPANDED_WIDTH, int(width)))
        self._expanded_width = clamped
        if self._compact:
            self._compact = False
            self.tree.actions_visible = True
            self.tree.set_compact(False)
            self._set_compact_visuals(False)
        self.setFixedWidth(clamped)
        self.tree.viewport().update()
        if persist:
            self.width_changed.emit(clamped)

    def _apply_drag_width(self, raw_width: int) -> None:
        if self._compact:  # the collapsed rail has one width; only the menu button opens it
            return
        self._auto_collapsed = False
        if self._width_animation is not None:
            self._width_animation.stop()
        self.tree.layout_width = 0
        target = max(MIN_EXPANDED_WIDTH, min(MAX_EXPANDED_WIDTH, raw_width))
        self._expanded_width = target
        self.setFixedWidth(target)
        self.tree.viewport().update()

    def _finish_drag(self) -> None:
        if not self._compact:
            self.width_changed.emit(self._expanded_width)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._apply_skin_spacing()  # the footer depends on the height
        self._position_handle()
        self._sync_brand()

    def _position_handle(self) -> None:
        """The grip sits just outside the card, on the window: a child of the sidebar would be clipped to it."""
        host = self.parentWidget() or self
        if self._handle.parentWidget() is not host:
            self._handle.setParent(host)
        card_right = self.width() - skins.metrics().sidebar_margins[2]
        left = card_right + HANDLE_GAP + (0 if host is self else self.x())
        top = 0 if host is self else self.y()
        self._handle.setGeometry(left, top, HANDLE_WIDTH, self.height())
        self._handle.setVisible(not self.isHidden() and not self._compact)
        self._handle.raise_()

    def moveEvent(self, event) -> None:
        super().moveEvent(event)
        self._position_handle()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._position_handle()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._handle.hide()

    def set_auto_compact(self, narrow: bool) -> None:
        if narrow == self._narrow_window:
            return
        self._narrow_window = narrow
        if narrow and not self._compact:
            self.toggle_compact()
            self._auto_collapsed = True
        elif not narrow and self._auto_collapsed and self._compact:
            self.toggle_compact()

    def _on_menu_squeeze(self, value: float) -> None:
        """The hamburger's lines shrink from both ends towards the middle, then grow back."""
        source = themed_pixmap("menu", "icon", 18)
        size = source.deviceIndependentSize()
        width = size.width() * (1.0 - MENU_SQUEEZE_DEPTH * sin(pi * min(1.0, max(0.0, value))))
        frame = QPixmap(source.size())
        frame.setDevicePixelRatio(source.devicePixelRatio())
        frame.fill(Qt.GlobalColor.transparent)
        painter = QPainter(frame)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        target = QRectF((size.width() - width) / 2, 0.0, width, size.height())
        painter.drawPixmap(target, source, QRectF(source.rect()))
        painter.end()
        self.menu_button.setIcon(QIcon(frame))

    def _toggle_by_user(self) -> None:
        self.toggle_compact()
        self.compact_chosen.emit(self._compact)

    def restore_compact(self) -> None:
        """Start collapsed, without the animation."""
        self._compact = True
        self.tree.actions_visible = False
        self.tree.set_compact(True)
        self._set_compact_visuals(True)
        self.setFixedWidth(compact_width())
        self._position_handle()

    def toggle_compact(self) -> None:
        self._menu_squeeze.stop()
        self._menu_squeeze.start()
        self._auto_collapsed = False
        self._compact = not self._compact
        if self._compact:
            # Labels, chevrons and "+" disappear immediately; only the width animates.
            self.tree.actions_visible = False
            self.tree.set_compact(True)
            self._set_compact_visuals(True)
        else:
            self.tree.actions_visible = False  # shown again once the panel is wide
            self.tree.set_compact(False)

        if self._width_animation is not None:
            self._width_animation.stop()
            self._width_animation.deleteLater()
        start = self.width()
        end = compact_width() if self._compact else self._expanded_width
        self.tree.layout_width = 0 if self._compact else self.tree.viewport().width() + end - start
        self._position_handle()  # the grip goes away with the labels
        animation = FrameAnimation(self, SIDEBAR_DURATION, decelerate())
        animation.valueChanged.connect(lambda value: self.setFixedWidth(round(start + (end - start) * value)))

        def finished() -> None:
            self.setFixedWidth(end)
            self.tree.layout_width = 0
            self.tree.actions_visible = not self._compact
            if not self._compact:
                self._set_compact_visuals(False)
            self.tree.viewport().update()

        animation.finished.connect(finished)
        self._width_animation = animation
        # Lets the photo area lay out once for its final width and glide there.
        self.width_animation_started.emit(start, end)
        animation.start()