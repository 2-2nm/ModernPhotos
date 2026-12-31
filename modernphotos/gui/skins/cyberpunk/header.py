from .palette import tertiary
from .style import BARE_STYLE


class Header:
    def __init__(self, window) -> None:
        self._window = window
        self._texts = window._title_layout.itemAt(window._title_layout.count() - 1).layout()
        self._texts.removeWidget(window._subtitle)
        self._texts.insertWidget(0, window._subtitle)
        window._top_bar.title_pill.setStyleSheet(BARE_STYLE)
        window._top_bar._controls.setStyleSheet(BARE_STYLE)

    def refresh(self) -> None:
        window = self._window
        in_settings = window._settings_mode
        window._subtitle.setVisible(not in_settings)
        scope = "Settings" if in_settings else window._search.placeholderText().removeprefix("Search in ")
        window._title_holder.hide()
        window._title.setText(f"{scope.upper()}<span style='color:{tertiary()}'>_</span>")
        window._subtitle.setText("\u200a\u200a".join("ARCHIVE / LOCAL FOLDERS"))

    def remove(self) -> None:
        window = self._window
        window._title.setText("Settings" if window._settings_mode else window._title.text())
        window._subtitle.setVisible(not window._settings_mode)
        window._top_bar.title_pill.setStyleSheet("")
        window._top_bar._controls.setStyleSheet("")
        self._texts.removeWidget(window._subtitle)
        self._texts.addWidget(window._subtitle)
        window._title_holder.show()
