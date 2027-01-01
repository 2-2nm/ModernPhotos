"""The tabbed look of the Settings page (Cyberpunk): tabs across the top, numbered rows, button groups.

SettingsPage still owns every card and control. This view borrows the category sections, puts button groups
in place of the dropdowns, switches and the opacity slider, and gives everything back in remove().
"""

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

from ... import __version__
from ...services import updater
from .. import skins
from ..common.motion import SmoothScrollArea, decelerate, make_animation
from ..skins.cyberpunk.chamfer import Chamfer
from ..skins.cyberpunk.palette import BG, DIM, PANEL, RAISED, TEXT, primary, secondary
from .preview import LivePreview
from .segmented import Segmented

PREVIEW_BELOW = 900  # px of page width under which the preview is left out
READING_WIDTH = 760  # px: widest rows on a tab without the preview, so lines stay short enough to read
READING_FONT = "Inter"  # for running text; titles, tabs and buttons keep the skin's own font
FADE_DURATION = 220  # ms: the new tab fades in
DESCRIPTION_MIN = 300  # px the description keeps beside long button labels
CODE_WIDTH = 42  # with the row spacing this lines the titles up with the indented detail rows
LABELS = {"Windows default": "System", "Mica (wallpaper)": "Mica", "Zoom in or out": "Zoom",
          "View next or previous items": "Next / previous", "Zoom to fit in window": "Fit window",
          "View at actual size": "Actual size", "When pointing at it": "On hover"}


def _style() -> str:
    accent, second = primary(), secondary()
    return f"""
QWidget#SettingsBody, QWidget#TabbedBody, QScrollArea#TabbedScroll {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 6px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #2a2e42; border-radius: 0; min-height: 40px; }}
QScrollBar::handle:vertical:hover {{ background: {accent}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical, QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {{ height: 0; background: none; border: none; }}
QFrame#TabLine {{ background: {accent}; border: none; }}
QFrame#SettingCard, QFrame#SettingCard:hover {{ background: transparent; border: none;
    border-bottom: 1px solid #2a2e42; border-radius: 0; }}
QLabel#RowCode {{ color: {second}; font-size: 15px; font-weight: 700; }}
QLabel#CardTitle {{ font-size: 13.5pt; font-weight: 700; }}
QLabel#CardDesc {{ font-family: "{READING_FONT}"; font-size: 11pt; font-weight: 400; }}
QLabel#CardState, QLabel#CardValue {{ font-family: "{READING_FONT}"; font-size: 11pt; font-weight: 400; }}
QLabel#SectionTitle {{ color: {second}; font-size: 11.5pt; font-weight: 700; }}
QLabel#VersionLine {{ color: {DIM}; font-size: 13px; }}
QPushButton {{ background: {RAISED}; color: {TEXT}; border: none; border-radius: 0; padding: 0 18px;
    min-height: 36px; font-size: 11.5pt; font-weight: 600; }}
QPushButton:hover {{ background: #272b3d; }}
QPushButton:pressed {{ background: {PANEL}; }}
QPushButton:disabled {{ background: {PANEL}; color: #565b70; }}
QPushButton#Seg {{ padding: 0; min-height: 0; font-weight: 500; }}
QPushButton#Seg:checked {{ background: {accent}; color: {BG}; font-weight: 700; }}
QPushButton#Seg:disabled {{ background: {PANEL}; color: #565b70; }}
QPushButton#Seg:checked:disabled {{ background: #2e3244; color: {DIM}; }}
QSlider#SettingSlider::groove:horizontal {{ height: 4px; border-radius: 0; background: #2a2e42; }}
QSlider#SettingSlider::sub-page:horizontal {{ background: {accent}; border-radius: 0; }}
QSlider#SettingSlider::handle:horizontal, QSlider#SettingSlider::handle:horizontal:hover {{
    width: 10px; height: 18px; margin: -7px 0; border-radius: 0; background: {accent}; }}
"""


def _head_layout(card: QFrame) -> QHBoxLayout | None:
    """The row of a card that holds its icon, title and control."""
    layout = card.layout()
    if isinstance(layout, QVBoxLayout) and layout.count():
        head = layout.itemAt(0).widget()
        layout = head.layout() if head is not None else None
    return layout if isinstance(layout, QHBoxLayout) else None


def _is_icon(widget) -> bool:
    if widget is None:
        return False
    if type(widget).__name__ == "Glyph":
        return True
    return isinstance(widget, QLabel) and not widget.text()  # the logo of the About card


