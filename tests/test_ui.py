"""Offscreen smoke test of the main window (QT_QPA_PLATFORM=offscreen)."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from kitgen import ui  # noqa: E402


class UiTests(unittest.TestCase):
    def test_window_builds_and_renders(self):
        app = QApplication.instance() or QApplication([])
        w = ui.MainWindow()
        w.pattern_cb.setCurrentIndex(w.pattern_cb.findData("hoops"))
        w.rerender()
        self.assertEqual(w.kit.size, (2048, 2048))
        w.rb3d.setChecked(False)
        w.canvas.redraw()
        cfg = w.collect_cfg()
        self.assertIn("ShirtModel", cfg)
        w.close()
        app.processEvents()


if __name__ == "__main__":
    unittest.main()
