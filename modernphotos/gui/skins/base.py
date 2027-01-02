from dataclasses import dataclass

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen

from ..common.branding import logo_pixmap


@dataclass(frozen=True)
class Metrics:
    top_bar_height: int
    search_height: int
    search_max_width: int
    tile_radius: float
    tile_gap: int
    grid_margin_left: int
    grid_top_padding: int
    row_radius: float
    sidebar_card_radius: int
    sidebar_margins: tuple[int, int, int, int]  # left, top, right, bottom


class Skin:
    """The core creates every widget and connects its signals; a skin only arranges and paints them."""

    id: str
    label: str
    metrics: Metrics
    title_height: int
    toolbar_height: int
    sidebar_menu_gap = 4  # between the menu button and the navigation list
    sidebar_footer = 0  # kept free under the list (for artwork painted on the sidebar card)
    show_sidebar_brand = True
    show_toolbar_settings = True
    nav_highlight = "nav_active_bg"
    nav_accent_text = True
    logo_file = "icon.png"  # sidebar logo, in assets/
    title_icon_color = None  # title pill icon; None follows the theme
    settings_nav_accent_text = False
    page_tone = "chrome"
    date_column = False
    menu_sheet = ""  # style of the toolbar menus when the skin paints them itself (paint_menu)
    flyout_header = 0  # room for a heading above the sidebar flyout's rows
    font_family: str | None = None  # sidebar text; None keeps the app font
    fixed_accent: str | None = None  # set when the skin has its own accent: the Accent color setting is greyed out
    show_nav_counts = True
    badge_inset = 8
    nav_row_height: int | None = None
    accent_choices: tuple[tuple[str, str], ...] = ()  # (label, key): the skin's own accent colors, instead of the app's
    fixed_theme: str | None = None  # set when the skin ignores Light / Dark: that setting is greyed out
    tabbed_settings = False  # Settings as tabs across the top instead of the category list
    opacity_presets: tuple[int, ...] = ()  # tabbed Settings: these choices instead of the opacity slider
    backgrounds: dict[str, str] = {}  # window backgrounds only this skin has: id -> label
    steady_settings_nav = False  # the Settings category list stays put while the page slides in
    compact_inner_width: int | None = None
    dark_colors: dict = {}
    light_colors: dict = {}

    def category_fills(self, palette):
        """(hover, selected) fills of the Settings category list."""
        hover = QColor(palette.control)
        hover.setAlpha(110)
        return hover, QColor(palette.control)

    def paint_background(self, design: str, painter, width: int, height: int) -> None:
        pass

    def stylesheet(self, palette) -> str:
        return ""

    def paint_badge(self, painter, area, label: str) -> bool:
        return False

    def paint_check(self, painter, rect, selected: bool) -> bool:
        return False

    def paint_menu(self, menu) -> None:
        pass

    def paint_flyout(self, painter, rect, title: str) -> bool:
        """Draw the sidebar flyout's panel; False keeps the acrylic one."""
        return False

    def nav_label(self, text: str) -> str:
        return text

    def tile_path(self, rect, radius: float) -> QPainterPath:
        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        return path

    def decorate_header(self, window) -> None:
        pass

    def paint_date(self, painter, rect, position: int, timestamp: float, count: int) -> None:
        pass

    def arrange_top_bar(self, bar, layout) -> None:
        raise NotImplementedError

    def search_bounds(self, bar) -> tuple[int, int]:
        raise NotImplementedError

    def search_span(self, left: int, right: int, centre: int, maximum: int) -> tuple[int, int]:
        half = min(centre - left, right - centre)
        width = max(0, min(maximum, 2 * half))
        return round(centre - width / 2), width

    def search_top(self, controls, height: int) -> int:
        return controls.top() + (controls.height() - height) // 2

    def attach(self, window) -> None:
        raise NotImplementedError

    def detach(self, window) -> None:
        """Takes back everything attach() placed, so the next skin starts clean."""
        for layout in (window._header_layout, window._outer_layout, window._column_layout):
            layout.removeWidget(window._top_bar)
        while window._header_layout.count():
            window._header_layout.takeAt(0)

    def title_margins(self, left: int) -> tuple[int, int]:
        return left, 0

    def layer_color(self, palette):
        """Tint of the content sheet over a window background (picture, Mica, Acrylic); None for no sheet."""
        return None

    def paint_content(self, painter, rect, palette, over_backdrop: bool) -> None:
        pass

    def paint_nav_marker(self, painter, top: float, height: float, color) -> None:
        pass

    def paint_sidebar_card(self, painter, rect, palette, compact: bool = False) -> None:
        pass

    # // start-up splash: one layout for all skins (see gui/splash.py), each paints it its own way

    def paint_splash_card(self, painter, card: QRectF, palette) -> None:
        painter.setPen(QPen(QColor(palette.float_edge), 1.0))
        painter.setBrush(QColor(palette.chrome))
        painter.drawRoundedRect(card.adjusted(0.5, 0.5, -0.5, -0.5), 14.0, 14.0)

    def paint_splash_logo(self, painter, target: QRectF) -> None:
        ratio = painter.device().devicePixelRatioF()
        picture = logo_pixmap(round(target.width() * ratio), self.logo_file)
        painter.drawPixmap(target, picture, QRectF(picture.rect()))

    def paint_splash_title(self, painter, area: QRectF, title: str, palette) -> None:
        font = painter.font()
        font.setPixelSize(20)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(palette.text))
        painter.drawText(area, Qt.AlignmentFlag.AlignCenter, title)

    def paint_sidebar_logo(self, painter, target) -> None:
        pass

    def paint_top_bar_decorations(self, painter, bar, palette) -> None:
        pass

    def paint_top_bar_background(self, painter, bar, palette) -> None:
        pass

    def paint_gallery_background(self, painter, rect, palette) -> None:
        pass

    def paint_gallery_overlay(self, painter, rect, palette) -> None:
        pass

    def paint_settings_card(self, painter, rect, palette, index: int = 0) -> None:
        pass

    def paint_settings_nav_card(self, painter, rect, palette) -> None:
        pass

    def paint_settings_nav_marker(self, painter, pill_rect, palette) -> None:
        pass

    def paint_switch(self, painter, rect, position: float, off_color) -> bool:
        """Draw an On/Off switch (position 0 = off, 1 = on); False keeps the standard one."""
        return False

    def paint_settings_slider(self, painter, slider, palette) -> bool:
        return False

    def paint_settings_page_decorations(self, painter, overlay, page, palette) -> None:
        pass
