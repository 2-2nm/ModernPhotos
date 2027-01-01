"""The live preview beside the Personalization tab: the main window in small.

The window background is a picture of the real one; the sidebar, the photos and the dock are stand-ins.
"""

from PySide6.QtCore import QEvent, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from ..backdrop import backdrop
from ..sidebar.background import background_pixmap, crop_region, parse_crop
from ..skins.cyberpunk.artwork import paint_artwork
from ..skins.cyberpunk.palette import BG, DIM, FAMILY, PANEL, TEXT, primary, secondary, tertiary
from ..skins.cyberpunk.shapes import chamfered
from ..skins.cyberpunk.wordmark import HEIGHT as MARK_HEIGHT, WIDTH as MARK_WIDTH, paint_wordmark
from .. import skins
from ..theme import theme
from ..theme.preferences import prefs

WIDTH = 320
PAD = 18
VIOLET, GREEN = "#7a55ff", "#8bc34a"
REFRESH_DELAY = 120  # ms: a dragged slider repaints the preview once it rests, not on every step
# The sidebar art is the real one, painted on a card of real size and shrunk: width and share of the mock
CARD_WIDTH, SIDE_SHARE = 316, 0.24
RAIL_WIDTH, RAIL_HEIGHT = 64, 760  # the collapsed card; tall enough to carry the wordmark


