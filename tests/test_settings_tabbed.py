import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PIL import Image
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QLabel

    from modernphotos.gui.main_window.window import MainWindow
    from modernphotos.gui.theme import theme
    from modernphotos.gui.theme.preferences import prefs
    from modernphotos.services.thumbcache import ThumbnailCache
except ImportError:
    QApplication = None

KEYS = ("skin", "theme", "cyber_accent", "accent_mode", "float_opacity", "window_bg_mode", "window_bg_path",
        "confirm_delete", "update_auto_check")


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class TabbedSettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.saved = {key: prefs().get(key) for key in KEYS}
        cls.folder = Path(tempfile.mkdtemp())
        Image.new("RGB", (320, 200), "#335577").save(cls.folder / "a.jpg")
        prefs().set("update_auto_check", False)
        prefs().set("skin", "cyberpunk")
        theme.apply_theme(cls.app, "dark")
        cls.cache = ThumbnailCache(Path(tempfile.mkdtemp()) / "thumbs.db")
        cls.window = MainWindow(cls.cache, start_folder=cls.folder)
        cls.window.resize(1360, 860)
        cls.window.show()
        cls.window.show_settings()
        QTest.qWait(400)
        cls.page = cls.window._settings_page

    @classmethod
    def tearDownClass(cls):
        cls.window.close()
        for key, value in cls.saved.items():
            prefs().set(key, value)
        theme.apply_theme(cls.app, prefs().get("theme"))

    def setUp(self):
        prefs().set("skin", "cyberpunk")
        self.page.show_category("personalization")
        QTest.qWait(50)

    def group(self, dropdown):
        """The button group that stands in for `dropdown`."""
        for group, _parent, layout in self.page._tabbed._groups:
            if layout.indexOf(dropdown) >= 0:
                return group
        self.fail("no button group for this dropdown")

    def click(self, button):
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        QTest.qWait(150)

    def codes(self, key):
        return [code.text() for card, code in self.page._tabbed._codes[key] if not card.isHidden()]

    def test_tabs_replace_the_category_list(self):
        self.assertFalse(self.page._nav.isVisible())
        self.assertEqual(list(self.page._tabbed.tabs.buttons)[0], "personalization")
        self.click(self.page._tabbed.tabs.buttons["storage"])
        self.assertEqual(self.page.current_category(), "storage")
        self.assertTrue(self.page._pages["storage"].isVisible())
        self.assertFalse(self.page._pages["personalization"].isVisible())
        self.assertFalse(self.page._tabbed.preview.isVisible())

    def test_rows_are_numbered_in_order(self):
        self.assertEqual(self.codes("personalization"), ["A1", "A2", "A3", "A4", "A5", "A6"])

    def test_accent_buttons(self):
        group = self.group(self.page.accent_card.dropdown)
        self.assertFalse(group.buttons["manual"].isEnabled())
        for key, color in (("red", "#ff3b4e"), ("cyan", "#3ee6e0"), ("lime", "#d8ff3e")):
            self.click(self.group(self.page.accent_card.dropdown).buttons[key])
            self.assertEqual(prefs().get("cyber_accent"), key)
            self.assertEqual(theme.palette().accent, color)
            self.assertTrue(self.group(self.page.accent_card.dropdown).buttons[key].isChecked())

    def test_accent_stays_inside_the_skin(self):
        prefs().set("accent_mode", "manual")
        prefs().set("cyber_accent", "red")
        self.assertEqual(prefs().get("accent_mode"), "manual")
        self.click(self.group(self.page.skin_dropdown).buttons["modern"])
        self.assertNotEqual(theme.palette().accent, "#ff3b4e")

    def test_theme_is_locked_only_in_the_skin(self):
        prefs().set("theme", "dark")  # start from a known value: only a change is announced
        prefs().set("theme", "light")
        buttons = self.group(self.page.theme_dropdown).buttons.values()
        self.assertFalse(any(button.isEnabled() for button in buttons))
        self.assertTrue(theme.palette().dark)
        self.assertEqual(prefs().get("theme"), "light")
        self.click(self.group(self.page.skin_dropdown).buttons["modern"])
        self.assertTrue(self.page.theme_dropdown.isEnabled())
        self.assertEqual(self.page.theme_dropdown.value(), "light")
        self.assertFalse(theme.palette().dark)

    def test_opacity_and_switches_write_preferences(self):
        opacity = next(group for group, _p, _l in self.page._tabbed._groups if "65" in group.buttons)
        self.assertEqual(list(opacity.buttons), ["30", "65", "100"])
        self.click(opacity.buttons["65"])
        self.assertEqual(prefs().get("float_opacity"), 65)
        self.page.show_category("general")
        prefs().set("confirm_delete", True)
        layout = self.page.confirm_switch.parentWidget().layout()
        group = next(g for g, _p, _l in self.page._tabbed._groups if g.parentWidget() is self.page.confirm_switch.parentWidget())
        self.assertGreaterEqual(layout.indexOf(group), 0)
        self.click(group.buttons["off"])
        self.assertFalse(prefs().get("confirm_delete"))

    def test_window_background_skin_offers_its_designs(self):
        self.click(self.group(self.page.window_background_card.dropdown).buttons["skin"])
        self.assertEqual(prefs().get("window_bg_mode"), "skin")
        self.assertTrue(self.group(self.page.window_background_card.design_dropdown).isVisible())
        prefs().set("window_bg_mode", "none")

    def test_faq_answer_unfolds(self):
        self.page.show_category("faq")
        card = self.page._tabbed._codes["faq"][0][0]
        closed = card.height()
        self.click(card)
        QTest.qWait(400)
        self.assertGreater(card.height(), closed)
        card.toggle()
        QTest.qWait(400)

    def test_switching_skins_gives_every_control_back(self):
        for _ in range(3):
            prefs().set("skin", "modern")
            QTest.qWait(100)
            self.assertIsNone(self.page._tabbed)
            self.assertTrue(self.page._nav.isVisible())
            self.assertTrue(self.page.theme_dropdown.isVisible())
            self.assertTrue(self.page.float_opacity_control.isVisible())
            self.assertFalse([label for label in self.page.findChildren(QLabel, "RowCode") if label.isVisible()])
            prefs().set("skin", "cyberpunk")
            QTest.qWait(100)
            self.assertFalse(self.page.theme_dropdown.isVisible())
        self.assertEqual(self.codes("personalization"), ["A1", "A2", "A3", "A4", "A5", "A6"])


if __name__ == "__main__":
    unittest.main()
