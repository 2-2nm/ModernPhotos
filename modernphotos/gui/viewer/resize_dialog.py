"""The viewer's "Resize image" dialog, after Windows Photos: size in pixels or percent, quality, file type, and
the size the new file will have. Save asks where to put the copy; the original is never touched."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QPoint, QPointF, QRectF, QRunnable, QThreadPool, QTimer, QVariantAnimation, Qt, Signal
from PySide6.QtGui import QColor, QIntValidator, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QRadioButton,
                               QLabel, QSlider, QVBoxLayout, QWidget)

from ...services import resize as rz
from ..common.dialogs import FloatDialog, button_row, dialog_label, make_button, make_input, warn
from ..common.icons import icon
from ..theme import theme


def human_size(count: int) -> str:
    return f"{count / 1024:,.1f} KB" if count < 1024 * 1024 else f"{count / 1024 / 1024:,.2f} MB"


class _Radio(QRadioButton):
    """A round choice that stays readable on the dark card (the stock indicator is drawn in a near-black)."""

    def sizeHint(self):
        size = super().sizeHint()
        size.setWidth(26 + self.fontMetrics().horizontalAdvance(self.text()))
        return size

    def paintEvent(self, event) -> None:
        p = theme.palette()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        middle = self.height() / 2
        painter.setPen(QPen(QColor(p.text if self.isChecked() else p.text_muted), 1.6))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(9, middle), 7.5, 7.5)
        if self.isChecked():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(p.text))
            painter.drawEllipse(QPointF(9, middle), 3.8, 3.8)
        painter.setPen(QColor(p.text))
        painter.drawText(QRectF(26, 0, self.width() - 26, self.height()), Qt.AlignmentFlag.AlignVCenter, self.text())


class _TypeList(QFrame):
    """The file type list, after Windows Photos: it opens over the select box, the chosen row marked with a bar."""

    chosen = Signal(str)
    ROW = 34
    PAD = 4

    def __init__(self, options: list[tuple[str, str]], value: str, width: int, parent: QWidget):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self._options, self._value, self._hover = options, value, -1
        self.setFixedSize(width, len(options) * self.ROW + 2 * self.PAD)

    def index(self) -> int:
        return next((i for i, (_label, key) in enumerate(self._options) if key == self._value), 0)

    def _row_at(self, y: float) -> int:
        row = int((y - self.PAD) // self.ROW)
        return row if 0 <= row < len(self._options) else -1

    def mouseMoveEvent(self, event) -> None:
        self._hover = self._row_at(event.position().y())
        self.update()

    def leaveEvent(self, event) -> None:
        self._hover = -1
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        row = self._row_at(event.position().y())
        if row >= 0:
            self.chosen.emit(self._options[row][1])
        self.close()

    def paintEvent(self, event) -> None:
        p = theme.palette()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(p.stroke), 1))
        painter.setBrush(QColor(p.control))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
        font = self.font()
        font.setPixelSize(14)
        painter.setFont(font)
        for i, (label, key) in enumerate(self._options):
            row = QRectF(self.PAD, self.PAD + i * self.ROW, self.width() - 2 * self.PAD, self.ROW)
            chosen = key == self._value
            if chosen or i == self._hover:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(p.control_hover if not chosen else p.control_pressed))
                painter.drawRoundedRect(row, 5, 5)
            if chosen:
                painter.setBrush(QColor(p.text))
                painter.drawRoundedRect(QRectF(row.left() + 3, row.center().y() - 8, 3, 16), 1.5, 1.5)
            painter.setPen(QColor(p.text))
            painter.drawText(row.adjusted(14, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, label)


def make_type_box(value: str):
    from ..settings.page import Dropdown  # the app's own select box (imported late: the settings page is large)

    class TypeBox(Dropdown):
        def _refresh_text(self) -> None:
            self.setText(next((label for label, key in self._options if key == self._value), ""))

        def _open(self) -> None:
            popup = _TypeList(self._options, self._value, self.width(), self)
            popup.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            popup.chosen.connect(self._choose)
            middle = self.height() / 2 - (popup.PAD + popup.index() * popup.ROW + popup.ROW / 2)
            popup.move(self.mapToGlobal(QPoint(0, round(middle))))
            popup.show()

    box = TypeBox([(label, key) for label, key in rz.FORMATS], value)
    box.setMinimumWidth(120)
    return box


class _Scrim(QWidget):
    """Dims the window behind the dialog, like Windows Photos does."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setGeometry(parent.rect())
        self._alpha = 0
        self._fade = QVariantAnimation(self, duration=160, startValue=0, endValue=120)
        self._fade.valueChanged.connect(self._set)

    def _set(self, value) -> None:
        self._alpha = int(value)
        self.update()

    def start(self) -> None:
        self.show()
        self.raise_()
        self._fade.start()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, self._alpha))


