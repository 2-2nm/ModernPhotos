from PySide6.QtCore import QModelIndex, QRect, Qt
from PySide6.QtGui import QColor, QFont, QPainter


def nav_number(tree, index: QModelIndex, kind_role: int) -> int:
    if index.parent().isValid() or index.data(kind_role) == "separator":
        return 0
    model = index.model()
    return sum(
        1
        for row in range(index.row() + 1)
        if not tree.isRowHidden(row, QModelIndex()) and model.index(row, 0).data(kind_role) != "separator"
    )


def paint_compact_number(painter: QPainter, area: QRect, number: int, label: str, color: QColor) -> None:
    font = QFont(painter.font())
    painter.setPen(color)
    for text, size, bold, part in (
        (f"{number:02d}", 13, True, area.adjusted(0, 3, 0, -area.height() // 2)),
        (label, 9, False, area.adjusted(0, area.height() // 2, 0, -3)),
    ):
        font.setPixelSize(size)
        font.setBold(bold)
        painter.setFont(font)
        painter.drawText(part, Qt.AlignmentFlag.AlignCenter, text)
