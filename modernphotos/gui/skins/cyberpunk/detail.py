from datetime import datetime

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QFontMetrics, QImageReader, QPixmap

THUMB = QSize(56, 40)


def thumbnail(cached: QPixmap | None) -> QPixmap:
    if cached is None or cached.isNull():
        return QPixmap()
    return cached.scaled(THUMB, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)


def summary(item, metrics: QFontMetrics, width: int) -> str:
    size = QSize(item.width, item.height) if item.width else QImageReader(str(item.path)).size()
    parts = [f"{size.width()} × {size.height()}"] if size.isValid() else []
    parts.append(f"{item.size / 1048576:.1f} MB")
    parts.append(datetime.fromtimestamp(item.sort_time).strftime("%d %b %Y, %H:%M"))
    return f"{metrics.elidedText(item.name, Qt.TextElideMode.ElideMiddle, width)}\n{' · '.join(parts)}"
