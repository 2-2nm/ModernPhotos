from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from ...services import similar
from ...services.scanner import MediaItem, scan_folder
from ...services.similar import SimilarOutcome, SimilarStore


class SimilarWorker(QThread):
    """Hashes the photos (from their thumbnails) and groups the ones that look alike.

    Give it `items`, or a `root` folder to read the photos from (with or without its subfolders).
    """

    progress = Signal(str, int, int)  # "hash" or "compare", done so far, total
    finished_scan = Signal(object)  # SimilarOutcome, or None when it failed

    def __init__(
        self,
        items: list[MediaItem] | None,
        root: Path | None,
        recursive: bool,
        database: Path,
        thumbnail_bytes: Callable[[MediaItem], bytes | None],
        threshold: int,
        parent=None,
    ):
        super().__init__(parent)
        self._items = list(items) if items is not None else None
        self._root = root
        self._recursive = recursive
        self._database = database
        self._thumbnail_bytes = thumbnail_bytes
        self._threshold = threshold

    def run(self) -> None:
        try:
            items = self._items
            if items is None:
                items = scan_folder(self._root, self._recursive, self.isInterruptionRequested)
            if self.isInterruptionRequested():
                return
            store = SimilarStore(self._database)
            outcome: SimilarOutcome | None = similar.scan(
                items, store, self._thumbnail_bytes, self._threshold, self.isInterruptionRequested, self.progress.emit
            )
        except Exception:
            outcome = None
        if self.isInterruptionRequested():
            return
        self.finished_scan.emit(outcome)
