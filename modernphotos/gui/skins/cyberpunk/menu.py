"""Menus and the sidebar flyout in the Cyberpunk look: a solid chamfered panel with an accent edge."""
from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QKeySequence, QPainter, QPen

from .palette import DIM, FAMILY, PANEL, RAISED, TEXT, primary, secondary, tertiary
from .shapes import chamfered

OFF = "#5c6177"
CUT = 14.0
MARK = 8.0
ICON = 16
FLYOUT_HEADER = 30

MENU_SHEET = f"""
QMenu {{ font-family: "{FAMILY}"; font-size: 13px; font-weight: 600; background: transparent;
    border: none; border-radius: 0; padding: 4px; }}
QMenu::item {{ padding: 6px 14px 7px 18px; margin: 1px 2px; border-radius: 0; }}
QMenu::icon {{ width: 0; height: 0; padding: 0; }}
QMenu::separator {{ height: 20px; margin: 0; background: transparent; }}
"""


def _heading_font(base):
    font = QFont(base)
    font.setFamily(FAMILY)
    font.setPixelSize(11)
    font.setBold(True)
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.0)
    return font


def _paint_panel(painter, rect) -> None:
    painter.setPen(QPen(QColor(primary()), 1))
    painter.setBrush(QColor(PANEL))
    painter.drawPath(chamfered(QRectF(rect).adjusted(0.5, 0.5, -0.5, -0.5), CUT))


def paint_flyout(painter, rect, title: str) -> None:
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    _paint_panel(painter, rect)
    area = QRectF(rect.left() + 16, rect.top() + 4, rect.width() - 32, FLYOUT_HEADER)
    painter.setFont(_heading_font(painter.font()))
    painter.setPen(QColor(secondary()))
    painter.drawText(area, Qt.AlignmentFlag.AlignVCenter, title.upper())
    painter.setPen(QPen(QColor("#2a2e42"), 1))
    painter.drawLine(area.bottomLeft(), area.bottomRight())


def paint_menu(menu) -> None:
    accent = QColor(primary())
    painter = QPainter(menu)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    _paint_panel(painter, menu.rect())
    font = menu.font()
    heading = _heading_font(font)
    for action in menu.actions():
        if not action.isVisible():
            continue
        rect = QRectF(menu.actionGeometry(action))
        if action.isSeparator():
            title = menu.section_title(action)
            if title:
                painter.setFont(heading)
                painter.setPen(QColor(secondary()))
                painter.drawText(rect.adjusted(10, 0, -10, -2), Qt.AlignmentFlag.AlignVCenter, title)
            painter.setPen(QPen(QColor("#2a2e42"), 1))
            line = rect.bottom() if title else rect.center().y()
            painter.drawLine(QPointF(rect.left(), line), QPointF(rect.right(), line))
            continue
        hovered = action is menu.activeAction() and action.isEnabled()
        checked = action.isChecked()
        if hovered or checked:  # the sidebar's hover: a chamfered raised row
            painter.fillPath(chamfered(rect), QColor(RAISED))
        if not action.isEnabled():
            color = QColor(OFF)
        else:
            color = QColor(tertiary() if action is menu.defaultAction() else TEXT)
        if not action.icon().isNull():
            mode = QIcon.Mode.Normal if action.isEnabled() else QIcon.Mode.Disabled
            spot = QRect(int(rect.left()) + 9, round(rect.center().y() - ICON / 2), ICON, ICON)
            action.icon().paint(painter, spot, Qt.AlignmentFlag.AlignCenter, mode)
        else:
            mark = QRectF(rect.left() + 10, rect.center().y() - MARK / 2, MARK, MARK)
            edge = accent if checked else color
            painter.setPen(QPen(edge, 1))
            painter.setBrush(edge if checked else Qt.BrushStyle.NoBrush)
            painter.drawRect(mark.adjusted(0.5, 0.5, -0.5, -0.5))
        painter.setFont(font)
        painter.setPen(color)
        label = action.text().split("\t")[0]
        painter.drawText(rect.adjusted(34, 0, -10, 0), Qt.AlignmentFlag.AlignVCenter, label)
        keys = action.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
        if not keys and "\t" in action.text():
            keys = action.text().split("\t")[1]
        right = rect.adjusted(0, 0, -10, 0)
        if action.menu() is not None:
            keys = ">"
        if keys:
            painter.setPen(QColor(DIM) if action.isEnabled() else color)
            painter.drawText(right, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, keys)
