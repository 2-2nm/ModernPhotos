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
    show_sidebar_brand = True
    show_toolbar_settings = True
    nav_highlight = "nav_active_bg"
    nav_accent_text = True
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
