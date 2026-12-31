import tempfile
from functools import partial
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout

from ...services import resize as rz
from ...services.convert import LOSSY, NPI, convert_folder, estimate_folder, output_formats
from ..common.dialogs import dialog_label
from ..settings.page import Dropdown
from ..settings.slider import SmoothSlider
from .dialog import BatchDialog, BatchMode

WIDTH = 540
DEFAULT_QUALITY = 90
DELAY = 350


class _Signals(QObject):
    done = Signal(int, object)


class _Estimate(QRunnable):
    def __init__(self, number: int, latest: list, signals: _Signals, *args):
        super().__init__()
        self._number, self._latest, self._signals, self._args = number, latest, signals, args

    def run(self) -> None:
        try:
            result = estimate_folder(*self._args, lambda: self._latest[0] != self._number)
        except Exception:
            result = None
        if self._latest[0] == self._number:
            self._signals.done.emit(self._number, result)


def _size(count: float) -> str:
    for unit, step in (("GB", 1 << 30), ("MB", 1 << 20)):
        if count >= step:
            return f"{count / step:.2f} {unit}"
    return f"{count / 1024:.0f} KB"


class ConvertDialog(BatchDialog):
    def __init__(self, initial_folder: Path | None, parent=None):
        super().__init__(BatchMode.CONVERT, initial_folder, parent)
        self.setWindowTitle("Convert images")
        self._title.setText("Convert images")
        self._card_width = WIDTH
        self._card.setFixedWidth(WIDTH)
        self._delete.setText("Delete original files after conversion")
        self._line_skipped.hide()
        self._latest = [0]
        self._signals = _Signals()
        self._signals.done.connect(self._show_estimate)

        self._format = Dropdown([(name, name) for name in output_formats()], "JPG")
        self._format.setFixedWidth(160)
        format_row = QHBoxLayout()
        format_row.addWidget(dialog_label("Convert to", "text"))
        format_row.addStretch(1)
        format_row.addWidget(self._format)

        self._quality_label = dialog_label("", "text")
        self._slider = SmoothSlider(Qt.Orientation.Horizontal)
        self._slider.setObjectName("SettingSlider")
        self._slider.setRange(1, 100)
        self._slider.setValue(DEFAULT_QUALITY)
        self._slider.setCursor(Qt.CursorShape.PointingHandCursor)

        panel = QFrame()
        panel.setObjectName("DialogPanel")
        inside = QVBoxLayout(panel)
        inside.setContentsMargins(14, 12, 14, 12)
        inside.setSpacing(3)
        self._estimate = dialog_label("", "name", wrap=True)
        self._estimate_detail = dialog_label("", "detail", wrap=True)
        inside.addWidget(self._estimate)
        inside.addWidget(self._estimate_detail)

        settings = QVBoxLayout()
        settings.setSpacing(8)
        settings.addLayout(format_row)
        settings.addWidget(self._quality_label)
        settings.addWidget(self._slider)
        settings.addWidget(panel)
        self.body.insertLayout(2, settings)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(DELAY)
        self._timer.timeout.connect(self._measure)
        self._format.value_changed.connect(self._options_changed)
        self._slider.valueChanged.connect(self._options_changed)
        self._source.textChanged.connect(self._options_changed)
        self._recursive.toggled.connect(self._options_changed)
        self._delete.toggled.connect(self._options_changed)
        self._options_changed()
        self.finish()

    def _options_changed(self, *_args) -> None:
        lossy = self._format.value() in LOSSY
        self._slider.setEnabled(lossy and not self._is_running())
        value = self._slider.value()
        self._quality_label.setText(
            f"Quality: {value}% ({rz.quality_label(value)})" if lossy else "Quality: not used by this format"
        )
        self._latest[0] += 1
        self._estimate.setText("Estimating size...")
        self._estimate_detail.setText("\u00a0")
        self._timer.start()

    def _measure(self) -> None:
        text = self._source.text().strip()
        if not text or not Path(text).is_dir():
            self._estimate.setText("Choose a folder to see the estimate")
            return
        job = _Estimate(
            self._latest[0], self._latest, self._signals,
            Path(text), self._format.value(), self._slider.value(), self._recursive.isChecked(),
        )
        QThreadPool.globalInstance().start(job)

    def _show_estimate(self, number: int, result) -> None:
        if number != self._latest[0]:
            return
        if result is None:
            self._estimate.setText("Couldn't estimate the size")
        elif result[0] == 0:
            self._estimate.setText("No images in this folder")
        else:
            count, total, expected = result
            if expected is None:
                self._estimate.setText(f"{count:,} images, {_size(total)} now")
                self._estimate_detail.setText("NPI keeps the original data, so the size stays about the same")
            else:
                percent = round(expected / total * 100)
                change = f"{100 - percent}% smaller" if percent <= 100 else f"{percent - 100}% bigger"
                self._estimate.setText(f"{_size(total)} \u2192 about {_size(expected)} ({change})")
                extra = "" if self._delete.isChecked() else f" \u00b7 originals kept: needs {_size(expected)} more"
                self._estimate_detail.setText(f"{count:,} images{extra}")
        self.refit()

    def _set_running(self, running: bool) -> None:
        super()._set_running(running)
        self._format.setEnabled(not running)
        self._slider.setEnabled(not running and self._format.value() in LOSSY)

    def _build_job(self, source: Path, destination: Path | None):
        return partial(
            convert_folder,
            source,
            self._format.value(),
            self._slider.value(),
            destination_dir=destination,
            recursive=self._recursive.isChecked(),
            delete_originals=self._delete.isChecked(),
        )

    def _render_stats(self, cancelled: bool, nothing_to_do: bool = False) -> None:
        if nothing_to_do:
            self._line_done.setText("No matching files found")
            self._line_ok.setText("\u00a0")
            return
        head = f"Processed {self._done:,} of {self._total:,}"
        self._line_done.setText(head + (" - cancelled" if cancelled else ""))
        self._line_ok.setText(f"Converted {self._processed:,}")

    def done(self, result: int) -> None:
        self._latest[0] += 1
        self._timer.stop()
        super().done(result)
