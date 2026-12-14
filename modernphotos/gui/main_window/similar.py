from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QImage

from ...config import media_index_path
from ...npi import build_thumbnail, read_record
from ...services import similar
from ...services.duplicates import DuplicateResult
from ...services.scanner import MediaItem
from ...services.similar import SimilarOutcome, SimilarStore
from ..common.dialogs import inform, warn
from ..common.imageconv import qimage_from_bytes
from ..gallery.similar_worker import SimilarWorker
from ..settings.duplicates_dialog import DuplicatesDialog
from ..theme.preferences import prefs

REGROUP_DELAY_MS = 500


class SimilarMixin:
    """Settings > Storage > Similar photos: photos that look alike, in the whole library or in one chosen folder.

    Works next to DuplicatesMixin (it reuses its delete and "show in folder" actions).
    """

    def _init_similar(self) -> None:
        self._sim_store = SimilarStore(media_index_path())
        self._sim_result = DuplicateResult()
        self._sim_scanned = False
        self._sim_items: list[MediaItem] = []
        self._sim_hashes: dict[str, int] = {}
        self._sim_worker: SimilarWorker | None = None
        self._sim_dialog: DuplicatesDialog | None = None
        self._sim_open_review = False
        self._sim_changed = False
        self._sim_regroup_wanted = False
        self._sim_timer = QTimer(self)
        self._sim_timer.setSingleShot(True)
        self._sim_timer.setInterval(REGROUP_DELAY_MS)
        self._sim_timer.timeout.connect(self._regroup_similar)

    def _connect_similar(self) -> None:
        page = self._settings_page
        page.find_similar_requested.connect(self._scan_similar)
        page.review_similar_requested.connect(self._review_similar)
        page.reset_ignored_similar_requested.connect(self._reset_ignored_similar)
        page.similar_scope_changed.connect(self._on_similar_scope_changed)
        page.similar_level_changed.connect(self._on_similar_level_changed)
        self._apply_similar()

    def _apply_similar(self) -> None:
        self._settings_page.set_similar_summary(len(self._sim_result.groups), self._sim_scanned)
        self._settings_page.set_similar_ignored_count(self._sim_store.ignored_count())

    # // thumbnails (the hashes are made from the same pictures the gallery shows)

    def _similar_thumbnail_bytes(self, item: MediaItem) -> bytes | None:
        """Runs on worker threads."""
        path = item.path
        if item.is_npi:
            return read_record(path).thumbnail
        stat = path.stat()
        cached = self._cache.get(str(path), stat.st_mtime_ns, stat.st_size)
        if cached is not None:
            return cached
        data = build_thumbnail(path)
        self._cache.put(str(path), stat.st_mtime_ns, stat.st_size, data)
        return data

    def _similar_thumbnail(self, item: MediaItem) -> QImage | None:
        """Runs on a worker thread of the review dialog, so it returns a QImage, never a QPixmap."""
        try:
            return qimage_from_bytes(self._similar_thumbnail_bytes(item))
        except Exception:
            return None

    # // scanning

    def _similar_threshold(self) -> int:
        return similar.threshold_for(int(prefs().get("similar_level")))

    def _scan_similar(self) -> None:
        worker = self._sim_worker
        if worker is not None and worker.isRunning():
            return
        folder = prefs().get("similar_folder")
        if folder:
            root = Path(folder)
            if not root.is_dir():
                warn(self, "Similar photos", "The chosen folder could not be found.")
                return
            self._run_similar(None, root, bool(prefs().get("similar_subfolders")), True)
            return
        items = list(self._model.library())
        if not items:
            inform(self, "Similar photos", "There are no photos to scan yet.")
            return
        self._run_similar(items, None, True, True)

    def _regroup_similar(self) -> None:
        """Group again from the saved hashes (a new sensitivity, or "not similar" changes); reads no picture."""
        if not self._sim_scanned:
            return
        worker = self._sim_worker
        if worker is not None and worker.isRunning():
            self._sim_regroup_wanted = True
            return
        items = [item for item in self._sim_items if item.path.exists()]
        self._run_similar(items, None, True, False)

    def _run_similar(self, items: list[MediaItem] | None, root: Path | None, recursive: bool, open_review: bool) -> None:
        worker = SimilarWorker(
            items, root, recursive, media_index_path(), self._similar_thumbnail_bytes, self._similar_threshold(), self
        )
        worker.progress.connect(self._on_similar_progress)
        worker.finished_scan.connect(self._on_similar_scanned)
        self._sim_worker = worker
        self._sim_open_review = open_review
        self._settings_page.set_similar_progress("Looking for photos...")
        worker.start()

    def _on_similar_progress(self, stage: str, done: int, total: int) -> None:
        verb = "Reading photos" if stage == "hash" else "Comparing photos"
        self._settings_page.set_similar_progress(f"{verb}... {done:,} of {total:,}")

    def _on_similar_scanned(self, outcome: SimilarOutcome | None) -> None:
        worker, self._sim_worker = self._sim_worker, None
        if worker is not None:
            worker.wait()
            worker.deleteLater()
        self._settings_page.set_similar_progress(None)
        if outcome is None:
            self._apply_similar()
            warn(self, "Similar photos", "The scan could not be finished.")
            return
        self._sim_scanned = True
        self._sim_result = outcome.result
        self._sim_items = list(outcome.items)
        self._sim_hashes = outcome.hashes
        self._apply_similar()
        if self._sim_regroup_wanted:
            self._sim_regroup_wanted = False
            self._regroup_similar()
            return
        if outcome.result.groups and self._sim_open_review:
            self._review_similar()

    def _stop_similar(self) -> None:
        self._sim_timer.stop()
        worker = self._sim_worker
        if worker is not None:
            worker.requestInterruption()
            worker.wait(3000)
            self._sim_worker = None

    def _on_similar_scope_changed(self) -> None:
        self._sim_scanned = False
        self._sim_result = DuplicateResult()
        self._sim_items = []
        self._sim_hashes = {}
        self._apply_similar()

    def _on_similar_level_changed(self) -> None:
        if self._sim_scanned:
            self._sim_timer.start()

    # // review

    def _review_similar(self) -> None:
        if self._sim_dialog is not None or not self._sim_result.groups:
            return
        dialog = DuplicatesDialog(
            self._sim_result, self._similar_thumbnail, self._delete_similar, self, similar=True
        )
        dialog.ignore_group_requested.connect(self._on_similar_ignore_group)
        dialog.unignore_group_requested.connect(self._on_similar_unignore_group)
        dialog.ignore_file_requested.connect(self._on_similar_ignore_file)
        dialog.unignore_file_requested.connect(self._on_similar_unignore_file)
        dialog.show_in_folder_requested.connect(self._open_item_in_explorer)
        self._sim_dialog = dialog
        try:
            dialog.exec()
        finally:
            self._sim_dialog = None
            dialog.deleteLater()
            if self._sim_changed:
                self._sim_changed = False
                self._regroup_similar()
            else:
                self._apply_similar()

    def _delete_similar(self, items: list) -> set[str]:
        gone = self._delete_duplicate_copies(items)
        if gone:
            self._sim_result = self._without_paths(self._sim_result, gone)
            self._apply_similar()
        return gone

    # // not similar

    def _on_similar_ignore_group(self, signature: str) -> None:
        self._sim_store.ignore_group(signature)
        self._sim_changed = True

    def _on_similar_unignore_group(self, signature: str) -> None:
        self._sim_store.unignore_group(signature)
        self._sim_changed = True

    def _on_similar_ignore_file(self, path: str, _signature: str) -> None:
        value = self._sim_hashes.get(path)
        if value is not None:
            self._sim_store.ignore_file(path, f"{value:016x}")
            self._sim_changed = True

    def _on_similar_unignore_file(self, path: str) -> None:
        self._sim_store.unignore_file(path)
        self._sim_changed = True

    def _reset_ignored_similar(self) -> None:
        self._sim_store.reset_ignored()
        if self._sim_scanned:
            self._regroup_similar()
        self._apply_similar()
