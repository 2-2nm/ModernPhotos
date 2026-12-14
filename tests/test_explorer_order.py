import unittest
from pathlib import Path
from unittest import mock

from modernphotos.services import explorer_order
from modernphotos.services.scanner import MediaItem


def item(name: str) -> MediaItem:
    return MediaItem(path=Path("C:/photos") / name, name=name, is_npi=False, size=0, sort_time=0.0, format_label="")


def names(items):
    return [entry.path.name for entry in items]


class ExplorerOrderTests(unittest.TestCase):
    def test_items_follow_the_view_order(self):
        items = [item("a.jpg"), item("b.jpg"), item("c.jpg")]
        order = [str(Path("C:/photos") / name) for name in ("c.jpg", "a.jpg", "b.jpg")]
        self.assertEqual(names(explorer_order.apply_order(items, order)), ["c.jpg", "a.jpg", "b.jpg"])

    def test_items_missing_from_the_view_go_last(self):
        items = [item("a.jpg"), item("b.jpg")]
        order = [str(Path("C:/photos/b.jpg"))]
        self.assertEqual(names(explorer_order.apply_order(items, order)), ["b.jpg", "a.jpg"])

    def test_without_explorer_there_is_no_order(self):
        with mock.patch.object(explorer_order, "is_supported", return_value=False):
            self.assertIsNone(explorer_order.view_order(Path("C:/photos/a.jpg")))


if __name__ == "__main__":
    unittest.main()
