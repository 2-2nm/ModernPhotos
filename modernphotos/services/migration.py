"""One-time carry-over from the old "NPI Gallery" identity to Modern Photos.

The cache folder is moved lazily by config.cache_directory(). This covers what needs Qt or the
registry: the saved preferences, and the Open with entry. Every step is best effort, so a problem
here never keeps the app from starting.
"""

from ..config import APP_NAME, LEGACY_APP_NAME

MARKER = "migration/from_npigallery"


def migrate_settings(new, old) -> None:
    """Copy every saved preference from `old` into `new` when `new` has none yet, then clear `old`."""
    keys = old.allKeys()
    if not keys or new.allKeys():
        return
    for key in keys:
        new.setValue(key, old.value(key))
    new.sync()
    old.clear()
    old.sync()


def run() -> None:
    try:
        from PySide6.QtCore import QSettings

        new = QSettings(APP_NAME, APP_NAME)
        if new.value(MARKER, False, bool):
            return
        migrate_settings(new, QSettings(LEGACY_APP_NAME, LEGACY_APP_NAME))
        new.setValue(MARKER, True)
        new.sync()
    except Exception:
        pass
    try:
        from . import shell_registration

        shell_registration.migrate_legacy()
    except Exception:
        pass
