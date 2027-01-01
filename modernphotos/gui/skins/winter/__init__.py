from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QFrame, QLabel, QStyle, QStyleOptionSlider

from ..base import Metrics, Skin
from .art import (
    paint_bottom_snowdrift,
    paint_candy_cane,
    paint_candy_slider,
    paint_candy_stripe_edge,
    paint_card_cap,
    paint_gift,
    paint_gift_pile,
    paint_peeking_reindeer,
    paint_peppermint_candy,
    paint_pill_cap,
    paint_scarf,
    paint_sidebar_winter_scene,
    paint_sleigh,
    paint_snow,
    paint_snow_dots,
    paint_snow_switch,
    paint_snowflake,
)
from .style import stylesheet

_DARK = dict(
    chrome="#0d1623",
    content="#0d1623",
    content_edge="#263951",
    float_bg="#182536",
    float_edge="#2f455f",
    control="#223349",
    control_hover="#2b405a",
    control_pressed="#1d2d40",
    stroke="#354c68",
    stroke_hover="#4a6484",
    text="#f4f8fc",
    text_dim="#b7c7d9",
    text_muted="#8ea4bc",
    card="#182536",
    card_stroke="#2f455f",
    card_hover="#1f2f44",
    sidebar_hover="#223349",
    sidebar_selected="#24374f",
    separator="#2b3f57",
    search_bg="#182536",
    search_border="#2f455f",
    search_border_bottom="#3e5775",
    search_hover_bg="#1f2f44",
    search_hover_border="#4a6484",
    search_focus_bg="#182536",
    search_focus_border="#5a7698",
    pill_bg="#e6182536",
    pill_border="#2f455f",
    pill_text="#f4f8fc",
    timeline_bg="#e6182536",
)

_LIGHT = dict(
    chrome="#eaf2fa",
    content="#eaf2fa",
    content_edge="#b9cee2",
    float_bg="#ffffff",
    float_edge="#b9cee2",
    control="#eaf2fa",
    control_hover="#dfeaf5",
    control_pressed="#d3e2f0",
    stroke="#bdd1e4",
    stroke_hover="#9db8d2",
    text="#102030",
    text_dim="#4b6074",
    text_muted="#5c7185",
    card="#ffffff",
    card_stroke="#b9cee2",
    card_hover="#f5f9fe",
    sidebar_hover="#edf4fb",
    sidebar_selected="#dfeaf5",
    separator="#c9dae9",
    search_bg="#ffffff",
    search_border="#b9cee2",
    search_border_bottom="#9db8d2",
    search_hover_bg="#f6fafe",
    search_hover_border="#9db8d2",
    search_focus_bg="#ffffff",
    search_focus_border="#8aaac9",
    pill_bg="#f2ffffff",
    pill_border="#b9cee2",
    pill_text="#102030",
    timeline_bg="#f0ffffff",
)


GALLERY_LEFT_PILE = (("gb", 12, 58, 48, -7), ("gr", 52, 44, 36, 8))
GALLERY_RIGHT_PILE = (("gg", 20, 84, 64, -5), ("gr", 68, 68, 56, 6), ("gy", 0, 48, 38, -10))
SETTINGS_LEFT_PILE = (("gg", 0, 108, 84, -4), ("gr", 72, 84, 66, 5), ("gy", 50, 56, 42, -9), ("gb", 128, 62, 46, 8))
CARD_PILE = (("gb", 0, 40, 32, -6), ("gy", 34, 30, 24, 7), ("gr", 60, 36, 28, -4))
SETTINGS_RIGHT_PILE = (("gr", 30, 82, 62, -6), ("gb", 82, 66, 52, 8), ("gy", 0, 48, 36, -10))


