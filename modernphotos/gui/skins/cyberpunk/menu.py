"""Toolbar menus in the Cyberpunk look: a solid chamfered panel with an accent edge."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPen

from .palette import BG, DIM, FAMILY, PANEL, RAISED, TEXT, primary, secondary, tertiary
from .shapes import chamfered

OFF = "#5c6177"
CUT = 14.0
MARK = 8.0

MENU_SHEET = f"""
QMenu {{ font-family: "{FAMILY}"; font-size: 14px; font-weight: 600; background: transparent;
    border: none; border-radius: 0; padding: 7px; min-width: 216px; }}
QMenu::item {{ padding: 7px 44px 7px 30px; margin: 1px 0; border-radius: 0; }}
QMenu::icon {{ width: 0; height: 0; padding: 0; }}
QMenu::separator {{ height: 26px; margin: 0; background: transparent; }}
"""


def paint_menu(menu) -> None:
    accent = QColor(primary())
    painter = QPainter(menu)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(accent, 1))
    painter.setBrush(QColor(PANEL))
    painter.drawPath(chamfered(QRectF(menu.rect()).adjusted(0.5, 0.5, -0.5, -0.5), CUT))
    font = menu.font()
    heading = menu.font()
    heading.setPixelSize(11)
    heading.setLetterSpacing(heading.SpacingType.AbsoluteSpacing, 1.0)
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
            painter.drawLine(rect.bottomLeft(), rect.bottomRight())
            continue
        hovered = action is menu.activeAction() and action.isEnabled()
        checked = action.isChecked()
        if hovered or checked:
            painter.fillRect(rect, accent if hovered else QColor(RAISED))
        if not action.isEnabled():
            color = QColor(OFF)
        elif hovered:
            color = QColor(BG)
        else:
            color = QColor(tertiary() if action is menu.defaultAction() else TEXT)
        mark = QRectF(rect.left() + 10, rect.center().y() - MARK / 2, MARK, MARK)
        edge = accent if checked and not hovered else color
        painter.setPen(QPen(edge, 1))
        painter.setBrush(edge if checked else Qt.BrushStyle.NoBrush)
        painter.drawRect(mark.adjusted(0.5, 0.5, -0.5, -0.5))
        painter.setFont(font)
        painter.setPen(color)
        label = action.text().split("\t")[0]
        painter.drawText(rect.adjusted(30, 0, -10, 0), Qt.AlignmentFlag.AlignVCenter, label)
        keys = action.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
        if not keys and "\t" in action.text():
            keys = action.text().split("\t")[1]
        right = rect.adjusted(0, 0, -10, 0)
        if action.menu() is not None:
            keys = ">"
        if keys:
            painter.setPen(color if hovered or not action.isEnabled() else QColor(DIM))
            painter.drawText(right, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, keys)