class _Done(QObject):
    ready = Signal(int, int)  # job number, bytes


class _Estimate(QRunnable):
    def __init__(self, number: int, latest, image, size, fmt: str, quality: int, done: _Done):
        super().__init__()
        self._args, self._latest, self._done = (number, image, size, fmt, quality), latest, done

    def run(self) -> None:
        number, image, size, fmt, quality = self._args
        if number != self._latest():  # asked again meanwhile: nobody waits for this one
            return
        try:
            count = len(rz.encode(rz.resized(image, size), fmt, quality))
        except Exception:
            count = -1
        try:
            self._done.ready.emit(number, count)
        except RuntimeError:  # the dialog closed while this ran
            pass


class ResizeDialog(FloatDialog):
    def __init__(self, path: Path, parent=None):
        super().__init__("Resize", parent, width=440)
        self._path = Path(path)
        self._image = rz.load(self._path)
        self._source = self._image.size
        self._mode, self._busy = "px", False
        self._job, self._jpg_quality = 0, 80
        self._pool, self._done = QThreadPool.globalInstance(), _Done(self)
        self._done.ready.connect(self._estimated)
        self._timer = QTimer(self, singleShot=True, interval=250)
        self._timer.timeout.connect(self._start_estimate)

        modes = QHBoxLayout()
        modes.setSpacing(36)
        self._group = QButtonGroup(self)
        for key, text in (("px", "Pixels"), ("pct", "Percentage")):
            radio = _Radio(text)
            radio.setChecked(key == "px")
            radio.toggled.connect(lambda on, k=key: on and self._set_mode(k))
            self._group.addButton(radio)
            modes.addWidget(radio)
        modes.addStretch(1)
        self.body.addLayout(modes)

        self._width_label, self._height_label = dialog_label("Width (px)", "text"), dialog_label("Height (px)", "text")
        self._width, self._height = make_input(), make_input()
        for edit in (self._width, self._height):
            edit.setValidator(QIntValidator(1, 99999, edit))
        self._width.textEdited.connect(lambda _t: self._typed("w"))
        self._height.textEdited.connect(lambda _t: self._typed("h"))
        self._link = QLabel()  # width and height always keep the photo's shape, so this only says so
        self._link.setFixedSize(30, 30)
        self._link.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._link.setPixmap(icon("link", None, 16).pixmap(16, 16))
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.addWidget(self._width_label, 0, 0)
        grid.addWidget(self._height_label, 0, 2)
        grid.addWidget(self._width, 1, 0)
        grid.addWidget(self._link, 1, 1)
        grid.addWidget(self._height, 1, 2)
        self.body.addLayout(grid)

        self._quality_label = dialog_label("", "text")
        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setObjectName("SettingSlider")
        self._slider.setRange(1, 100)
        self._slider.valueChanged.connect(self._quality_changed)
        self._type = make_type_box("jpg")
        self._type.value_changed.connect(lambda _k: self._type_changed())
        options = QGridLayout()
        options.setHorizontalSpacing(24)
        options.setVerticalSpacing(6)
        options.setColumnStretch(0, 1)
        options.addWidget(self._quality_label, 0, 0)
        options.addWidget(dialog_label("File type", "text"), 0, 1)
        options.addWidget(self._slider, 1, 0, Qt.AlignmentFlag.AlignVCenter)
        options.addWidget(self._type, 1, 1)
        self.body.addLayout(options)

        line = QFrame()
        line.setFixedHeight(1)
        line.setObjectName("DialogDivider")
        self.body.addWidget(line)
        self._current, self._new = dialog_label("", "text"), dialog_label("", "text")
        info = QGridLayout()
        info.setHorizontalSpacing(14)
        info.addWidget(dialog_label("Current:", "text"), 0, 0)
        info.addWidget(self._current, 0, 1)
        info.addWidget(dialog_label("New:", "text"), 1, 0)
        info.addWidget(self._new, 1, 1)
        self.body.addLayout(info)

        self._save = make_button("Save", "primary")
        cancel = make_button("Cancel", "secondary")
        self._save.clicked.connect(self._save_as)
        cancel.clicked.connect(self.reject)
        self.body.addLayout(button_row(self._save, cancel))

        self._busy = True
        self._width.setText(str(self._source[0]))
        self._height.setText(str(self._source[1]))
        self._busy = False
        try:
            current = self._path.stat().st_size
        except OSError:
            current = 0
        self._current.setText(f"{self._source[0]} x {self._source[1]} pixels   {human_size(current)}   "
                              f"{rz.format_of(self._path.suffix).upper()}")
        self._type_changed()
        self.finish()

    # // the fields
    def _size(self) -> tuple[int, int]:
        try:
            return rz.target_size(self._source, self._mode, int(self._width.text()), int(self._height.text()))
        except ValueError:
            return 0, 0

    def _set_mode(self, mode: str) -> None:
        if mode == self._mode:
            return
        size = self._size()
        self._mode = mode
        self._busy = True
        if mode == "pct":
            self._width.setText(str(round(size[0] / self._source[0] * 100)))
            self._height.setText(str(round(size[1] / self._source[1] * 100)))
        else:
            self._width.setText(str(size[0]))
            self._height.setText(str(size[1]))
        self._busy = False
        unit = "(%)" if mode == "pct" else "(px)"
        self._width_label.setText(f"Width {unit}")
        self._height_label.setText(f"Height {unit}")
        self._changed()

    def _typed(self, side: str) -> None:
        if not self._busy:
            source, other = (self._width, self._height) if side == "w" else (self._height, self._width)
            try:
                value = int(source.text())
            except ValueError:
                value = 0
            if value:
                if self._mode == "pct":
                    shown = value
                else:
                    ratio = self._source[1] / self._source[0] if side == "w" else self._source[0] / self._source[1]
                    shown = max(1, round(value * ratio))
                self._busy = True
                other.setText(str(shown))
                self._busy = False
        self._changed()

    # // quality and type
    def _type_changed(self) -> None:
        lossy = self._type.value() == "jpg"
        self._slider.blockSignals(True)
        self._slider.setEnabled(lossy)
        self._slider.setValue(self._jpg_quality if lossy else 100)
        self._slider.blockSignals(False)
        self._quality_changed(self._slider.value(), remember=False)
        self._changed()

    def _quality_changed(self, value: int, remember: bool = True) -> None:
        if remember and self._type.value() == "jpg":
            self._jpg_quality = value
        self._quality_label.setText(f"Quality: {value}% ({rz.quality_label(value)})")
        if remember:
            self._changed()

    # // the estimate
    def _changed(self) -> None:
        size = self._size()
        ok = rz.is_valid(size)
        self._save.setEnabled(ok)
        self._new.setText(f"{size[0]} x {size[1]} pixels   ...   {self._type.value().upper()}" if ok else "-")
        if ok:
            self._timer.start()

    def _start_estimate(self) -> None:
        size = self._size()
        if rz.is_valid(size):
            self._job += 1
            self._pool.start(_Estimate(self._job, lambda: self._job, self._image, size, self._type.value(), self._slider.value(), self._done))

    def _estimated(self, number: int, count: int) -> None:
        if number == self._job and count >= 0:
            size = self._size()
            self._new.setText(f"{size[0]} x {size[1]} pixels   {human_size(count)}   {self._type.value().upper()}")

    # // saving
    def _save_as(self) -> None:
        size, fmt = self._size(), self._type.value()
        suggestion = self._path.with_name(f"{self._path.stem} (resized).{fmt}")
        name, _filter = QFileDialog.getSaveFileName(self, "Save resized image", str(suggestion), f"{fmt.upper()} (*.{fmt})")
        if not name:
            return
        target = Path(name)
        if target.suffix.lower() != f".{fmt}":
            target = target.with_name(target.name + f".{fmt}")
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            target.write_bytes(rz.encode(rz.resized(self._image, size), fmt, self._slider.value()))
        except Exception as error:
            QApplication.restoreOverrideCursor()
            warn(self, "Resize image", f"Could not save the image.\n{error}")
            return
        QApplication.restoreOverrideCursor()
        self.accept()


def resize_image(path, parent: QWidget | None = None) -> None:
    try:
        dialog = ResizeDialog(Path(path), parent)
    except Exception as error:
        warn(parent, "Resize image", f"Could not open this image.\n{error}")
        return
    scrim = _Scrim(parent) if parent is not None else None
    if scrim is not None:
        scrim.start()
    try:
        dialog.exec()
    finally:
        if scrim is not None:
            scrim.deleteLater()
        dialog.deleteLater()