class LivePreview(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._background: QPixmap | None = None
        self._sidebar: QWidget | None = None
        self.setFixedWidth(WIDTH)
        self.setMinimumHeight(470)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(REFRESH_DELAY)
        self._timer.timeout.connect(self.capture)
        backdrop().changed.connect(self.schedule)
        theme.signals().changed.connect(self.schedule)
        prefs().changed.connect(self._on_preference_changed)

    def schedule(self, *_args) -> None:
        self._timer.start()

    def _on_preference_changed(self, key: str) -> None:
        if key.startswith("sidebar_bg_") or key == "float_opacity":
            self.schedule()

    def capture(self) -> None:
        self._background = backdrop().snapshot()
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        sidebar = getattr(self.window(), "_sidebar", None)
        if sidebar is not None and sidebar is not self._sidebar:
            self._sidebar = sidebar
            sidebar.installEventFilter(self)  # collapsing or expanding it changes the mock
        self.schedule()

    def eventFilter(self, watched, event) -> bool:
        if watched is self._sidebar and event.type() == QEvent.Type.Resize:
            self.update()
        return super().eventFilter(watched, event)

    def _font(self, size: int, bold: bool = False, spacing: float = 0) -> QFont:
        font = QFont(FAMILY)
        font.setPixelSize(size)
        font.setBold(bold)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
        return font

    def _mock_height(self) -> float:
        window = self.window()
        shape = window.height() / window.width() if window.width() else 0.63
        return (WIDTH - 2 * PAD) * max(0.55, min(0.75, shape))

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        card = chamfered(QRectF(self.rect()).adjusted(1, 1, -1, -1), 22)
        painter.fillPath(card, QColor(PANEL))
        painter.setPen(QPen(QColor("#2a2e42"), 1.5))
        painter.drawPath(card)

        painter.setFont(self._font(13, spacing=3))
        painter.setPen(QColor(secondary()))
        painter.drawText(QRectF(PAD, 16, WIDTH - 2 * PAD, 20), Qt.AlignmentFlag.AlignVCenter, "PREVIEW")

        mock = QRectF(PAD, 48, WIDTH - 2 * PAD, self._mock_height())
        self._paint_mock(painter, mock)

        y = mock.bottom() + 16
        paint_wordmark(painter, QRectF(PAD, y - 2, 36 * MARK_WIDTH / MARK_HEIGHT, 36))
        painter.setFont(self._font(13))
        painter.setPen(QColor(DIM))
        painter.drawText(
            QRectF(PAD, y + 40, mock.width(), 40), Qt.TextFlag.TextWordWrap,
            "Numbered settings, date spine and bottom dock.",
        )
        painter.setPen(QPen(QColor("#2a2e42"), 1, Qt.PenStyle.DashLine))
        painter.drawLine(int(PAD), int(y + 90), int(mock.right()), int(y + 90))
        painter.setPen(QColor(DIM))
        painter.drawText(QRectF(PAD, y + 100, mock.width(), 20), Qt.AlignmentFlag.AlignVCenter, "Changes apply instantly")

    def _paint_mock(self, painter: QPainter, mock: QRectF) -> None:
        painter.save()
        painter.setClipRect(mock)
        painter.fillRect(mock, QColor(BG))
        if self._background is not None:
            painter.drawPixmap(mock, self._background, QRectF(self._background.rect()))

        compact = bool(getattr(self._sidebar, "_compact", False))
        tall = mock.height() - 12
        breadth = tall * RAIL_WIDTH / RAIL_HEIGHT if compact else mock.width() * SIDE_SHARE
        side = QRectF(mock.left() + 6, mock.top() + 6, breadth, tall)
        self._paint_sidebar(painter, side, compact)

        left = side.right() + 10
        width = mock.right() - 8 - left
        painter.fillRect(QRectF(left, mock.top() + 14, width * 0.3, 10), QColor(TEXT))
        rows = (
            ((0.46, tertiary()), (0.25, secondary()), (0.29, VIOLET)),
            ((0.27, VIOLET), (0.44, GREEN), (0.29, tertiary())),
            ((0.42, secondary()), (0.58, VIOLET)),
        )
        top = mock.top() + 34
        height = (mock.bottom() - 30 - top) / len(rows)
        if self._background is not None:
            rows = rows[:2]  # leave room to see the window background
        for index, row in enumerate(rows):
            x = left
            for share, color in row:
                painter.fillRect(QRectF(x, top + index * height, width * share - 4, height - 4), QColor(color))
                x += width * share

        dock = QRectF(left + width * 0.12, mock.bottom() - 34, width * 0.76, 22)
        fill = QColor(PANEL)
        fill.setAlphaF(theme.float_opacity())
        painter.fillRect(dock, fill)
        painter.setPen(QPen(QColor(primary()), 1.2))
        painter.drawRect(dock)
        painter.fillRect(QRectF(dock.left() + 8, dock.center().y() - 3, dock.width() * 0.22, 6), QColor(primary()))
        for step in range(3):
            painter.fillRect(
                QRectF(dock.center().x() + step * dock.width() * 0.14, dock.center().y() - 3, dock.width() * 0.09, 6),
                QColor(TEXT),
            )
        painter.restore()
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#2a2e42"), 1))
        painter.drawRect(mock)

    def _paint_sidebar(self, painter: QPainter, side: QRectF, compact: bool) -> None:
        """Drawn, not grabbed: the real sidebar does not have the proportions of the mock."""
        painter.save()
        painter.setClipRect(side)
        painter.fillRect(side, QColor(PANEL))
        store = prefs()
        if store.get("sidebar_bg_mode") == "picture":
            picture = background_pixmap(store.get("sidebar_bg_path"), store.get("sidebar_bg_blur"))
            if picture is not None:
                crop = crop_region(picture.width(), picture.height(), side.width() / side.height(),
                                   *parse_crop(store.get("sidebar_bg_crop")))
                painter.drawPixmap(side, picture, QRectF(*crop))
                veil = QColor(PANEL)
                veil.setAlphaF(store.get("sidebar_bg_dim") / 100)
                painter.fillRect(side, veil)

        inset = 3 if compact else 8
        left, width = side.left() + inset, side.width() - 2 * inset
        painter.fillRect(QRectF(left, side.top() + 8, min(10.0, width), 12), QColor(primary()))
        painter.fillRect(QRectF(left, side.top() + 30, width, 4), QColor(primary()))
        for index in range(1, 7):
            painter.fillRect(QRectF(left, side.top() + 30 + index * 10, width, 4), QColor("#3a3f58"))

        card_width = RAIL_WIDTH if compact else CARD_WIDTH
        scale = side.width() / card_width
        painter.translate(side.topLeft())
        painter.scale(scale, scale)
        counts = getattr(skins.current(), "_archive", (0, 0))
        paint_artwork(painter, QRectF(0, 0, card_width, side.height() / scale), compact, counts)
        painter.restore()
