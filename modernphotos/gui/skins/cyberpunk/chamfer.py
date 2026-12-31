from PySide6.QtCore import QEvent, QObject, QRectF
from PySide6.QtGui import QRegion
from PySide6.QtWidgets import QWidget

from .shapes import chamfered


class Chamfer(QObject):
    def __init__(self, widgets: list) -> None:
        super().__init__()
        self._widgets = widgets
        for widget in widgets:
            widget.installEventFilter(self)
            self._cut(widget)

    def _cut(self, widget: QWidget) -> None:
        polygon = chamfered(QRectF(widget.rect()), 12).toFillPolygon().toPolygon()
        widget.setMask(QRegion(polygon))

    def eventFilter(self, watched, event) -> bool:
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self._cut(watched)
        return False

    def remove(self) -> None:
        for widget in self._widgets:
            widget.removeEventFilter(self)
            widget.clearMask()
