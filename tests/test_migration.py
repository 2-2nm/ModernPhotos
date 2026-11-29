import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from modernphotos import config
from modernphotos.services import migration, shell_registration

try:
    from PySide6.QtCore import QSettings
except ImportError:  # pragma: no cover
    QSettings = None


class CacheFolderTests(unittest.TestCase):
    def _cache(self, base: Path) -> Path:
        with mock.patch.dict(os.environ, {"LOCALAPPDATA": str(base)}):
            return config.cache_directory()

    def test_the_old_folder_is_adopted_with_its_files(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            (base / config.LEGACY_APP_NAME).mkdir()
            (base / config.LEGACY_APP_NAME / "thumbnails.db").write_bytes(b"data")
            result = self._cache(base)
            self.assertEqual(result, base / config.APP_NAME)
            self.assertEqual((result / "thumbnails.db").read_bytes(), b"data")
            self.assertFalse((base / config.LEGACY_APP_NAME).exists())

    def test_an_existing_new_folder_is_left_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            (base / config.LEGACY_APP_NAME).mkdir()
            (base / config.APP_NAME).mkdir()
            self._cache(base)
            self.assertTrue((base / config.LEGACY_APP_NAME).exists())

    def test_a_fresh_install_just_creates_the_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertTrue(self._cache(Path(folder)).is_dir())


class IdentifierTests(unittest.TestCase):
    def test_new_and_old_identifiers_differ(self):
        self.assertNotEqual(config.APP_NAME, config.LEGACY_APP_NAME)
        self.assertNotEqual(shell_registration.PROG_ID, shell_registration.LEGACY_PROG_ID)

    def test_off_windows_the_registry_step_does_nothing(self):
        if shell_registration.is_supported():
            self.skipTest("Windows")
        shell_registration.migrate_legacy()


@unittest.skipIf(QSettings is None, "PySide6 is not installed")
class SettingsTests(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, self._dir.name)
        self.old = QSettings("OldTestApp", "OldTestApp")
        self.new = QSettings("NewTestApp", "NewTestApp")

    def tearDown(self):
        self.old.clear()
        self.new.clear()
        self._dir.cleanup()

    def test_preferences_are_copied_once_and_the_old_ones_cleared(self):
        self.old.setValue("pref/theme", "dark")
        self.old.setValue("pref/row_height", 200)
        migration.migrate_settings(self.new, self.old)
        self.assertEqual(self.new.value("pref/theme"), "dark")
        self.assertEqual(int(self.new.value("pref/row_height")), 200)
        self.assertEqual(self.old.allKeys(), [])

    def test_existing_new_preferences_are_not_overwritten(self):
        self.old.setValue("pref/theme", "dark")
        self.new.setValue("pref/theme", "light")
        migration.migrate_settings(self.new, self.old)
        self.assertEqual(self.new.value("pref/theme"), "light")


if __name__ == "__main__":
    unittest.main()
