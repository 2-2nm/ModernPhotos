from PySide6.QtWidgets import QPushButton

from .style import delete_style


class SelectionActions:
    def __init__(self, window) -> None:
        self._window = window
        layout = window._toolbar_pill.layout()
        self.select_all = QPushButton("Select all")
        self.select_all.clicked.connect(window._view.select_all)
        layout.insertWidget(layout.indexOf(window._cancel_button), self.select_all)
        self.favourite = QPushButton("Favourite")
        self.favourite.clicked.connect(self._toggle_favourite)
        layout.insertWidget(layout.indexOf(window._delete_button), self.favourite)
        window._delete_button.setStyleSheet(delete_style())

    def _selected(self) -> list:
        return [self._window._model.item_at(row) for row in self._window._view.selected_rows()]

    def _toggle_favourite(self) -> None:
        items = self._selected()
        model = self._window._model
        pending = [item for item in items if not model.is_favorite(item)]
        for item in pending or items:
            self._window._toggle_favorite_item(item)
        self.refresh()

    def refresh(self) -> None:
        selecting = self._window._view.is_selecting()
        items = self._selected()
        self.select_all.setVisible(selecting)
        self.favourite.setVisible(selecting)
        self.favourite.setEnabled(bool(items))
        marked = bool(items) and all(self._window._model.is_favorite(item) for item in items)
        self.favourite.setText("Unfavourite" if marked else "Favourite")

    def remove(self) -> None:
        self._window._delete_button.setStyleSheet("")
        for button in (self.select_all, self.favourite):
            button.setParent(None)
            button.deleteLater()
