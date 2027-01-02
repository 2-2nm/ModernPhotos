from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainterPath, QPen

from ..base import Metrics, Skin
from .artwork import paint_artwork
from .backgrounds import DESIGNS, paint_background
from .bottom_bar import BottomBar
from .date_column import paint_date
from .header import Header, SEARCH_COMPACT_WIDTH
from .logo import paint_logo
from .menu import FLYOUT_HEADER, MENU_SHEET, paint_flyout, paint_menu
from .palette import ACCENT_CHOICES, FAMILY, HEADER_CENTRE, colors, primary, secondary
from .shapes import chamfered
from .shell import Shell
from .style import style
from .tiles import paint_badge, paint_check

SEARCH_MAX_WIDTH = 420


class CyberpunkSkin(Skin):
    id = "cyberpunk"
    label = "Cyberpunk"
    metrics = Metrics(120, 40, SEARCH_MAX_WIDTH, 0.0, 16, 120, 14, 0.0, 0, (12, 12, 4, 12))
    title_height = 80
    toolbar_height = 50
    nav_accent_text = True
    caption_radius = 0
    hover_icon_color = colors()["on_accent"]
    nav_row_height = 40
    sidebar_footer = 170  # room for the cat and the counts, so the folder tree never scrolls over them
    show_nav_counts = False
    badge_inset = 0
    compact_inner_width = 64
    date_column = True
    menu_sheet = MENU_SHEET
    flyout_header = FLYOUT_HEADER
    font_family = FAMILY
    accent_choices = ACCENT_CHOICES
    fixed_theme = "dark"
    tabbed_settings = True
    opacity_presets = (30, 65, 100)
    backgrounds = {key: label for key, (label, _paint) in DESIGNS.items()}
    steady_settings_nav = True
    _header = None
    _bar = None
    _archive = (0, 0)  # photos and videos in the shown view, search included

    @property
    def fixed_accent(self) -> str:
        return primary()

    @property
    def dark_colors(self) -> dict:
        return colors()

    light_colors = dark_colors

    def paint_background(self, design: str, painter, width: int, height: int) -> None:
        paint_background(design, painter, width, height)

    def stylesheet(self, palette) -> str:
        return style()

    def tile_path(self, rect: QRectF, radius: float) -> QPainterPath:
        return chamfered(rect)

    def paint_date(self, painter, rect, position: int, timestamp: float, count: int) -> None:
        paint_date(painter, rect, position, timestamp, count)

    def paint_badge(self, painter, area, label: str) -> bool:
        paint_badge(painter, area, label)
        return True

    def paint_check(self, painter, rect, selected: bool) -> bool:
        paint_check(painter, rect, selected)
        return True

    def paint_menu(self, menu) -> None:
        paint_menu(menu)

    def paint_flyout(self, painter, rect, title: str) -> bool:
        paint_flyout(painter, rect, title)
        return True

    def nav_label(self, text: str) -> str:
        return "Favs" if text == "Favourites" else text

    def paint_sidebar_card(self, painter, rect, palette, compact: bool = False) -> None:
        paint_artwork(painter, rect, compact, self._archive)
        painter.setPen(QPen(QColor("#2a2e42"), 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(chamfered(rect.adjusted(1, 1, -1, -1), 12))

    def paint_splash_card(self, painter, card: QRectF, palette) -> None:
        area = card.adjusted(1.0, 1.0, -1.0, -1.0)
        painter.fillPath(chamfered(area, 22.0), QColor(palette.chrome))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(palette.accent), 1.5))
        painter.drawPath(chamfered(area, 22.0))
        # corner ticks and a two-tone rule, the skin's usual trim
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(palette.accent))
        painter.drawRect(QRectF(area.left() + 28.0, area.bottom() - 16.0, 46.0, 3.0))
        painter.setBrush(QColor(secondary()))
        painter.drawRect(QRectF(area.left() + 80.0, area.bottom() - 16.0, 14.0, 3.0))
        painter.drawRect(QRectF(area.right() - 40.0, area.top() + 14.0, 24.0, 3.0))

    def paint_splash_logo(self, painter, target: QRectF) -> None:
        paint_logo(painter, target)

    def paint_splash_title(self, painter, area: QRectF, title: str, palette) -> None:
        font = painter.font()
        font.setPixelSize(22)
        font.setBold(True)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 3.0)
        painter.setFont(font)
        for offset, color in ((2.0, secondary()), (0.0, palette.accent)):  # two-tone, like the trim
            painter.setPen(QColor(color))
            painter.drawText(area.translated(offset, offset), Qt.AlignmentFlag.AlignCenter, title.upper())

    def paint_sidebar_logo(self, painter, target) -> None:
        paint_logo(painter, target)

    def arrange_top_bar(self, bar, layout) -> None:
        layout.setContentsMargins(24, 0, 8, 0)
        bar.title_pill.setParent(bar)
        layout.addWidget(bar.title_pill)
        layout.addStretch(1)
        bar.title_pill.show()

    def search_bounds(self, bar) -> tuple[int, int]:
        right = bar._controls.geometry().left()
        left = bar.title_pill.geometry().right() + 24
        needed = SEARCH_COMPACT_WIDTH + 2 * bar.SEARCH_GAP
        if right - left < needed:
            left = max(0, right - needed)
        return left, right

    def search_span(self, left: int, right: int, centre: int, maximum: int) -> tuple[int, int]:
        width = min(maximum, right - left)
        return max(left, min(centre - width // 2, right - width)), width

    def search_top(self, controls, height: int) -> int:
        return HEADER_CENTRE - height // 2

    def attach(self, window) -> None:
        window._column_layout.insertWidget(0, window._top_bar)
        window._header.hide()
        self._bar = BottomBar(window)
        self._header = Header(window)
        self._shell = Shell(window)

    def decorate_header(self, window) -> None:
        if self._header is None:
            return
        self._header.refresh()
        self._bar.refresh()
        self._refresh_archive(window)

    def _refresh_archive(self, window) -> None:
        videos = window._model.video_count()
        archive = (window._model.rowCount() - videos, videos)
        if archive != self._archive:
            self._archive = archive
            window._sidebar.card.update()

    def detach(self, window) -> None:
        self._shell.remove()
        self._bar.remove()
        self._header.remove()
        self._header = self._bar = None
        super().detach(window)
