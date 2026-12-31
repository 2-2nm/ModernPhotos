from PySide6.QtCore import QPoint, QRectF

from .. import skins

HEIGHT = 120
GAP = 16


def slots(headers: list, offset: int):
    for position, header in enumerate(headers):
        y = header[0] - offset
        if position + 1 < len(headers):
            y = max(y, min(0, headers[position + 1][0] - offset - HEIGHT))
        else:
            y = max(y, 0)
        yield position, y


def paint(painter, headers: list, ranges: list, model, offset: int) -> None:
    width = skins.metrics().grid_margin_left - GAP
    for position, y in slots(headers, offset):
        if y + HEIGHT < 0 or y > painter.device().height():
            continue
        timestamp = model.item_at(ranges[position][0]).sort_time
        skins.current().paint_date(painter, QRectF(0, y, width, HEIGHT), position, timestamp, headers[position][2])


def hit(headers: list, offset: int, point: QPoint) -> int | None:
    if point.x() >= skins.metrics().grid_margin_left - GAP:
        return None
    return next((position for position, y in slots(headers, offset) if y <= point.y() < y + HEIGHT), None)
