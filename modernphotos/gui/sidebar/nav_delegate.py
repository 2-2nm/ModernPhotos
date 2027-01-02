from typing import TYPE_CHECKING

from PySide6.QtCore import QModelIndex, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QStyle, QStyleOptionViewItem, QStyledItemDelegate

from ..common.icons import draw_icon
from ..theme import theme
from .. import skins
from .nav_numbers import nav_number, paint_compact_number
from .metrics import (
    CHEVRON_GAP,
    COUNT_ROLE,
    COUNTED_KINDS,
    EXPANDABLE_KINDS,
    FOLDER_ICON_X,
    INDENTED_KINDS,
    KIND_ROLE,
    NAV_ICON_X,
    PATH_ROLE,
    ROW_HEIGHT,
    SEPARATOR_HEIGHT,
)

if TYPE_CHECKING:
    from .tree import NavTree


ICON_NAMES = {
    "gallery": "gallery",
    "photos": "photo",
    "videos": "video",
    "favorites": "heart",
    "group": "computer",
    "year": "calendar",
    "month": "calendar",
    "place": "map-pin",
    "album": "album",
}
SECTION_ICONS = {
    "section:folders": "folder",
    "section:albums": "album",
    "section:date": "calendar",
    "section:places": "map-pin",
}


def tone(role: str) -> QColor:
    """Color from the active theme, resolved at paint time so theme switches apply live."""
    return QColor(getattr(theme.palette(), role))


ITEM_POINT_SIZE = 11.0
COUNT_POINT_SIZE = 10.0
GROUP_POINT_SIZE = 9.0


def sidebar_font(base: QFont, size: float, weight: QFont.Weight) -> QFont:
    font = QFont(base)
    family = skins.current().font_family
    font.setFamilies([family, *theme.FONT_FAMILIES] if family else theme.FONT_FAMILIES)
    font.setPointSizeF(size)
    font.setWeight(weight)
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return font


