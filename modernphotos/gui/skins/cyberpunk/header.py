from PySide6.QtCore import QEvent, QObject, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPixmap,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from .palette import FAMILY, TEXT, tertiary
from .style import BARE_STYLE

SEARCH_COMPACT_WIDTH = 220
HOLD_MS = 2000
TICK_MS = 16
SCROLL_SPEED = 45.0  # px per second
FADE_WIDTH = 24


class MarqueeTitle(QWidget):
    """Cyberpunk uppercase title with tertiary `_` cursor.

    Stays static when the text fits; smoothly scrolls back and forth (ping-pong)
    with a 2-second pause at each end when it overflows, and stops completely while
    hidden or when the window is minimized.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

        self._scope = ""
        self._font = QFont(FAMILY)
        self._font.setPixelSize(44)
        self._font.setBold(True)
        self._metrics = QFontMetricsF(self._font)
        self._text_width = 0.0
        self._scope_width = 0.0
        self._offset = 0.0
        self._phase = "hold_start"
        self._hold_left = HOLD_MS
        self._paused = False

        self.setFixedHeight(max(52, int(self._metrics.height()) + 4))

        self._timer = QTimer(self)
        self._timer.setInterval(TICK_MS)
        self._timer.timeout.connect(self._tick)

    def set_scope(self, text: str) -> None:
        upper = text.upper()
        if upper == self._scope:
            return
        self._scope = upper
        self._scope_width = self._metrics.horizontalAdvance(self._scope)
        self._text_width = self._scope_width + self._metrics.horizontalAdvance("_")
        self._reset_scroll()
        self.updateGeometry()
        self.update()

    def natural_width(self) -> int:
        return int(self._text_width) + 4

    def is_overflowing(self) -> bool:
        return self._overflow() > 1.0

    def _overflow(self) -> float:
        return max(0.0, self._text_width - max(0, self.width()))

    def _reset_scroll(self) -> None:
        self._offset = 0.0
        self._phase = "hold_start"
        self._hold_left = HOLD_MS
        self._sync_timer()

    def set_paused(self, paused: bool) -> None:
        if self._paused == paused:
            return
        self._paused = paused
        self._sync_timer()

    def _sync_timer(self) -> None:
        should_run = not self._paused and self.isVisible() and self._overflow() > 1.0
        if should_run and not self._timer.isActive():
            self._timer.start()
        elif not should_run and self._timer.isActive():
            self._timer.stop()

    def _tick(self) -> None:
        overflow = self._overflow()
        if overflow <= 1.0:
            self._offset = 0.0
            self._sync_timer()
            self.update()
            return

        if self._phase in ("hold_start", "hold_end"):
            self._hold_left -= TICK_MS
            if self._hold_left <= 0:
                self._phase = "scroll_left" if self._phase == "hold_start" else "scroll_right"
            return

        step = SCROLL_SPEED * (TICK_MS / 1000.0)
        if self._phase == "scroll_left":
            self._offset += step
            if self._offset >= overflow:
                self._offset = overflow
                self._phase = "hold_end"
                self._hold_left = HOLD_MS
        else:
            self._offset -= step
            if self._offset <= 0.0:
                self._offset = 0.0
                self._phase = "hold_start"
                self._hold_left = HOLD_MS
        self.update()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._reset_scroll()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._sync_timer()

    def paintEvent(self, event) -> None:
        width = self.width()
        height = self.height()
        if width <= 0 or height <= 0 or not self._scope:
            return

        dpr = self.devicePixelRatioF() or 1.0
        overflow = self._overflow()
        if overflow <= 1.0:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
            self._draw_text(painter, 0.0, height)
            painter.end()
            return

        # Render onto an offscreen transparent buffer so we can alpha-fade clipped edges cleanly.
        buf = QPixmap(int(width * dpr), int(height * dpr))
        buf.setDevicePixelRatio(dpr)
        buf.fill(Qt.GlobalColor.transparent)
        bp = QPainter(buf)
        bp.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        self._draw_text(bp, -self._offset, height)

        bp.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        fade_left = self._offset > 1.0
        fade_right = self._offset < overflow - 1.0
        if fade_left or fade_right:
            fade = min(FADE_WIDTH, width * 0.2)
            grad = QLinearGradient(0, 0, width, 0)
            if fade_left:
                grad.setColorAt(0.0, QColor(0, 0, 0, 0))
                grad.setColorAt(fade / width, QColor(0, 0, 0, 255))
            else:
                grad.setColorAt(0.0, QColor(0, 0, 0, 255))
            if fade_right:
                grad.setColorAt(1.0 - fade / width, QColor(0, 0, 0, 255))
                grad.setColorAt(1.0, QColor(0, 0, 0, 0))
            else:
                grad.setColorAt(1.0, QColor(0, 0, 0, 255))
            bp.fillRect(QRectF(0, 0, width, height), grad)
        bp.end()

        painter = QPainter(self)
        painter.drawPixmap(0, 0, buf)
        painter.end()

    def _draw_text(self, painter: QPainter, x: float, height: float) -> None:
        baseline = (height + self._metrics.ascent() - self._metrics.descent()) / 2.0
        painter.setFont(self._font)
        painter.setPen(QColor(TEXT))
        painter.drawText(QRectF(x, 0, self._scope_width + 4, height), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._scope)
        painter.setPen(QColor(tertiary()))
        painter.drawText(QRectF(x + self._scope_width, 0, self._text_width - self._scope_width + 4, height), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "_")


class Header(QObject):
    def __init__(self, window) -> None:
        super().__init__(window)
        self._window = window
        self._texts = window._title_layout.itemAt(window._title_layout.count() - 1).layout()
        self._texts.removeWidget(window._subtitle)
        self._texts.insertWidget(0, window._subtitle)

        self._marquee = MarqueeTitle(window._top_bar.title_pill)
        self._texts.addWidget(self._marquee)
        window._title.hide()

        self._old_min_width = window._top_bar.title_pill.minimumWidth()
        self._old_max_width = window._top_bar.title_pill.maximumWidth()
        window._top_bar.title_pill.setStyleSheet(BARE_STYLE)
        window._top_bar._controls.setStyleSheet(BARE_STYLE)

        window._top_bar.installEventFilter(self)
        window._top_bar._controls.installEventFilter(self)
        window.installEventFilter(self)
        self._sync_paused()

    def refresh(self) -> None:
        window = self._window
        in_settings = window._settings_mode
        window._subtitle.setVisible(not in_settings)
        scope = "Settings" if in_settings else window._search.placeholderText().removeprefix("Search in ")
        window._title_holder.hide()
        window._title.hide()
        window._title.setText(f"{scope.upper()}<span style='color:{tertiary()}'>_</span>")
        window._subtitle.setText("\u200a\u200a".join("ARCHIVE / LOCAL FOLDERS"))
        self._marquee.set_scope(scope)
        self._marquee.show()
        self._sync_width()

    def _sync_width(self) -> None:
        window = self._window
        bar = window._top_bar
        pill = bar.title_pill
        controls = bar._controls
        if controls.width() <= 0 or bar.width() <= 0:
            return
        left_margin = bar.layout().contentsMargins().left()
        right_margin = bar.layout().contentsMargins().right()
        pill_margins = window._title_layout.contentsMargins()
        extra_pill = pill_margins.left() + pill_margins.right()
        # Keep room for the pinned search box + gaps next to the window buttons.
        reserved = SEARCH_COMPACT_WIDTH + 2 * bar.SEARCH_GAP + 24
        available_pill = max(120, bar.width() - left_margin - right_margin - controls.width() - reserved)
        subtitle = window._subtitle.sizeHint().width() if not window._settings_mode else 0
        natural_pill = max(self._marquee.natural_width(), subtitle) + extra_pill
        target_pill = min(natural_pill, available_pill)
        pill.setFixedWidth(target_pill)
        self._marquee.setFixedWidth(max(40, target_pill - extra_pill))
        bar._place_search()

    def _sync_paused(self) -> None:
        self._marquee.set_paused(self._window.isMinimized())

    def eventFilter(self, watched, event) -> bool:
        etype = event.type()
        if watched is self._window and etype == QEvent.Type.WindowStateChange:
            self._sync_paused()
        elif watched in (self._window._top_bar, self._window._top_bar._controls) and etype in (
            QEvent.Type.Resize,
            QEvent.Type.Show,
        ):
            self._sync_width()
        return super().eventFilter(watched, event)

    def remove(self) -> None:
        window = self._window
        self._marquee.set_paused(True)
        window.removeEventFilter(self)
        window._top_bar.removeEventFilter(self)
        window._top_bar._controls.removeEventFilter(self)
        self._texts.removeWidget(self._marquee)
        self._marquee.deleteLater()
        window._top_bar.title_pill.setMinimumWidth(self._old_min_width)
        window._top_bar.title_pill.setMaximumWidth(self._old_max_width)
        window._title.setText("Settings" if window._settings_mode else window._title.text())
        window._title.show()
        window._subtitle.setVisible(not window._settings_mode)
        window._top_bar.title_pill.setStyleSheet("")
        window._top_bar._controls.setStyleSheet("")
        self._texts.removeWidget(window._subtitle)
        self._texts.addWidget(window._subtitle)
        window._title_holder.show()
