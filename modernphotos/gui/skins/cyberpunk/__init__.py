from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen

from ..base import Metrics, Skin
from .artwork import paint_artwork
from .backgrounds import DESIGNS, paint_background
from .bottom_bar import BottomBar
from .date_column import paint_date
from .header import Header, SEARCH_COMPACT_WIDTH
from .logo import paint_logo
from .menu import MENU_SHEET, paint_menu
from .palette import ACCENT_CHOICES, FAMILY, HEADER_CENTRE, colors, primary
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
    show_nav_counts = False
    badge_inset = 0
    compact_inner_width = 64
    date_column = True
    menu_sheet = MENU_SHEET
    font_family = FAMILY
    accent_choices = ACCENT_CHOICES
    fixed_theme = "dark"
    tabbed_settings = True
    opacity_presets = (30, 65, 100)
    backgrounds = {key: label for key, (label, _paint) in DESIGNS.items()}
    steady_settings_nav = True
    _header = None
    _bar = None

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

    def nav_label(self, text: str) -> str:
        return "Favs" if text == "Favourites" else text

    def paint_sidebar_card(self, painter, rect, palette, compact: bool = False) -> None:
        paint_artwork(painter, rect, compact)
        painter.setPen(QPen(QColor("#2a2e42"), 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(chamfered(rect.adjusted(1, 1, -1, -1), 12))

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

    def detach(self, window) -> None:
        self._shell.remove()
        self._bar.remove()
        self._header.remove()
        self._header = self._bar = None
        super().detach(window)
