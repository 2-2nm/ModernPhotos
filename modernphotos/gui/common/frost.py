"""A frosted (blurred) copy of the window content behind a popup, for the acrylic look of menus.

The popup is a separate top-level window, so the picture behind it is taken from the application
window it was opened over (that part is simply painted again, blurred) rather than from the screen.
"""

from PySide6.QtCore import QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QImage, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

BLUR_RADIUS = 32  # logical pixels; strong enough that only soft colors remain, like acrylic
EDGE_MARGIN = 32  # extra pixels grabbed around the popup so the blur does not darken its edges


def _blur(image: QImage, radius: float) -> QImage:
    """Cheap, smooth blur: halve the picture until `radius` is reached, then double it back up."""
    sizes = [image.size()]
    step = 1
    while step < radius and min(sizes[-1].width(), sizes[-1].height()) >= 8:
        sizes.append(sizes[-1] / 2)
        step *= 2
    for size in sizes[1:] + sizes[-2::-1]:
        image = image.scaled(size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    return image


def frosted_backdrop(window: QWidget, global_top_left: QPoint, size: QSize, radius: float = BLUR_RADIUS) -> QPixmap | None:
    """The blurred part of `window` that lies under a popup of `size` at `global_top_left`.

    The result has the popup's size (and the screen's pixel ratio) and can be painted at (0, 0) in it.
    None when nothing of the window is behind the popup.
    """
    if window is None or not window.isVisible() or size.isEmpty():
        return None
    origin = window.mapFromGlobal(global_top_left)
    wanted = QRect(origin, size).adjusted(-EDGE_MARGIN, -EDGE_MARGIN, EDGE_MARGIN, EDGE_MARGIN)
    source = wanted.intersected(window.rect())
    if source.isEmpty():
        return None
    grabbed = window.grab(source)
    if grabbed.isNull():
        return None
    ratio = grabbed.devicePixelRatio()
    image = grabbed.toImage().convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    blurred = _blur(image, radius * ratio)
    blurred.setDevicePixelRatio(ratio)

    result = QPixmap(round(size.width() * ratio), round(size.height() * ratio))
    result.setDevicePixelRatio(ratio)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.drawImage(QPointF(source.left() - origin.x(), source.top() - origin.y()), blurred)
    painter.end()
    return result