class WinterSkin(Skin):
    """Festive floating-pill layout with snow caps, a knitted scarf, candy canes, and reindeer."""

    id = "winter"
    label = "Winter"
    metrics = Metrics(66, 46, 280, 12.0, 6, 8, 14, 12.0, 22, (12, 12, 4, 12))
    sidebar_menu_gap = 24  # room for the a knitted scarf between the menu button and the list
    sidebar_footer = 150  # room for the snow scene, so the folder tree never scrolls over it
    title_height = 46
    toolbar_height = 46
    nav_highlight = "nav_active_bg"
    nav_accent_text = True
    settings_nav_accent_text = True
    page_tone = "chrome"
    logo_file = "icon-winter.png"
    title_icon_color = "#ffffff"  # the icon sits on a green disc in both themes
    dark_colors = _DARK
    light_colors = _LIGHT

    def stylesheet(self, palette) -> str:
        return stylesheet(palette)

    def paint_splash_card(self, painter, card: QRectF, palette) -> None:
        super().paint_splash_card(painter, card, palette)
        painter.save()
        inside = QPainterPath()
        inside.addRoundedRect(card.adjusted(1.0, 1.0, -1.0, -1.0), 13.0, 13.0)
        painter.setClipPath(inside)
        paint_snow_dots(painter, card, palette.dark, seed=11, spacing=4200)
        paint_bottom_snowdrift(painter, card, palette.dark)
        painter.restore()
        flake = QColor("#cfe3f7" if palette.dark else "#7fa6cb")
        paint_snowflake(painter, card.left() + 44.0, card.top() + 58.0, 11.0, flake)
        paint_snowflake(painter, card.right() - 50.0, card.top() + 90.0, 8.0, flake)
        paint_card_cap(painter, "card1", card, palette.dark)

    def category_fills(self, palette):
        hover = QColor(palette.sidebar_hover)
        return hover, QColor(palette.nav_active_bg)

    def arrange_top_bar(self, bar, layout) -> None:
        layout.setContentsMargins(8, 12, 12, 8)
        layout.setSpacing(10)
        bar.title_pill.setParent(bar)
        bar.toolbar_pill.setParent(bar)
        layout.addWidget(bar.title_pill)
        layout.addStretch(1)
        layout.addWidget(bar.toolbar_pill)
        bar.title_pill.show()

    def search_bounds(self, bar) -> tuple[int, int]:
        right = bar.toolbar_pill if bar.toolbar_pill.isVisible() else bar._controls
        return bar.title_pill.geometry().right() + 1, right.geometry().left()

    def attach(self, window) -> None:
        window._column_layout.insertWidget(0, window._top_bar)
        window._header.hide()

    def paint_content(self, painter, rect, palette, over_backdrop: bool) -> None:
        if not over_backdrop:
            painter.fillRect(rect, QColor(palette.chrome))
        paint_snow_dots(painter, QRectF(rect), palette.dark, seed=7)
        paint_bottom_snowdrift(painter, QRectF(rect), palette.dark)

    def paint_nav_marker(self, painter, top: float, height: float, color) -> None:
        # Drawn as a candy-cane striped accent along the left edge of the active nav row.
        rect = QRectF(0.0, top + 1.0, 26.0, max(0.0, height - 2.0))
        paint_candy_stripe_edge(painter, rect, radius=self.metrics.row_radius, strip_width=8.0)

    def paint_settings_nav_marker(self, painter, pill_rect: QRectF, palette) -> None:
        paint_candy_stripe_edge(painter, pill_rect, radius=6.0, strip_width=7.5)

    def paint_sidebar_card(self, painter: QPainter, rect: QRectF, palette, compact: bool = False) -> None:
        # falling snow goes first, so the scene, the scarf and the menu all stay in front of it
        paint_snow_dots(painter, rect.adjusted(5.0, 24.0, -5.0, -5.0), palette.dark, seed=5, spacing=6500)
        if not compact and rect.height() >= 520 and rect.width() >= 150:
            paint_sidebar_winter_scene(painter, rect, self.metrics.sidebar_card_radius, palette.dark)
            paint_scarf(painter, rect.left() + 12.0, rect.top() + 88.0, rect.width() - 24.0, sag=5.0)
        paint_snow(painter, "sidebar", QRectF(rect.left(), rect.top() - 3.0, rect.width(), 28.0), palette.dark)

    def paint_top_bar_decorations(self, painter: QPainter, bar, palette) -> None:
        search = bar._search
        for widget, shape in (
            (bar.title_pill, "title"), (search, "search"), (bar.toolbar_pill, "toolbar"), (bar._controls, "window"),
        ):
            if widget is not None and widget.isVisible():
                paint_pill_cap(painter, shape, QRectF(widget.geometry()), palette.dark)
        # Santa flies through the empty sky beside the title, never over the photos (the Settings page has its own)
        if bar.toolbar_pill.isVisible() and search.isVisible():
            left = bar.title_pill.geometry().right() + 16
            room = search.geometry().left() - 16 - left
            if room >= 140:
                width = min(room, 196)
                height = width * 88 / 300
                paint_sleigh(painter, QRectF(left + (room - width) / 2, (bar.height() - height) / 2, width, height))

    def paint_top_bar_background(self, painter: QPainter, bar, palette) -> None:
        paint_snow_dots(painter, QRectF(bar.rect()), palette.dark, seed=3)

    def paint_gallery_background(self, painter: QPainter, rect: QRectF, palette) -> None:
        paint_snow_dots(painter, rect, palette.dark, seed=11)

    def paint_gallery_overlay(self, painter: QPainter, rect: QRectF, palette) -> None:
        paint_bottom_snowdrift(painter, rect, palette.dark)
        if rect.width() >= 480 and rect.height() >= 320:
            paint_gift_pile(painter, rect.left() + 4, rect.bottom() + 4, GALLERY_LEFT_PILE)
            paint_gift_pile(painter, rect.right() - 176, rect.bottom() + 4, GALLERY_RIGHT_PILE)

    def paint_settings_card(self, painter: QPainter, rect: QRectF, palette, index: int = 0) -> None:
        paint_card_cap(painter, "card1" if index % 2 == 0 else "card2", rect, palette.dark)

    def paint_settings_nav_card(self, painter: QPainter, rect: QRectF, palette) -> None:
        paint_card_cap(painter, "card2", rect, palette.dark)

    def paint_switch(self, painter: QPainter, rect: QRectF, position: float, off_color: QColor) -> bool:
        paint_snow_switch(painter, rect, position, off_color)
        return True

    def paint_settings_slider(self, painter: QPainter, slider, palette) -> bool:
        option = QStyleOptionSlider()
        slider.initStyleOption(option)
        style = slider.style()
        groove = QRectF(style.subControlRect(QStyle.ComplexControl.CC_Slider, option, QStyle.SubControl.SC_SliderGroove, slider))
        handle = QRectF(style.subControlRect(QStyle.ComplexControl.CC_Slider, option, QStyle.SubControl.SC_SliderHandle, slider))
        paint_candy_slider(painter, groove, handle, palette.dark, QRectF(slider.rect()))
        return True

    def _paint_category_decorations(self, painter: QPainter, page) -> None:
        """Every category below Personalization: a scarf by its title, an ornament on its first card."""
        viewport = page._scroll.viewport()
        view = QRectF(viewport.mapTo(page, viewport.rect().topLeft()), viewport.size())
        fade = max(1.0, float(page._scroll.fade_height()))

        def scrolling(y: float) -> bool:
            strength = max(0.0, min(1.0, (y - view.top()) / fade, (view.bottom() - y) / fade))
            painter.setOpacity(strength)
            return strength > 0.0

        painter.save()
        categories = [holder for key, holder in page._pages.items() if key != "personalization"]
        for number, holder in enumerate(categories):
            title = holder.findChild(QLabel, "SettingsPageTitle")
            if title is not None and title.isVisible() and scrolling(title.mapTo(page, title.rect().center()).y()):
                pos = title.mapTo(page, title.rect().topLeft())
                text_width = title.fontMetrics().horizontalAdvance(title.text())
                paint_scarf(painter, pos.x() + text_width + 30.0, pos.y() + 11.0, 148.0, sag=6.0)

            card = next((c for c in holder.findChildren(QFrame, "SettingCard") if c.isVisible()), None)
            if card is None or card.width() < 420:
                continue
            corner = card.mapTo(page, card.rect().topRight())
            if not scrolling(corner.y()):
                continue
            x, y = corner.x(), corner.y()
            kind = number % 4
            if kind == 0:
                paint_peppermint_candy(painter, x - 231, y - 12, 40, -12)
                paint_peeking_reindeer(painter, x - 151, y - 63)
            elif kind == 1:
                paint_gift(painter, "gr", x - 96, y - 36, 38, 8)
                paint_gift(painter, "gg", x - 128, y - 25, 28, -9)
                paint_candy_cane(painter, x - 14, y - 24, 54, 14)
            elif kind == 2:
                paint_sleigh(painter, QRectF(x - 190, y - 58, 180, 48))
            else:
                paint_peppermint_candy(painter, x - 170, y - 12, 34, 16)
                paint_gift_pile(painter, x - 110, y + 4, CARD_PILE)
        painter.restore()

    def paint_settings_page_decorations(self, painter: QPainter, overlay, page, palette) -> None:
        area = QRectF(overlay.rect())
        paint_bottom_snowdrift(painter, area, palette.dark)

        nav = page._nav_card
        nav_rect = QRectF(nav.mapTo(page, nav.rect().topLeft()), nav.size())
        compact = nav_rect.width() < 160
        if not compact:
            # two presents resting on the category list, Santa flying above it
            paint_gift(painter, "gr", nav_rect.right() - 56, nav_rect.top() - 36, 38, 8)
            paint_gift(painter, "gg", nav_rect.right() - 88, nav_rect.top() - 25, 28, -9)
            width = min(nav_rect.width() + 16, 232)
            height = width * 80 / 300
            top = nav_rect.top() - height - 44
            if top >= 8:
                paint_sleigh(painter, QRectF(nav_rect.center().x() - width / 2, top, width, height))
            if area.bottom() - nav_rect.bottom() >= 130:
                paint_gift_pile(painter, nav_rect.left() + 14, area.bottom() + 6, SETTINGS_LEFT_PILE)

        self._paint_category_decorations(painter, page)

        first_card = getattr(page, "_theme_card", None)
        if first_card is None or not first_card.isVisible():
            return
        card = QRectF(first_card.mapTo(page, first_card.rect().topLeft()), first_card.size())
        if area.right() - card.right() >= 140:
            paint_gift_pile(painter, area.right() - 136, area.bottom() + 6, SETTINGS_RIGHT_PILE)

        # the decorations that scroll with the cards fade out with them
        viewport = page._scroll.viewport()
        view = QRectF(viewport.mapTo(page, viewport.rect().topLeft()), viewport.size())
        fade = max(1.0, float(page._scroll.fade_height()))

        def scrolling(y: float) -> bool:
            strength = max(0.0, min(1.0, (y - view.top()) / fade, (view.bottom() - y) / fade))
            painter.setOpacity(strength)
            return strength > 0.0

        painter.save()
        title = getattr(page, "_personalization_title", None)
        if title is not None and title.isVisible() and scrolling(title.mapTo(page, title.rect().center()).y()):
            pos = title.mapTo(page, title.rect().topLeft())
            text_width = title.fontMetrics().horizontalAdvance(title.text())
            paint_scarf(painter, pos.x() + text_width + 30.0, pos.y() + 11.0, 148.0, sag=6.0)
        if scrolling(card.center().y()):
            paint_peppermint_candy(painter, card.right() - 231, card.top() - 12, 40, -12)
            paint_peeking_reindeer(painter, card.right() - 151, card.top() - 63)
        skin_card = getattr(page, "_skin_card", None)
        if skin_card is not None and skin_card.isVisible():
            corner = skin_card.mapTo(page, skin_card.rect().topRight())
            if scrolling(corner.y()):
                paint_candy_cane(painter, corner.x() - 14, corner.y() - 24, 54, 14)
        background = getattr(page, "window_background_card", None)
        if background is not None and background.isVisible():
            corner = background.mapTo(page, background.rect().bottomRight())
            if scrolling(corner.y()):
                paint_peppermint_candy(painter, corner.x() - 48, corner.y() - 12, 34, 16)
        painter.restore()
