import calendar
from datetime import datetime

from PySide6.QtCore import QDate, QThread, QTime, Qt, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QTimeEdit

from ...services.redate import RedateKept, UndoStore, apply_date, plan, restore_date
from .dialogs import DialogCheck, FloatDialog, button_row, dialog_label, inform, make_button

FIRST_YEAR = 1990


class RedateWorker(QThread):
    progress = Signal(int)

    def __init__(self, jobs: list, undo: bool, skip_exif: bool = False, parent=None):
        super().__init__(parent)
        self._jobs = jobs
        self._undo = undo
        self._skip_exif = skip_exif
        self.kept = 0
        self.done = 0
        self.failed: list[str] = []

    def run(self) -> None:
        store = UndoStore()
        for number, (item, stamp) in enumerate(self._jobs, 1):
            if self.isInterruptionRequested():
                break
            try:
                if self._undo:
                    restore_date(item, store)
                else:
                    apply_date(item, stamp, store, self._skip_exif)
                self.done += 1
            except RedateKept:
                self.kept += 1
            except Exception as error:
                self.failed.append(f"{item.name}: {error}")
            self.progress.emit(number)


class RedateDialog(FloatDialog):
    def __init__(self, items: list, undo: bool, parent=None):
        super().__init__("Undo date change" if undo else "Randomize date", parent, 420)
        self._items = items
        self._undo = undo
        self.worker = None
        count = f"{len(items)} item{'s' if len(items) != 1 else ''}"
        self._status = dialog_label(f"{count} selected", "text", wrap=True)

        if not undo:
            today = QDate.currentDate()
            self._from = self._month_row("From", today.addYears(-1))
            self._to = self._month_row("To", today)
            self._limit = DialogCheck("Only between these hours")
            times = QHBoxLayout()
            self._start = QTimeEdit(QTime(8, 0))
            self._end = QTimeEdit(QTime(22, 0))
            for edit in (self._start, self._end):
                edit.setDisplayFormat("HH:00")
                edit.setEnabled(False)
                self._limit.toggled.connect(edit.setEnabled)
                times.addWidget(edit)
            self._order = DialogCheck("Keep current order")
            self._order.setChecked(True)
            self.body.addWidget(self._limit)
            self.body.addLayout(times)
            self.body.addWidget(self._order)
            self._skip = DialogCheck("Skip photos with EXIF date")
            self._skip.setChecked(True)
            self.body.addWidget(self._skip)

        self.body.addWidget(self._status)
        self._cancel = make_button("Cancel", "secondary")
        self._cancel.clicked.connect(self.reject)
        self._apply = make_button("Undo" if undo else "Apply", "primary")
        self._apply.clicked.connect(self._start_work)
        self.body.addLayout(button_row(self._cancel, self._apply))
        self.finish()

    def _month_row(self, title: str, date: QDate) -> tuple[QComboBox, QComboBox]:
        row = QHBoxLayout()
        label = dialog_label(title)
        label.setFixedWidth(44)
        month, year = QComboBox(), QComboBox()
        month.addItems(list(calendar.month_name)[1:])
        month.setCurrentIndex(date.month() - 1)
        year.addItems([str(value) for value in range(QDate.currentDate().year(), FIRST_YEAR - 1, -1)])
        year.setCurrentText(str(date.year()))
        row.addWidget(label)
        row.addWidget(month, 1)
        row.addWidget(year, 1)
        self.body.addLayout(row)
        return month, year

    def _jobs(self) -> list | None:
        if self._undo:
            return [(item, 0.0) for item in self._items]
        year, month = int(self._from[1].currentText()), self._from[0].currentIndex() + 1
        first = datetime(year, month, 1)
        year, month = int(self._to[1].currentText()), self._to[0].currentIndex() + 1
        last = min(datetime(year, month, calendar.monthrange(year, month)[1]), datetime.now())
        hours = None
        if self._limit.isChecked():
            hours = (self._start.time().hour(), self._end.time().hour() - 1)
        if first > last or (hours and hours[0] > hours[1]):
            self._status.setText("The start of the range must be before its end.")
            self.refit()
            return None
        return plan(self._items, first, last, hours, self._order.isChecked())

    def _start_work(self) -> None:
        jobs = self._jobs()
        if jobs is None:
            return
        self._apply.setEnabled(False)
        self._cancel.setText("Stop")
        self.worker = RedateWorker(jobs, self._undo, not self._undo and self._skip.isChecked(), self)
        self.worker.progress.connect(lambda number: self._status.setText(f"{number} / {len(jobs)}"))
        self.worker.finished.connect(self.accept)
        self.worker.start()

    def reject(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            self.worker.requestInterruption()
            return
        super().reject()


def open_redate(window, items: list, undo: bool = False) -> None:
    if undo:
        known = UndoStore().paths()
        items = [item for item in items if str(item.path) in known]
        if not items:
            inform(window, "Undo date change", "The selected items have no date change to undo.")
            return
    if not items:
        return
    dialog = RedateDialog(items, undo, window)
    dialog.exec()
    worker = dialog.worker
    dialog.deleteLater()
    if worker is None:
        return
    window._view.clear_selection()
    window.reload()
    if worker.failed or worker.kept:
        inform(window, "Date change",
               f"{worker.done} changed, {worker.kept} kept (EXIF date), {len(worker.failed)} skipped.\n\n" + "\n".join(worker.failed[:50]))