class TabbedSettings(QObject):
    def __init__(self, page, categories: list[tuple[str, str]], sections: dict[str, QWidget]):
        super().__init__(page)
        self._page = page
        self._sections = sections
        self._current = categories[0][0]
        self._undo: list = []  # called in reverse by remove()
        self._groups: list[tuple[Segmented, QWidget, QHBoxLayout]] = []
        self._codes: dict[str, list[tuple[QFrame, QLabel]]] = {}
        self._pending = False
        self._column_cap = 16777215

        self.widget = QWidget(page)
        self.widget.setObjectName("TabbedBody")
        outer = QVBoxLayout(self.widget)
        outer.setContentsMargins(24, 0, 24, 12)
        outer.setSpacing(0)
        self.tabs = Segmented(height=44, align_right=False)
        self.tabs.chosen.connect(self.show_category)
        self._categories = [(label, key) for key, label in categories]
        outer.addWidget(self.tabs)
        line = QFrame()
        line.setObjectName("TabLine")
        line.setFixedHeight(3)
        outer.addWidget(line)
        outer.addSpacing(12)

        middle = QHBoxLayout()
        middle.setSpacing(28)
        self._scroll = SmoothScrollArea()
        self._scroll.setObjectName("TabbedScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.viewport().setAutoFillBackground(False)
        body = QWidget()
        body.setObjectName("TabbedBody")
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 8, 24)
        for key, _label in categories:
            column.addWidget(sections[key])
        column.addStretch(1)
        self._scroll.setWidget(body)
        body.setAutoFillBackground(False)
        middle.addStretch(1)  # the rows and the preview stay together, centred
        middle.addWidget(self._scroll, 1000)
        self.preview = LivePreview()
        middle.addWidget(self.preview, 0, Qt.AlignmentFlag.AlignTop)
        middle.addStretch(1)
        outer.addLayout(middle, 1)
        version = QLabel(f"MODERN PHOTOS {updater.display_version(__version__)}")
        version.setObjectName("VersionLine")
        outer.addWidget(version)

        self._faded: list[QGraphicsOpacityEffect] = []
        for target in (self._scroll, self.preview):
            effect = QGraphicsOpacityEffect(target)
            effect.setEnabled(False)  # only while fading: an effect slows down every repaint
            target.setGraphicsEffect(effect)
            self._faded.append(effect)
        self._fade = make_animation(self, FADE_DURATION, decelerate(), 0.0, 1.0)
        self._fade.valueChanged.connect(self._on_fade)
        self._fade.finished.connect(self._end_fade)

        for key, _label in categories:
            self._adopt(key, sections[key])
        self.restyle()
        self.show_category(self._current)
        page.installEventFilter(self)
        self.widget.setGeometry(page.rect())
        self.widget.show()
        self._layout()

    # building

    def _adopt(self, key: str, section: QWidget) -> None:
        heading = section.findChild(QLabel, "SettingsPageTitle")
        if heading is not None:
            heading.hide()  # the tab is the heading
            self._undo.append(heading.show)
        self._codes[key] = []
        column = section.findChild(QWidget, "SettingsBody", Qt.FindChildOption.FindDirectChildrenOnly)
        if column is not None:
            self._column_cap = column.maximumWidth()  # the page caps and centres the rows
        cards = section.findChildren(QFrame, "SettingCard")
        for card in cards:
            self._number(key, card)
            self._align_details(card)
        for button in section.findChildren(QPushButton):
            if button.objectName() == "Dropdown":
                self._replace_dropdown(button)
            else:
                chamfer = Chamfer([button])
                self._undo.append(chamfer.remove)
        for card in cards:
            for control in card.findChildren(QWidget):
                name = type(control).__name__
                if name == "SwitchRow":
                    self._replace_switch(control)
                elif name == "_OpacityControl":
                    self._replace_opacity(control)

    def _align_details(self, card: QFrame) -> None:
        for row in card.findChildren(QWidget):
            layout = row.layout()
            if layout is None:
                continue
            was = layout.contentsMargins()
            if was.left() < CODE_WIDTH or was.right() == 0:
                continue
            layout.setContentsMargins(CODE_WIDTH + 16, was.top(), 0, was.bottom())
            self._undo.append(lambda layout=layout, was=was: layout.setContentsMargins(was))

    def _number(self, key: str, card: QFrame) -> None:
        row = _head_layout(card)
        if row is None:
            return
        first = row.itemAt(0).widget()
        if _is_icon(first):
            first.hide()
            self._undo.append(first.show)
        margins = row.contentsMargins()
        spacing = row.spacing()
        code = QLabel()
        code.setObjectName("RowCode")
        code.setFixedWidth(CODE_WIDTH)
        row.insertWidget(0, code)
        row.setSpacing(16)
        inset = card.layout().contentsMargins()
        row.setContentsMargins(0, 14, 0, 14)
        texts = next((row.itemAt(i).layout() for i in range(row.count()) if isinstance(row.itemAt(i).layout(), QVBoxLayout)), None)
        if texts is not None:  # beside buttons on two rows, title and description stay together
            row.setAlignment(texts, Qt.AlignmentFlag.AlignVCenter)
            self._undo.append(lambda row=row, texts=texts: row.setAlignment(texts, Qt.AlignmentFlag(0)))
        if isinstance(card.layout(), QVBoxLayout) and (inset.left() or inset.right()):  # a FAQ card pads itself
            card.layout().setContentsMargins(0, inset.top(), 0, inset.bottom())
            self._undo.append(lambda layout=card.layout(), was=inset: layout.setContentsMargins(was))

        def restore(row=row, code=code, margins=margins, spacing=spacing) -> None:
            row.removeWidget(code)
            code.setParent(None)
            code.deleteLater()
            row.setContentsMargins(margins)
            row.setSpacing(spacing)

        self._undo.append(restore)
        card.installEventFilter(self)
        self._undo.append(lambda card=card: card.removeEventFilter(self))
        self._codes[key].append((card, code))

    def _stand_in(self, control: QWidget) -> Segmented | None:
        """Put an empty button group where `control` is and hide the control."""
        parent = control.parentWidget()
        layout = next((found for found in [parent.layout(), *parent.layout().findChildren(QHBoxLayout)]
                       if found.indexOf(control) >= 0), None)
        if layout is None:
            return None
        group = Segmented()
        layout.insertWidget(layout.indexOf(control), group, 0, Qt.AlignmentFlag.AlignVCenter)
        control.hide()
        self._groups.append((group, parent, layout))

        for label in self._descriptions(parent):
            self._undo.append(lambda label=label: label.setMinimumHeight(0))

        def restore(group=group, layout=layout, control=control) -> None:
            layout.removeWidget(group)
            group.hide()
            group.deleteLater()
            control.show()

        self._undo.append(restore)
        return group

    def _replace_dropdown(self, dropdown) -> None:
        group = self._stand_in(dropdown)
        if group is None:
            return
        background = dropdown is self._page.background_card.dropdown

        def sync() -> None:
            options, value, disabled = dropdown.choices()
            if background:  # behind the rail there is only the picture: Off or On
                options = [({"none": "Off", "picture": "On"}[key], key) for _label, key in options]
            if not dropdown.isEnabled():
                disabled = {key for _label, key in options}
            group.set_items([(LABELS.get(label, label), key) for label, key in options], value, disabled)
            self._schedule()

        def choose(key: str) -> None:
            dropdown.choose(key)
            self.settle(dropdown)  # rows may have appeared or gone: lay out before the next paint

        group.chosen.connect(choose)
        dropdown.refreshed.connect(sync)
        self._undo.append(lambda: dropdown.refreshed.disconnect(sync))
        group.sync = sync
        sync()

    def _replace_switch(self, row) -> None:
        group = self._stand_in(row)
        if group is None:
            return

        def sync(*_args) -> None:
            group.set_items([("Off", "off"), ("On", "on")], "on" if row.switch.isChecked() else "off")

        group.chosen.connect(lambda key: row.switch.setChecked(key == "on"))
        row.switch.toggled.connect(sync)
        self._undo.append(lambda: row.switch.toggled.disconnect(sync))
        group.sync = sync
        sync()

    def _replace_opacity(self, control) -> None:
        presets = skins.current().opacity_presets
        group = self._stand_in(control) if presets else None
        if group is None:
            return

        def sync(*_args) -> None:
            group.set_items([(f"{value}%", str(value)) for value in presets], str(control.slider.value()))

        group.chosen.connect(lambda key: control.slider.setValue(int(key)))
        control.slider.valueChanged.connect(sync)
        self._undo.append(lambda: control.slider.valueChanged.disconnect(sync))
        group.sync = sync
        sync()

    @staticmethod
    def _descriptions(parent: QWidget) -> list[QLabel]:
        labels = parent.findChildren(QLabel, "CardDesc", Qt.FindChildOption.FindDirectChildrenOnly)
        return [label for label in labels if label.wordWrap()]

    # showing

    def current(self) -> str:
        return self._current

    def show_category(self, key: str) -> None:
        if key not in self._sections:
            return
        changed = key != self._current
        self._current = key
        for name, section in self._sections.items():
            section.setVisible(name == key)
        self.tabs.set_items(self._categories, key)
        if changed:
            self._scroll.verticalScrollBar().setValue(0)
        self._layout()
        if changed and self.widget.isVisible():
            self._fade.stop()
            self._on_fade(0.0)
            for effect in self._faded:
                effect.setEnabled(True)
            self._fade.start()

    def _on_fade(self, value) -> None:
        for effect in self._faded:
            effect.setOpacity(float(value))

    def _end_fade(self) -> None:
        for effect in self._faded:
            effect.setEnabled(False)

    def restyle(self) -> None:
        """The skin's colors or the state of a setting changed."""
        self.widget.setStyleSheet(_style())
        for group, _parent, _layout in self._groups:
            sync = getattr(group, "sync", None)
            if sync is not None:
                sync()
        self.tabs.set_items(self._categories, self._current)
        self.preview.schedule()
        self._schedule()

    def _schedule(self) -> None:
        if not self._pending:
            self._pending = True
            QTimer.singleShot(0, self, self._layout)

    def settle(self, changed: QWidget | None = None) -> None:
        """Finish the pending layout work now; otherwise one frame is painted half-arranged (a flicker).

        `changed` is a widget whose height just changed: the cached sizes above it are dropped."""
        body = self._scroll.widget()
        while changed is not None and changed is not body:
            changed.updateGeometry()
            changed = changed.parentWidget()
            if changed is not None and changed.layout() is not None:
                changed.layout().invalidate()
        for _pass in range(2):  # the second pass handles what the first one asked for
            QApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
            self._layout()
            self._fit_body(body)

    def _fit_body(self, body: QWidget) -> None:
        """Give the column its new height at once instead of on the scroll area's next turn."""
        layout = body.layout()
        layout.invalidate()
        width = body.width()
        needed = layout.totalHeightForWidth(width) if layout.hasHeightForWidth() else layout.totalSizeHint().height()
        body.resize(width, max(self._scroll.viewport().height(), needed))
        layout.activate()

    def _layout(self) -> None:
        self._pending = False
        width = self.widget.width()
        personal = self._current == "personalization"
        self.preview.setVisible(width >= PREVIEW_BELOW and personal)
        cap = self._column_cap if personal else min(self._column_cap, READING_WIDTH)
        self.tabs.fit(max(200, width - 48))
        rows = width - 48 - (self.preview.width() + 28 if not self.preview.isHidden() else 0)
        card_width = min(rows - 24, cap)  # 24: the margins beside the column and the scroll bar
        # no wider than the rows, so no empty space is left between them and the preview
        self._scroll.setMaximumWidth(min(16777215, cap + 24))
        text_and_buttons = card_width - CODE_WIDTH - 32
        for group, parent, _layout in self._groups:
            group.fit(max(180, text_and_buttons - DESCRIPTION_MIN))
            for label in self._descriptions(parent):
                # a wrapped description beside the buttons needs its full height, or its lines are cut off
                label.setMinimumHeight(0)
                label.setMinimumHeight(label.heightForWidth(max(DESCRIPTION_MIN, text_and_buttons - group.width())))
        for index, (key, codes) in enumerate(self._codes.items()):
            number = 0
            for card, code in codes:
                if not card.isHidden():
                    number += 1
                    code.setText(f"{chr(ord('A') + index)}{number}")

    def eventFilter(self, watched, event) -> bool:
        if watched is self._page:
            if event.type() == QEvent.Type.Resize:
                self.widget.setGeometry(self._page.rect())
                self._layout()
                if self.widget.layout() is not None:
                    self.widget.layout().activate()
        elif event.type() in (QEvent.Type.ShowToParent, QEvent.Type.HideToParent):
            self._schedule()
        return False

    def remove(self) -> None:
        """Hand every section and control back as it was; the page puts the sections into its own column."""
        self._page.removeEventFilter(self)
        for undo in reversed(self._undo):
            undo()
        self._undo = []
        self._groups = []
        for section in self._sections.values():
            # Never setParent(None) here: a shown widget without a parent is a window of its own.
            section.setParent(self._page)
        self.widget.hide()
        self.widget.setParent(None)
        self.widget.deleteLater()
        self.setParent(None)
        self.deleteLater()