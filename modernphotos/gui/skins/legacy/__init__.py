from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen

from ..base import Metrics, Skin
from .style import stylesheet

# Grey surfaces like Windows Photos rather than near-black. Accent stays the user's.
_DARK = dict(
    chrome="#202020", content="#272727", content_edge="#1b1b1b", float_bg="#202020", float_edge="#353535",
    control="#2d2d2d", sidebar_selected="#2d2d2d", sidebar_hover="#282828", separator="#333333",
    card="#2d2d2d", card_stroke="#1f1f1f", card_hover="#323232", placeholder="#303030", thumb_bg="#303030",
)
_LIGHT = dict(
    chrome="#f3f3f3", content="#f9f9f9", content_edge="#e5e5e5", float_bg="#f3f3f3", float_edge="#e5e5e5",
    sidebar_selected="#eaeaea", sidebar_hover="#ededed",
)


class LegacySkin(Skin):
    """Full-width title bar with a page header, like Windows Photos."""

    id = "legacy"
    label = "Legacy"
    metrics = Metrics(48, 32, 710, 2.0, 4, 32, 16, 4.0, 0, (0, 0, 0, 0))
    title_height = 71
    toolbar_height = 58  # 6px lower, in line with the title
    show_sidebar_brand = False  # shown in the title bar instead
    show_toolbar_settings = False
    nav_highlight = "sidebar_selected"
    nav_accent_text = False
    page_tone = "content"
    dark_colors = _DARK
    light_colors = _LIGHT
    CONTENT_RADIUS = 8.0

    def stylesheet(self, palette) -> str:
        return stylesheet(palette)

    def category_fills(self, palette):
        base = 255 if palette.dark else 0
        return QColor(base, base, base, 24 if palette.dark else 16), QColor(base, base, base, 38 if palette.dark else 26)

    def paint_splash_card(self, painter, card: QRectF, palette) -> None:
        painter.setPen(QPen(QColor(palette.content_edge), 1.0))
        painter.setBrush(QColor(palette.chrome))
        area = card.adjusted(0.5, 0.5, -0.5, -0.5)
        painter.drawRoundedRect(area, self.CONTENT_RADIUS, self.CONTENT_RADIUS)
        # the sheet below the title bar, as in the main window
        painter.save()
        sheet = QPainterPath()
        sheet.addRoundedRect(area, self.CONTENT_RADIUS, self.CONTENT_RADIUS)
        painter.setClipPath(sheet)
        self.paint_content(painter, area.adjusted(0.0, 22.0, 0.0, 0.0).toRect(), palette, False)
        painter.restore()

    def layer_color(self, palette):
        return QColor(58, 58, 58, 90) if palette.dark else QColor(255, 255, 255, 128)

    def arrange_top_bar(self, bar, layout) -> None:
        layout.setContentsMargins(16, 0, 6, 0)
        layout.setSpacing(10)
        for widget in (bar.logo, bar.app_name, bar.add_folder_button, bar.settings_button):
            widget.show()
        layout.addWidget(bar.logo)
        layout.addWidget(bar.app_name)
        layout.addStretch(1)
        layout.addWidget(bar.add_folder_button)
        layout.addWidget(bar.settings_button)

    def search_bounds(self, bar) -> tuple[int, int]:
        return bar.app_name.geometry().right() + 1, bar.add_folder_button.geometry().left()

    def attach(self, window) -> None:
        window._outer_layout.insertWidget(0, window._top_bar)
        window._header_layout.addWidget(window._title_pill, 0, Qt.AlignmentFlag.AlignTop)
        window._header_layout.addStretch(1)
        window._header_layout.addWidget(window._toolbar_pill, 0, Qt.AlignmentFlag.AlignTop)
        window._title_pill.show()
        window._header.show()
        window._panel.setContentsMargins(1, 1, 0, 0)  # keeps the pages off the sheet's edge

    def detach(self, window) -> None:
        super().detach(window)
        window._panel.setContentsMargins(0, 0, 0, 0)

    def title_margins(self, left: int) -> tuple[int, int]:
        return 0, 7

    def paint_content(self, painter, rect, palette, over_backdrop: bool) -> None:
        # drawn past the right and bottom edges so only the top-left corner shows as round
        area = QRectF(rect).adjusted(0.5, 0.5, self.CONTENT_RADIUS, self.CONTENT_RADIUS)
        path = QPainterPath()
        path.addRoundedRect(area, self.CONTENT_RADIUS, self.CONTENT_RADIUS)
        painter.fillPath(path, self.layer_color(palette) if over_backdrop else QColor(palette.content))
        edge = QColor(palette.content_edge)
        if over_backdrop:
            edge = QColor(0, 0, 0, 90 if palette.dark else 30)
        painter.setPen(QPen(edge, 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

    def paint_nav_marker(self, painter, top: float, height: float, color) -> None:
        painter.setBrush(color)
        painter.drawRoundedRect(QRectF(0, top + height / 2 - 8, 3, 16), 1.5, 1.5)
