"""A row of chamfered buttons, one of them selected; it wraps onto more rows when the space is narrow."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QPushButton, QWidget

from ..skins.cyberpunk.chamfer import Chamfer

GAP = 6
HEIGHT = 40
PADDING = 40  # left and right of a label together
MIN_WIDTH = 68


class Segmented(QWidget):
    chosen = Signal(str)

    def __init__(self, height: int = HEIGHT, align_right: bool = True, parent=None):
        super().__init__(parent)
        self._height = height
        self._align_right = align_right
        self._max_width = 100000
        self._keys: list[str] = []
        self.buttons: dict[str, QPushButton] = {}
        self._chamfer: Chamfer | None = None

    def set_items(self, items: list[tuple[str, str]], value: str | None, disabled=()) -> None:
        keys = [key for _label, key in items]
        if keys != self._keys:
            self._rebuild(keys)
        for label, key in items:
            button = self.buttons[key]
            button.setText(label)
            button.setChecked(key == value)
            button.setEnabled(key not in disabled)
        self.fit(self._max_width)

    def _rebuild(self, keys: list[str]) -> None:
        if self._chamfer is not None:
            self._chamfer.remove()
        for button in self.buttons.values():
            button.hide()
            button.deleteLater()
        self._keys = keys
        self.buttons = {}
        for key in keys:
            button = QPushButton(self)
            button.setObjectName("Seg")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, key=key: self._on_click(key))
            button.show()
            self.buttons[key] = button
        self._chamfer = Chamfer(list(self.buttons.values()))

    def _on_click(self, key: str) -> None:
        # the owner decides what is selected: a click alone must not uncheck or move the highlight
        for other, button in self.buttons.items():
            button.setChecked(other == key)
        self.chosen.emit(key)

    def fit(self, max_width: int) -> None:
        """Place the buttons in as many rows as `max_width` asks for."""
        self._max_width = max_width
        rows: list[list[tuple[QPushButton, int]]] = [[]]
        used = 0
        for key in self._keys:
            button = self.buttons[key]
            button.ensurePolished()
            text_width = button.fontMetrics().horizontalAdvance(button.text())
            width = min(max(MIN_WIDTH, text_width + PADDING), max_width)
            if rows[-1] and used + GAP + width > max_width:
                rows.append([])
                used = 0
            used += width + (GAP if rows[-1] else 0)
            rows[-1].append((button, width))
        widths = [sum(width for _button, width in row) + GAP * (len(row) - 1) for row in rows]
        total = max(widths, default=0)
        for index, row in enumerate(rows):
            x = total - widths[index] if self._align_right else 0
            for button, width in row:
                button.setGeometry(x, index * (self._height + GAP), width, self._height)
                x += width + GAP
        self.setFixedSize(max(0, total), len(rows) * (self._height + GAP) - GAP)
