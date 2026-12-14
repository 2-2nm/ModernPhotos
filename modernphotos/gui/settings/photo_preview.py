"""A photo shown large, with its name, size, date and place: the preview of the Duplicate / Similar photos dialog.

Also the clickable thumbnail the dialog shows for each photo (the whole picture, not a crop, so copies can be compared).
"""

import io

from PIL import Image, ImageOps
from PySide6.QtCore import QObject, QRectF, QRunnable, Qt, QThreadPool, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ...formatting import format_timestamp, human_size
from ...npi import read_image_bytes
from ...npi.imaging import load_oriented_display
from ...services.scanner import MediaItem
from ..common.dialogs import ElidedLabel, FloatDialog, make_button
from ..common.icons import draw_icon
from ..common.imageconv import pil_to_qimage, qimage_from_display
from ..theme import theme

PREVIEW_SIDE = 1600
WIDTH = 900
STAGE_HEIGHT = 460
RADIUS = 12


def photo_facts(item: MediaItem) -> tuple[str, str]:
    """('4032 × 3024 · 3.2 MB', '2026-11-29 02:46'): the lines shown under a photo."""
    parts = []
    if item.width and item.height:
        parts.append(f"{item.width} × {item.height}")
    parts.append(human_size(item.file_size))
    return " · ".join(parts), format_timestamp(item.sort_time)[:16]


def load_preview(item: MediaItem) -> QImage | None:
    """Runs on a worker thread: the photo (EXIF-oriented, at most PREVIEW_SIDE px) as a QImage."""
    try:
        if item.is_npi:
            with Image.open(io.BytesIO(read_image_bytes(item.path))) as source:
                image = ImageOps.exif_transpose(source)
                if max(image.size) > PREVIEW_SIDE:
                    image = ImageOps.contain(image, (PREVIEW_SIDE, PREVIEW_SIDE), Image.Resampling.LANCZOS)
                return pil_to_qimage(image)
        image = load_oriented_display(item.path)
        if max(image.size) > PREVIEW_SIDE:
            image = ImageOps.contain(image, (PREVIEW_SIDE, PREVIEW_SIDE), Image.Resampling.LANCZOS)
        return qimage_from_display(image)
    except Exception:
        return None


def _fit(pixmap: QPixmap, width: float, height: float, ratio: float, upscale: bool) -> QRectF:
    source_width = pixmap.width() / ratio
    source_height = pixmap.height() / ratio
    scale = min(width / source_width, height / source_height)
    if not upscale:
        scale = min(scale, 1.0)
    target_width, target_height = source_width * scale, source_height * scale
    return QRectF((width - target_width) / 2, (height - target_height) / 2, target_width, target_height)


def _paint_frame(widget: QWidget, pixmap: QPixmap | None, radius: int, upscale: bool) -> QPainter:
    """Rounded card with the picture fitted inside it; returns the painter, still active, for overlays."""
    palette = theme.palette()
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    rect = QRectF(widget.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    painter.setClipPath(path)
    painter.fillPath(path, QColor(palette.thumb_bg))
    if pixmap is not None:
        target = _fit(pixmap, widget.width(), widget.height(), widget.devicePixelRatioF(), upscale)
        painter.drawPixmap(target, pixmap, QRectF(pixmap.rect()))
    return painter


def _paint_border(painter: QPainter, widget: QWidget, radius: int, color: str) -> None:
    painter.setClipping(False)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(color), 1))
    painter.drawRoundedRect(QRectF(widget.rect()).adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)


class PhotoThumb(QWidget):
    """A thumbnail that shows the whole picture, opens the preview when clicked, and can carry a small badge."""

    clicked = Signal()

    def __init__(self, width: int, height: int, radius: int = 10, parent=None):
        super().__init__(parent)
        self._radius = radius
        self._pixmap: QPixmap | None = None
        self._badge = ""
        self._hover = False
        self.setFixedSize(width, height)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Click to preview")

    def set_pixmap(self, pixmap: QPixmap | None) -> None:
        self._pixmap = pixmap if pixmap is not None and not pixmap.isNull() else None
        self.update()

    def set_badge(self, text: str) -> None:
        self._badge = text
        self.update()

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:
        palette = theme.palette()
        painter = _paint_frame(self, self._pixmap, self._radius, True)
        if self._hover:
            painter.fillRect(self.rect(), QColor(0, 0, 0, 70))
            centre = self.rect().center()
            painter.setClipping(False)
            draw_icon(painter, "zoom-in", QRectF(centre.x() - 12, centre.y() - 12, 24, 24), QColor("#ffffff"))
        if self._badge:
            painter.setClipping(False)
            font = QFont(self.font())
            font.setBold(True)
            font.setPointSizeF(max(7.0, font.pointSizeF() - 1))
            painter.setFont(font)
            width = painter.fontMetrics().horizontalAdvance(self._badge) + 16
            pill = QRectF(8, 8, width, 20)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(palette.accent))
            painter.drawRoundedRect(pill, 10, 10)
            painter.setPen(QColor(palette.on_accent))
            painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, self._badge)
        _paint_border(painter, self, self._radius, palette.accent if self._hover else palette.stroke)


