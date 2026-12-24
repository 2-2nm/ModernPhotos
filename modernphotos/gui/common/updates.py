import threading
import time
from datetime import date

from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QProgressBar, QScrollArea

from ... import __version__
from ...services import updater
from ..theme.preferences import prefs
from .dialogs import FloatDialog, button_row, dialog_label, inform, make_button, warn

STARTUP_DELAY = 4000
RETRY_DELAY = 60_000
POLL_INTERVAL = 5 * 60_000
NOTES_HEIGHT = 200
WIDTH = 460


class UpdateDialog(FloatDialog):
    progressed = Signal(int)
    downloaded = Signal(object)
    failed = Signal(str)

    def __init__(self, release: updater.Release, parent=None):
        super().__init__("Update available", parent, WIDTH)
        self._release = release
        self._cancel = threading.Event()
        self.installer = None

        current = updater.display_version(__version__)
        self.body.addWidget(dialog_label(f"{current}  →  {release.version}", "name"))
        notes = QLabel(release.notes or "No release notes.")
        notes.setObjectName("DialogText")
        notes.setTextFormat(Qt.TextFormat.PlainText)
        notes.setWordWrap(True)
        notes.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        scroll = QScrollArea()
        scroll.setObjectName("DialogScroll")
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFixedHeight(NOTES_HEIGHT)
        scroll.setWidget(notes)
        self.body.addWidget(scroll)

        hint = "Modern Photos closes, installs the update and opens again. Save your edits first."
        if not updater.can_install():
            hint = "This copy can't update itself. Get the new version from the release page."
        self._status = dialog_label(hint, "detail", wrap=True)
        self.body.addWidget(self._status)
        self._progress = QProgressBar()
        self._progress.setObjectName("DialogProgress")
        self._progress.setTextVisible(False)
        self._progress.setFixedHeight(4)
        self._progress.hide()
        self.body.addWidget(self._progress)

        later = make_button("Later")
        later.clicked.connect(self.reject)
        self._update = make_button("Update now" if updater.can_install() else "Open release page", "primary")
        self._update.clicked.connect(self._start)
        self.body.addLayout(button_row(later, self._update))

        self.progressed.connect(self._progress.setValue)
        self.downloaded.connect(self._on_downloaded)
        self.failed.connect(self._on_failed)
        self.finished.connect(lambda _result: self._cancel.set())
        self.finish()

    def _start(self) -> None:
        if not updater.can_install():
            QDesktopServices.openUrl(QUrl(updater.RELEASES_PAGE))
            self.reject()
            return
        self._update.setEnabled(False)
        self._status.setText("Downloading...")
        self._progress.setValue(0)
        self._progress.show()
        self.refit()
        threading.Thread(target=self._download, daemon=True).start()

    def _download(self) -> None:
        try:
            path = updater.download(self._release, self._report, self._cancel.is_set)
        except updater.Cancelled:
            return
        except updater.UpdateError as error:
            self._emit(self.failed, str(error))
            return
        self._emit(self.downloaded, path)

    def _report(self, percent: int) -> None:
        self._emit(self.progressed, percent)

    def _emit(self, signal, value) -> None:
        if self._cancel.is_set():
            return
        try:
            signal.emit(value)
        except RuntimeError:
            pass

    def _on_downloaded(self, path) -> None:
        self.installer = path
        self.accept()

    def _on_failed(self, message: str) -> None:
        self._status.setText(message)
        self._progress.hide()
        self._update.setEnabled(True)
        self.refit()


class UpdateController(QObject):
    checked = Signal(object, str, bool)
    busy_changed = Signal(bool)
    available_changed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._busy = False
        self._showing = False
        self.checked.connect(self._on_checked)
        self._poll = QTimer(self)
        self._poll.setInterval(POLL_INTERVAL)
        self._poll.timeout.connect(self._check_if_due)

    def available_version(self) -> str:
        version = prefs().get("update_available")
        return version if updater.is_newer(version, __version__) else ""

    def schedule_automatic(self) -> None:
        if updater.can_install():
            QTimer.singleShot(STARTUP_DELAY, self._check_if_due)
            self._poll.start()

    def _check_if_due(self) -> None:
        due = date.fromtimestamp(prefs().get("update_last_check")) != date.today()
        if due and prefs().get("update_auto_check"):
            self.check(manual=False)

    def check(self, manual: bool = True) -> None:
        if self._busy or self._showing:
            return
        self._set_busy(True)
        threading.Thread(target=self._work, args=(manual,), daemon=True).start()

    def _work(self, manual: bool) -> None:
        try:
            release, error = updater.latest_release(__version__), ""
        except updater.UpdateError as problem:
            release, error = None, str(problem)
        try:
            self.checked.emit(release, error, manual)
        except RuntimeError:
            pass

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.busy_changed.emit(busy)

    def _on_checked(self, release, error: str, manual: bool) -> None:
        self._set_busy(False)
        if not error:
            prefs().set("update_last_check", int(time.time()))
            prefs().set("update_available", release.version if release else "")
            self.available_changed.emit(self.available_version())
        if release is not None:
            if manual or release.version != prefs().get("update_dismissed"):
                self._offer(release, manual)
        elif manual and error:
            warn(QApplication.activeWindow(), "Update check failed", error)
        elif manual:
            current = updater.display_version(__version__)
            inform(QApplication.activeWindow(), "You're up to date", f"{current} is the latest version.")

    def _offer(self, release: updater.Release, manual: bool) -> None:
        if not manual and QApplication.activeModalWidget() is not None:
            QTimer.singleShot(RETRY_DELAY, lambda: self._offer(release, False))
            return
        if self._showing:
            return
        self._showing = True
        dialog = UpdateDialog(release, QApplication.activeWindow())
        dialog.exec()
        installer = dialog.installer
        dialog.deleteLater()
        self._showing = False
        if installer is not None:
            self._install(installer)
        else:
            prefs().set("update_dismissed", release.version)

    def _install(self, installer) -> None:
        app = QApplication.instance()
        app.closeAllWindows()
        try:
            updater.install(installer)
        except updater.UpdateError as error:
            warn(None, "Update failed", str(error))
        app.quit()


_instance: UpdateController | None = None


def update_controller() -> UpdateController:
    global _instance
    if _instance is None:
        _instance = UpdateController()
    return _instance
