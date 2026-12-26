from ..base import Metrics, Skin


class ModernSkin(Skin):
    """Floating pills."""

    id = "modern"
    label = "Modern"
    metrics = Metrics(66, 46, 280, 12.0, 6, 8, 14, 12.0, 22, (12, 12, 4, 12))
    title_height = 46
    toolbar_height = 46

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