class _Stage(QWidget):
    """The big picture area of the preview."""

    def __init__(self, width: int, height: int, parent=None):
        super().__init__(parent)
        self.setFixedSize(width, height)
        self._pixmap: QPixmap | None = None
        self._text = "Loading..."

    def show_loading(self) -> None:
        self._pixmap = None
        self._text = "Loading..."
        self.update()

    def show_pixmap(self, pixmap: QPixmap | None) -> None:
        self._pixmap = pixmap
        self._text = "" if pixmap is not None else "This photo could not be shown"
        self.update()

    def paintEvent(self, event) -> None:
        palette = theme.palette()
        painter = _paint_frame(self, self._pixmap, RADIUS, False)
        if self._pixmap is None:
            painter.setPen(QColor(palette.text_muted))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._text)
        _paint_border(painter, self, RADIUS, palette.stroke)


class _Line(ElidedLabel):
    def set_full(self, text: str) -> None:
        self._full = text
        self.setToolTip(text)
        QLabel.setText(self, text)
        self._elide()


class _PreviewSignals(QObject):
    loaded = Signal(str, object)  # path, QImage | None


class _PreviewTask(QRunnable):
    def __init__(self, item: MediaItem, signals: _PreviewSignals):
        super().__init__()
        self._item = item
        self._signals = signals

    def run(self) -> None:
        image = load_preview(self._item)
        try:
            self._signals.loaded.emit(str(self._item.path), image)
        except RuntimeError:
            pass  # the dialog is already gone


class PhotoPreviewDialog(FloatDialog):
    """One photo of a group, large; Left / Right (or the buttons) go to the other photos of the group."""

    show_in_folder_requested = Signal(object)  # MediaItem

    def __init__(self, items: list[MediaItem], index: int, parent=None):
        super().__init__("Photo", parent, width=WIDTH)
        self._items = list(items)
        self._index = max(0, min(index, len(self._items) - 1))
        self._pixmaps: dict[str, QPixmap | None] = {}
        self._requested: set[str] = set()
        self._signals = _PreviewSignals(self)
        self._signals.loaded.connect(self._on_loaded)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)

        self._stage = _Stage(WIDTH - 42, STAGE_HEIGHT)
        self.body.addWidget(self._stage)

        self._name = _Line("", "CardTitle")
        self._facts = _Line("", "CardDesc")
        self._where = _Line("", "CardDesc")
        info = QVBoxLayout()
        info.setContentsMargins(0, 0, 0, 0)
        info.setSpacing(2)
        for label in (self._name, self._facts, self._where):
            info.addWidget(label)
        self.body.addLayout(info)

        navigation = QHBoxLayout()
        navigation.setContentsMargins(0, 0, 0, 0)
        navigation.setSpacing(8)
        self._previous = make_button("Previous")
        self._previous.clicked.connect(lambda: self._step(-1))
        self._next = make_button("Next")
        self._next.clicked.connect(lambda: self._step(1))
        folder = make_button("Show in folder", "secondary", "folder-open")
        folder.clicked.connect(lambda: self.show_in_folder_requested.emit(self._items[self._index]))
        for button in (self._previous, self._next, folder):
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        navigation.addWidget(self._previous)
        navigation.addWidget(self._next)
        navigation.addStretch(1)
        navigation.addWidget(folder)
        self.body.addLayout(navigation)

        self.finish()
        self._show(self._index)

    def _step(self, delta: int) -> None:
        target = self._index + delta
        if 0 <= target < len(self._items):
            self._show(target)

    def _show(self, index: int) -> None:
        self._index = index
        item = self._items[index]
        key = str(item.path)
        self._title.setText(f"Photo {index + 1} of {len(self._items)}")
        facts, taken = photo_facts(item)
        details = [item.format_label, facts, taken]
        self._name.set_full(item.name)
        self._facts.set_full("  ·  ".join(part for part in details if part))
        self._where.set_full(str(item.path.parent))
        self._previous.setEnabled(index > 0)
        self._next.setEnabled(index < len(self._items) - 1)

        around = [i for i in (index, index + 1, index - 1) if 0 <= i < len(self._items)]
        wanted = {str(self._items[i].path) for i in around}
        for stale in [k for k in self._pixmaps if k not in wanted]:
            del self._pixmaps[stale]
        self._requested &= wanted
        if key in self._pixmaps:
            self._stage.show_pixmap(self._pixmaps[key])
        else:
            self._stage.show_loading()
        for i in around:
            self._request(self._items[i])

    def _request(self, item: MediaItem) -> None:
        key = str(item.path)
        if key in self._requested:
            return
        self._requested.add(key)
        self._pool.start(_PreviewTask(item, self._signals))

    def _on_loaded(self, key: str, image) -> None:
        if key not in self._requested:
            return
        pixmap = QPixmap.fromImage(image) if isinstance(image, QImage) and not image.isNull() else None
        self._pixmaps[key] = pixmap
        if key == str(self._items[self._index].path):
            self._stage.show_pixmap(pixmap)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Left:
            self._step(-1)
            return
        if event.key() == Qt.Key.Key_Right:
            self._step(1)
            return
        super().keyPressEvent(event)

    def done(self, result: int) -> None:
        self._pool.clear()
        super().done(result)
