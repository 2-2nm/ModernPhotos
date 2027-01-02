"""The list that opens beside the collapsed rail for a section (folders, dates, ...), as in Windows Photos."""

from typing import TYPE_CHECKING

from PySide6.QtCore import QEasingCurve, QPoint, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QStyle, QStyledItemDelegate, QTreeWidget, QTreeWidgetItem, QVBoxLayout

from .. import skins
from ..common.frost import frosted_backdrop
from ..common.icons import draw_icon
from ..common.motion import FrameAnimation, SmoothWheelMixin, make_animation
from ..theme import theme
from .metrics import INDENT, KIND_ROLE, PATH_ROLE, ROW_HEIGHT, SCOPE_KINDS
from .nav_delegate import ICON_NAMES, ITEM_POINT_SIZE, sidebar_font, tone

if TYPE_CHECKING:
    from .tree import NavTree


WIDTH = 248
PADDING = 6
CHEVRON_ZONE = 34
RADIUS = 8  # as the right-click menus
ADD_FOLDER = "add-folder"
MAX_ROWS = 7  # longer lists scroll
OPEN_FROM = 0.35  # share of its height the flyout starts dropping down from
DROP_MS = 260
# gentler than the app's decelerate curve, which covers most of the way in the first frames
DROP_CURVE = QEasingCurve.Type.OutCubic


class _Delegate(QStyledItemDelegate):
    def __init__(self, view: "_List"):
        super().__init__(view)
        self._view = view

    def sizeHint(self, option, index) -> QSize:
        return QSize(option.rect.width(), self._view.row_height(self._view.itemFromIndex(index)))

    def paint(self, painter, option, index) -> None:
        item = self._view.itemFromIndex(index)
        if option.rect.height() <= 0:
            return
        painter.save()
        if item in self._view.moving:  # slides out from under the row above, fading with it
            painter.setClipRect(option.rect)
            painter.setOpacity(self._view.scale)
            option.rect = QRect(option.rect.left(), option.rect.bottom() + 1 - ROW_HEIGHT, option.rect.width(), ROW_HEIGHT)
        self._paint_row(painter, option, item)
        painter.restore()

    def _paint_row(self, painter, option, item) -> None:
        source = self._view.source(item)
        row = QRect(0, option.rect.top() + 1, self._view.viewport().width(), option.rect.height() - 2)
        current = source is not None and source is self._view.nav.currentItem()
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        marked = current and skins.current().flyout_header > 0  # filled like the sidebar's selected row
        ink = tone("nav_active_fg" if marked else "text")
        if current or option.state & QStyle.StateFlag.State_MouseOver:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(tone("nav_active_bg" if marked else "sidebar_hover"))
            painter.drawPath(skins.current().tile_path(QRectF(row), 6))
        left = 12 + INDENT * self._view.depth(item)
        centre = row.center().y()
        kind = source.data(0, KIND_ROLE) if source is not None else ADD_FOLDER
        name = ADD_FOLDER if kind == ADD_FOLDER else ICON_NAMES.get(kind, "folder")
        draw_icon(painter, name, QRectF(left, centre - 8.5, 17, 17), ink, stroke=1.7)
        painter.setFont(sidebar_font(painter.font(), ITEM_POINT_SIZE, QFont.Weight.Bold if current else QFont.Weight.DemiBold))
        painter.setPen(ink)
        width = max(0, row.width() - left - 27 - CHEVRON_ZONE)
        text = painter.fontMetrics().elidedText(item.text(0), Qt.TextElideMode.ElideRight, width)
        painter.drawText(left + 27, round(centre + painter.fontMetrics().capHeight() / 2), text)
        if source is not None and source.childCount() > 0:
            chevron = "chevron-down" if item.isExpanded() and item is not self._view.closing else "chevron-right"
            draw_icon(painter, chevron, QRectF(row.right() - 24, centre - 6, 12, 12), ink if marked else tone("text_muted"), stroke=2.0)
        painter.restore()


