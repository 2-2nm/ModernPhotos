from dataclasses import dataclass

from PySide6.QtGui import QColor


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
    dark_colors: dict = {}
    light_colors: dict = {}

    def category_fills(self, palette):
        """(hover, selected) fills of the Settings category list."""
        hover = QColor(palette.control)
        hover.setAlpha(110)
        return hover, QColor(palette.control)

    def stylesheet(self, palette) -> str:
        return ""

    def arrange_top_bar(self, bar, layout) -> None:
        raise NotImplementedError

    def search_bounds(self, bar) -> tuple[int, int]:
        raise NotImplementedError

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