class NavDelegate(QStyledItemDelegate):
    def __init__(self, tree: "NavTree"):
        super().__init__(tree)
        self._tree = tree

    def sizeHint(self, option, index: QModelIndex) -> QSize:
        kind = index.data(KIND_ROLE)
        height = SEPARATOR_HEIGHT if kind == "separator" else skins.current().nav_row_height or ROW_HEIGHT
        scale = self._tree.reveal_scale(index)
        if scale < 1.0:
            height = max(0, round(height * scale))
        return QSize(option.rect.width(), height)

    def paint(self, painter: QPainter, option, index: QModelIndex) -> None:
        scale = self._tree.reveal_scale(index)
        if scale >= 1.0:
            self._paint_row(painter, option, index)
            return
        if option.rect.height() <= 0:
            return
        # Rows growing in (or shrinking away) keep their full-size look: clip to the visible
        # strip, fade with it, and let the content slide out from under the row above.
        painter.save()
        painter.setClipRect(option.rect)
        painter.setOpacity(max(0.0, min(1.0, scale)))
        full = QStyleOptionViewItem(option)
        row_height = skins.current().nav_row_height or ROW_HEIGHT
        full.rect = QRect(
            option.rect.left(), option.rect.bottom() + 1 - row_height, option.rect.width(), row_height
        )
        self._paint_row(painter, full, index)
        painter.restore()

    def _paint_row(self, painter: QPainter, option, index: QModelIndex) -> None:
        kind = index.data(KIND_ROLE)
        width = max(self._tree.viewport().width(), self._tree.layout_width)
        if kind == "separator":
            if self._tree.compact:
                y = option.rect.center().y()
                painter.fillRect(QRect(10, y, max(0, width - 20), 1), tone("separator"))
            return

        row = QRect(0, option.rect.top() + 1, width, option.rect.height() - 2)
        selected = (
            bool(option.state & QStyle.StateFlag.State_Selected) or self._tree.holds_current(index)
        ) and self._tree.highlight_visible
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # The selected row's fill is painted by NavTree (it slides between rows).
        if hovered and not selected and kind != "group":
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(tone("sidebar_hover"))
            painter.drawPath(skins.current().tile_path(QRectF(row), skins.metrics().row_radius))  # same shape as the selection
        self._paint_content(painter, option, index, row, kind, selected)
        painter.restore()

    def _paint_content(self, painter: QPainter, option, index, row: QRect, kind: str, selected: bool) -> None:
        compact = self._tree.compact
        left = option.rect.left()
        foreground = tone("nav_active_fg") if selected and skins.current().nav_accent_text else tone("text")
        muted = tone("nav_active_fg") if selected and skins.current().nav_accent_text else tone("text_muted")
        centre = row.center().y()

        number = nav_number(self._tree, index, KIND_ROLE) if skins.current().date_column else 0

        if number and compact:
            label = skins.current().nav_label(str(index.data(Qt.ItemDataRole.DisplayRole)))
            area = QRect(0, row.top(), self._tree.viewport().width(), row.height())
            painter.setFont(sidebar_font(painter.font(), ITEM_POINT_SIZE, QFont.Weight.Normal))
            paint_compact_number(painter, area, number, label, foreground if selected else muted)
            return

        if kind == "group" and not compact and not number:
            font = sidebar_font(painter.font(), GROUP_POINT_SIZE, QFont.Weight.DemiBold)
            font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.6)
            painter.setFont(font)
            painter.setPen(muted)
            label_rect = QRect(left + NAV_ICON_X + 1, row.top(), max(0, row.width() - 60), row.height())
            painter.drawText(
                label_rect,
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                str(index.data(Qt.ItemDataRole.DisplayRole)).upper(),
            )
            return

        if kind == "section":
            name = SECTION_ICONS.get(index.data(PATH_ROLE), "folder")
        else:
            name = ICON_NAMES.get(kind, "folder")
        if compact:  # same place as when expanded, so nothing jumps
            icon_x = left + NAV_ICON_X
        elif kind in INDENTED_KINDS:
            icon_x = left + FOLDER_ICON_X
        else:
            icon_x = left + NAV_ICON_X
        if number:
            painter.setFont(sidebar_font(painter.font(), ITEM_POINT_SIZE, QFont.Weight.Bold))
            painter.setPen(foreground if selected else muted)
            painter.drawText(QRect(icon_x - 3, row.top(), 24, row.height()), Qt.AlignmentFlag.AlignCenter, f"{number:02d}")
        else:
            draw_icon(painter, name, QRectF(icon_x, centre - 8.5, 17, 17), foreground, stroke=1.7)
        if compact:
            return

        if kind in EXPANDABLE_KINDS and self._tree.actions_visible and index.model().rowCount(index) > 0:
            expanded = self._tree.isExpanded(index) and not self._tree.is_collapsing(index)
            draw_icon(
                painter,
                "chevron-down" if expanded else "chevron-right",
                QRectF(icon_x - CHEVRON_GAP, centre - 6, 12, 12),
                muted,
                stroke=2.0,
            )

        weight = QFont.Weight.Bold if selected else QFont.Weight.DemiBold
        font = sidebar_font(painter.font(), ITEM_POINT_SIZE, weight)
        painter.setFont(font)
        right_limit = row.right() - 12
        count = self._tree.counts.get(kind) if kind in ("gallery", "photos", "videos", "favorites") else None
        if kind in COUNTED_KINDS:
            count = index.data(COUNT_ROLE)
        if kind == "section":
            right_limit = row.right() - (60 if index.data(PATH_ROLE) == "section:folders" else 36)
        if count is not None and skins.current().show_nav_counts:
            count_font = QFont(font)
            count_font.setPointSizeF(COUNT_POINT_SIZE)
            painter.setFont(count_font)
            text = f"{count:,}"
            count_width = painter.fontMetrics().horizontalAdvance(text)
            painter.setPen(foreground)
            painter.drawText(row.right() - 14 - count_width, self._baseline(painter, centre), text)
            right_limit = row.right() - 14 - count_width - 8
            painter.setFont(font)

        painter.setPen(foreground)
        text_left = int(icon_x) + 27
        text_width = max(0, right_limit - text_left)
        painter.drawText(
            text_left,
            self._baseline(painter, centre),
            painter.fontMetrics().elidedText(
                skins.current().nav_label(str(index.data(Qt.ItemDataRole.DisplayRole))), Qt.TextElideMode.ElideRight, text_width
            ),
        )
        if kind == "section":
            self._paint_section_tools(painter, index, row, centre, muted)

    @staticmethod
    def _baseline(painter: QPainter, centre: int) -> int:
        """Baseline that puts the middle of the capital letters on `centre` (the icon's centre line).

        Qt's AlignVCenter centres the whole line box (ascent + descent), which leaves the visible
        letters a couple of pixels below the icon next to them.
        """
        return round(centre + painter.fontMetrics().capHeight() / 2)

    def _paint_section_tools(self, painter: QPainter, index, row: QRect, centre: int, muted: QColor) -> None:
        if not self._tree.actions_visible:
            return
        if index.model().rowCount(index) > 0:
            expanded = self._tree.isExpanded(index) and not self._tree.is_collapsing(index)
            draw_icon(
                painter,
                "chevron-down" if expanded else "chevron-right",
                QRectF(row.right() - 28, centre - 6, 12, 12),
                muted,
                stroke=2.0,
            )
        if index.data(PATH_ROLE) == "section:folders":
            if self._tree.add_hovered:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(tone("sidebar_hover"))
                painter.drawPath(skins.current().tile_path(QRectF(row.right() - 59, centre - 12, 24, 24), 8))
            draw_icon(painter, "add-folder", QRectF(row.right() - 55, centre - 8, 16, 16), tone("text"), stroke=1.7)