class _List(SmoothWheelMixin, QTreeWidget):
    def __init__(self, nav: "NavTree", section: QTreeWidgetItem, parent):
        super().__init__(parent)
        self.nav = nav
        self._sources: list[QTreeWidgetItem] = []
        # a folder opening or closing: its rows grow from 0 to full height, or back
        self.moving: list[QTreeWidgetItem] = []
        self.scale = 1.0
        self.closing: QTreeWidgetItem | None = None
        self._unfold: FrameAnimation | None = None
        self.setHeaderHidden(True)
        self.setRootIsDecorated(False)
        self.setIndentation(0)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setExpandsOnDoubleClick(False)
        self.setMouseTracking(True)
        self.setVerticalScrollMode(QTreeWidget.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setStyleSheet(
            "QTreeWidget { background: transparent; outline: 0; }"
            "QTreeWidget::branch, QTreeWidget::item, QTreeWidget::item:selected, QTreeWidget::item:hover"
            " { image: none; border: none; background: transparent; }"
        )
        self.setItemDelegate(_Delegate(self))
        self.setUniformRowHeights(False)
        self.verticalScrollBar().setSingleStep(ROW_HEIGHT)
        self._init_glide()
        self.viewport().setAutoFillBackground(False)  # the blur behind must show through
        self._mirror(self.invisibleRootItem(), section)
        if section.data(0, PATH_ROLE) == "section:folders":
            QTreeWidgetItem(self, ["Add folder"])

    def drawBranches(self, painter, rect, index) -> None:
        return

    def source(self, item: QTreeWidgetItem) -> QTreeWidgetItem | None:
        position = item.data(0, Qt.ItemDataRole.UserRole)
        return None if position is None else self._sources[position]

    @staticmethod
    def depth(item: QTreeWidgetItem) -> int:
        depth = 0
        while item.parent() is not None:
            item, depth = item.parent(), depth + 1
        return depth

    def _mirror(self, target: QTreeWidgetItem, source: QTreeWidgetItem) -> None:
        for position in range(source.childCount()):
            child = source.child(position)
            if child.data(0, KIND_ROLE) == "placeholder":
                continue
            row = QTreeWidgetItem(target, [child.text(0)])
            row.setData(0, Qt.ItemDataRole.UserRole, len(self._sources))
            self._sources.append(child)

    def row_height(self, item: QTreeWidgetItem) -> int:
        if item not in self.moving:
            return ROW_HEIGHT
        # Only as many rows as can be on show are animated; the rest join below the fold at the end.
        return max(0, round(ROW_HEIGHT * self.scale)) if self.moving.index(item) < MAX_ROWS else 0

    def _open_rows(self, item: QTreeWidgetItem) -> list[QTreeWidgetItem]:
        rows = []
        for position in range(item.childCount()):
            child = item.child(position)
            rows.append(child)
            if child.isExpanded():
                rows.extend(self._open_rows(child))
        return rows

    def content_height(self) -> int:
        root = self.invisibleRootItem()
        rows = []
        for position in range(root.childCount()):
            item = root.child(position)
            rows.append(item)
            if item.isExpanded():
                rows.extend(self._open_rows(item))
        return sum(self.row_height(item) for item in rows)

    def toggle(self, item: QTreeWidgetItem) -> None:
        self._finish_unfold()
        source = self.source(item)
        opening = not item.isExpanded()
        if opening and item.childCount() == 0:
            self.nav._populate(source)  # folders are read from disk on first opening
            self._mirror(item, source)
        if opening:
            item.setExpanded(True)
        self.moving = self._open_rows(item)
        if not self.moving:
            item.setExpanded(opening)
            self.parentWidget().fit()
            return
        self.closing = None if opening else item
        self._unfold = make_animation(self, DROP_MS, QEasingCurve(DROP_CURVE), 0.0 if opening else 1.0, 1.0 if opening else 0.0)
        self._unfold.valueChanged.connect(self._on_unfold)
        self._unfold.finished.connect(lambda: self._finish_unfold(item if opening else None))
        self._on_unfold(0.0 if opening else 1.0)
        self._unfold.start()

    def _on_unfold(self, value: float) -> None:
        self.scale = max(0.0, min(1.0, value))
        self.doItemsLayout()
        self.parentWidget().fit()

    def _finish_unfold(self, opened: QTreeWidgetItem | None = None) -> None:
        animation, self._unfold = self._unfold, None
        if animation is None:
            return
        animation.stop()
        animation.deleteLater()
        closing, self.closing = self.closing, None
        self.moving, self.scale = [], 1.0
        if closing is not None:
            closing.setExpanded(False)
        self.doItemsLayout()
        self.parentWidget().fit()
        if opened is not None:
            self._reveal_children(opened)

    def _reveal_children(self, item: QTreeWidgetItem) -> None:
        """Glide up when the rows just opened are below the seven on show; the folder itself stays visible."""
        last = self.visualItemRect(item.child(item.childCount() - 1))
        hidden = last.bottom() + 1 - self.viewport().height()
        if hidden > 0:
            self.scroll_to(self.verticalScrollBar().value() + min(hidden, self.visualItemRect(item).top()))

    def mousePressEvent(self, event) -> None:
        point = event.position().toPoint()
        item = self.itemAt(point)
        if item is None:
            return
        source = self.source(item)
        if event.button() == Qt.MouseButton.RightButton:
            if source is not None:
                self.nav.show_item_menu(source, event.globalPosition().toPoint())
            return
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if source is None:
            nav = self.nav
            nav.close_flyout()
            nav.add_folder_requested.emit()
            return
        has_children = source.childCount() > 0
        if has_children and point.x() >= self.viewport().width() - CHEVRON_ZONE:
            self.toggle(item)
            return
        was_current = self.nav.currentItem() is source
        if source.data(0, KIND_ROLE) in SCOPE_KINDS:
            self.nav.setCurrentItem(source)
            self.nav.nav_clicked.emit()
        if has_children and (was_current or not item.isExpanded()):
            self.toggle(item)
        self.viewport().update()
        self.nav.viewport().update()

    def mouseDoubleClickEvent(self, event) -> None:
        self.mousePressEvent(event)


class NavFlyout(QFrame):
    def __init__(self, nav: "NavTree", section: QTreeWidgetItem):
        super().__init__(nav, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._nav = nav
        self._title = section.text(0)
        self._header = skins.current().flyout_header
        self._top = 0
        self._dropped = 1.0
        self._backdrop: QPixmap | None = None  # blurred window under the flyout's whole column
        self.list = _List(nav, section, self)
        self.list.setMinimumHeight(1)  # or its size hint stops the flyout from starting short
        layout = QVBoxLayout(self)
        layout.setContentsMargins(PADDING, PADDING + self._header, PADDING, PADDING)
        layout.addWidget(self.list)
        nav._signals.ready.connect(self._refresh, Qt.ConnectionType.QueuedConnection)  # arrows appear as found

    def _refresh(self, *_) -> None:
        self.list.viewport().update()

    def popup(self, anchor: QRect) -> None:
        """Drop down to the right of the rail, level with the icon at `anchor` (in the tree's viewport)."""
        window = self._nav.window()
        point = self._nav.viewport().mapTo(window, QPoint(self._nav.viewport().width() + 14, anchor.top()))
        self._top = point.y()
        self.move(window.mapToGlobal(point))
        # The full height of the window: the flyout grows, shrinks and slides up within this strip.
        column = window.mapToGlobal(QPoint(point.x(), 0))
        self._backdrop = frosted_backdrop(window, column, QSize(WIDTH, window.height()))
        self._drop = make_animation(self, DROP_MS, QEasingCurve(DROP_CURVE), OPEN_FROM, 1.0)
        self._drop.valueChanged.connect(self._on_drop)
        self._on_drop(OPEN_FROM)
        self.show()
        self._drop.start()

    def _on_drop(self, value: float) -> None:
        self._dropped = value
        self.setWindowOpacity(min(1.0, value * 1.5))
        self.fit()

    def fit(self) -> None:
        window = self._nav.window()
        frame = 2 * PADDING + 2 + self._header
        full = min(self.list.content_height(), MAX_ROWS * ROW_HEIGHT) + frame
        top = max(6, min(self._top, window.height() - full - 6))  # slide up when it would leave the window
        self.move(self.x(), window.mapToGlobal(QPoint(0, top)).y())
        self.resize(WIDTH, max(frame, round(full * self._dropped)))

    def paintEvent(self, event) -> None:
        """The same acrylic as the right-click menu: blurred content under a see-through menu color."""
        painter = QPainter(self)
        if skins.current().paint_flyout(painter, self.rect(), self._title):
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        shape = QPainterPath()
        shape.addRoundedRect(box, RADIUS, RADIUS)
        fill = QColor(theme.palette().menu_bg)
        if self._backdrop is not None:
            top = self.mapToGlobal(QPoint(0, 0)).y() - self._nav.window().mapToGlobal(QPoint(0, 0)).y()
            painter.save()
            painter.setClipPath(shape)
            painter.drawPixmap(0, -top, self._backdrop)
            painter.restore()
            fill.setAlphaF(min(theme.float_opacity(), theme.ACRYLIC_OPACITY))
        painter.setBrush(fill)
        painter.setPen(QPen(QColor(theme.palette().menu_border), 1.0))
        painter.drawPath(shape)
