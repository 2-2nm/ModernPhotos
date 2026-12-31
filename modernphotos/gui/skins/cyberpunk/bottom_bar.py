from datetime import datetime

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QAbstractButton, QFrame, QHBoxLayout, QLabel, QPushButton, QToolButton,
                               QVBoxLayout, QWidget)

from . import detail
from .actions import SelectionActions
from .chamfer import Chamfer
from .palette import primary
from .style import bar_style, edit_style


BUTTON_HEIGHT = 34
BAR_HEIGHT = 44
NAME_WIDTH = 220


class BottomBar(QObject):
    def __init__(self, window) -> None:
        super().__init__()
        self._window = window
        self._pill = window._toolbar_pill
        self._holder = QWidget()
        rows = QVBoxLayout(self._holder)
        rows.setContentsMargins(16, 4, 16, 16)
        rows.setSpacing(6)
        rows.addWidget(self._pill, 0, Qt.AlignmentFlag.AlignHCenter)
        self._second = QFrame()
        self._second.setObjectName("Pill")
        self._second.setFixedHeight(BAR_HEIGHT)
        self._second.setStyleSheet(bar_style())
        second = QHBoxLayout(self._second)
        second.setContentsMargins(5, 0, 5, 0)
        second.setSpacing(2)
        rows.addWidget(self._second, 0, Qt.AlignmentFlag.AlignHCenter)
        self._second.hide()
        self._height = self._pill.height()
        self._pill.setFixedHeight(BAR_HEIGHT)
        window._column_layout.addWidget(self._holder)
        self._summary = QLabel()
        self._summary.setObjectName("CyberSummary")
        self._summary.hide()
        self._pill.layout().insertWidget(0, self._summary)
        self._thumb = QLabel()
        self._thumb.hide()
        self._pill.layout().insertWidget(0, self._thumb)
        self._edit = QPushButton("Edit")
        self._edit.setStyleSheet(edit_style())
        self._edit.clicked.connect(self._edit_selected)
        self._edit.hide()
        self._pill.layout().insertWidget(2, self._edit)
        self._actions = SelectionActions(window)
        self._order = self._reorder()
        self._pill.setStyleSheet(bar_style())
        self._saved = []
        for button in self._pill.findChildren(QAbstractButton):
            if button not in (self._edit, self._actions.select_all, self._actions.favourite):
                self._show_as_text(button)
        buttons = self._pill.findChildren(QAbstractButton)
        self._heights = [(button, button.minimumHeight(), button.maximumHeight()) for button in buttons]
        for button in buttons:
            button.setFixedHeight(BUTTON_HEIGHT)
        self._chamfer = Chamfer(buttons)
        layout = self._pill.layout()
        layout.insertStretch(0)
        leading = layout.itemAt(0)
        middle = layout.indexOf(self._summary) + 1
        layout.insertStretch(middle)
        layout.addStretch(1)
        self._stretches = [leading, layout.itemAt(middle), layout.itemAt(layout.count() - 1)]
        self._view_widgets = self._widgets_after_divider()
        self._home = [layout.itemAt(index).widget() for index in range(layout.count())]
        self._moved = []
        self._holder.installEventFilter(self)

    def eventFilter(self, watched, event) -> bool:
        if event.type() == QEvent.Type.Resize:
            self._fit()
        return False

    def _fit(self) -> None:
        first, second = self._pill.layout(), self._second.layout()
        for widget in sorted(self._moved, key=self._home.index):
            second.removeWidget(widget)
            first.insertWidget(self._home.index(widget), widget)
            widget.setVisible(True)
        self._moved = []
        self._actions.refresh()
        self._second.hide()
        if not self._window._view.is_selecting():
            return
        available = self._holder.width() - 32
        extras = [self._edit, self._actions.select_all, self._actions.favourite]
        for group in (self._view_widgets, extras):
            first.activate()
            if first.sizeHint().width() <= available:
                return
            for widget in group:
                if widget.isHidden():
                    continue
                first.removeWidget(widget)
                second.addWidget(widget)
                self._moved.append(widget)
                widget.setVisible(widget.objectName() != "PillDivider")
            self._second.show()

    def _reorder(self) -> list:
        layout = self._pill.layout()
        original = [layout.itemAt(index).widget() for index in range(layout.count())]
        window = self._window
        wanted = [window._cancel_button, window._delete_button, window._copy_button, window._move_copy_button,
                  window._album_button, window._album_remove_button, self._edit, self._actions.select_all,
                  self._actions.favourite]
        anchor = layout.indexOf(self._summary) + 1
        for widget in wanted:
            layout.removeWidget(widget)
            layout.insertWidget(anchor, widget)
            anchor += 1
        return original

    def _widgets_after_divider(self) -> list:
        layout = self._pill.layout()
        widgets = [layout.itemAt(index).widget() for index in range(layout.count())]
        widgets = [widget for widget in widgets if widget is not None]
        names = [widget.objectName() for widget in widgets]
        return widgets[names.index("PillDivider"):] if "PillDivider" in names else []

    def _show_as_text(self, button) -> None:
        style = button.toolButtonStyle() if isinstance(button, QToolButton) else None
        self._saved.append((button, button.text(), button.icon(), style))
        button.setText(button.text().strip() or button.toolTip().split(" (")[0])
        button.setIcon(QIcon())
        if style is not None:
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)

    def refresh(self) -> None:
        self._actions.refresh()
        view = self._window._view
        selecting = view.is_selecting()
        self._summary.setVisible(selecting)
        items = [self._window._model.item_at(row) for row in view.selected_rows()]
        single = items[0] if len(items) == 1 else None
        picture = detail.thumbnail(self._window._model.pixmap_for(single)) if single else None
        self._thumb.setVisible(picture is not None and not picture.isNull())
        if picture is not None:
            self._thumb.setPixmap(picture)
        self._edit.setVisible(single is not None and not single.is_video and not single.is_npi)
        self._summary.setText(detail.summary(single, self._summary.fontMetrics(), NAME_WIDTH) if single else self._describe(items))
        self._summary.setMinimumWidth(self._summary.sizeHint().width())
        self._fit()

    @staticmethod
    def _describe(items: list) -> str:
        detail = ""
        if items:
            size = sum(item.size for item in items) / 1048576
            days = sorted(datetime.fromtimestamp(item.sort_time) for item in items)
            first, last = days[0].strftime("%d %b"), days[-1].strftime("%d %b %Y")
            span = last if days[0].date() == days[-1].date() else f"{first} – {last}"
            kinds = ", ".join(sorted({"NPI" if item.is_npi else item.format_label for item in items}))
            detail = f"{size:.1f} MB · {span} · {kinds}"
        return (f"<table cellspacing='0'><tr><td rowspan='2' valign='middle' style='font-size:34px;color:{primary()};"
                f"padding-right:10px'>{len(items):02d}</td><td style='font-size:15px'>items selected</td></tr>"
                f"<tr><td style='font-size:11px;color:#9a9fb5'>{detail}</td></tr></table>")

    def _edit_selected(self) -> None:
        rows = self._window._view.selected_rows()
        if len(rows) == 1:
            self._window._edit_items([self._window._model.item_at(rows[0])])

    def remove(self) -> None:
        self._chamfer.remove()
        self._holder.removeEventFilter(self)
        layout = self._pill.layout()
        for widget in sorted(self._moved, key=self._home.index):
            self._second.layout().removeWidget(widget)
            layout.insertWidget(self._home.index(widget), widget)
        self._moved = []
        for item in self._stretches:
            layout.removeItem(item)
        self._pill.setFixedHeight(self._height)
        for button, low, high in self._heights:
            button.setMinimumHeight(low)
            button.setMaximumHeight(high)
        for index, widget in enumerate(self._order):
            if widget is not None:
                self._pill.layout().removeWidget(widget)
                self._pill.layout().insertWidget(index, widget)
        self._actions.remove()
        for button, text, icon, style in self._saved:
            button.setText(text)
            button.setIcon(icon)
            if style is not None:
                button.setToolButtonStyle(style)
        for widget in self._view_widgets:
            widget.show()
        self._pill.setStyleSheet("")
        for widget in (self._thumb, self._edit):
            widget.setParent(None)
            widget.deleteLater()
        self._summary.setParent(None)
        self._summary.deleteLater()
        self._window._column_layout.removeWidget(self._holder)
        self._pill.setParent(self._window._top_bar)
        self._holder.deleteLater()
